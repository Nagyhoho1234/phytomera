using System;
using System.Collections;
using System.Diagnostics;
using System.IO;
using CropSim.Native;
using Unity.Collections;
using UnityEngine;
using UnityEngine.Rendering;
using Debug = UnityEngine.Debug;

namespace CropSim.Spikes
{
    [Serializable]
    public class SpikeTimings
    {
        public double load_ms, context_create_ms, make_points_ms, graphics_buffer_upload_ms, mesh_upload_ms,
                      log_100_worker_calls_ms, avg_frame_ms_with_1M_points;
    }

    [Serializable]
    public class SpikeResult
    {
        public string abi = "";
        public string build_info = "";
        public int points;
        public int log_callbacks_received;
        public int log_callbacks_from_other_threads;
        public string log_backend_delegate = "";
        public string log_backend_unmanaged_callers_only = "";
        public string scripting_backend = "";
        public string unityVersion = "";
        public string graphicsDeviceName = "";
        public string graphicsDeviceType = "";
        public int graphicsDeviceVendorID;
        public string native_path = "";
        public int open_leases_after_release = -1;
        public bool gpu_buffer_ok, mesh_ok, ok;
        public string error = "";
        public SpikeTimings timings = new SpikeTimings();
    }

    /// <summary>Spike S1 runner (WP-03). Args: -spikeOut file. Exit code 0 ok, 1 failure when running in batchmode.</summary>
    public sealed class NativeSpikeRunner : MonoBehaviour
    {
        public Material meshMaterial;
        public Material bufferMaterial;
        const int PointCount = 1_000_000;
        const int PointStride = 16; // cs_point_xyzc

        SpikeResult _r = new SpikeResult();
        string _outPath;

        static string Arg(string name)
        {
            var a = Environment.GetCommandLineArgs();
            for (int i = 0; i < a.Length - 1; i++) if (a[i] == name) return a[i + 1];
            return null;
        }

        IEnumerator Start()
        {
            LogBridge.MainThreadId = System.Threading.Thread.CurrentThread.ManagedThreadId;
            _outPath = Arg("-spikeOut");
            _r.unityVersion = Application.unityVersion;
            _r.graphicsDeviceName = SystemInfo.graphicsDeviceName;
            _r.graphicsDeviceType = SystemInfo.graphicsDeviceType.ToString();
            _r.graphicsDeviceVendorID = SystemInfo.graphicsDeviceVendorID;
#if ENABLE_IL2CPP
            _r.scripting_backend = "IL2CPP";
#else
            _r.scripting_backend = "Mono";
#endif
            Debug.Log("[S1] adapter: " + _r.graphicsDeviceName + " api=" + _r.graphicsDeviceType + " vendor=0x" + _r.graphicsDeviceVendorID.ToString("x"));
            if (_r.graphicsDeviceVendorID == 0x1414 || _r.graphicsDeviceName.Contains("Basic Render"))
            {
                _r.error = "software adapter";
                Finish(false);
                yield break;
            }

            NativeCore core = null;
            NativeContext ctx = null;
            GraphicsBuffer gb = null;
            Mesh mesh = null;
            bool ok = false;
            var step = Stopwatch.StartNew();
            try
            {
                string dll = NativePaths.ResolveDll();
                _r.native_path = dll;
                core = NativeCore.Load(dll, NativePaths.ShadowDir);
                _r.timings.load_ms = core.LoadMilliseconds;
                _r.abi = (core.AbiVersion >> 16) + "." + (core.AbiVersion & 0xFFFF);
                _r.build_info = core.BuildInfoJson;
                Debug.Log("[S1] build info: " + core.BuildInfoJson);

                step.Restart();
                ctx = core.CreateContext();
                _r.timings.context_create_ms = step.Elapsed.TotalMilliseconds;
            }
            catch (Exception e) { _r.error = "load: " + e; Finish(false); yield break; }

            // ---- log callbacks from worker threads (delegate + MonoPInvokeCallback) ----
            try
            {
                LogBridge.ResetCounters();
                ctx.SetLogCallback(LogBridge.Mode.MonoPInvokeDelegate);
                step.Restart();
                for (int i = 0; i < 100; i++) ctx.DebugLog(2, "worker log " + i, true);
                _r.timings.log_100_worker_calls_ms = step.Elapsed.TotalMilliseconds;
            }
            catch (Exception e) { _r.error = "log: " + e; _r.log_backend_delegate = "exception " + e.GetType().Name; Finish(false, core, ctx); yield break; }
            float t0 = Time.realtimeSinceStartup;
            while (LogBridge.Received < 100 && Time.realtimeSinceStartup - t0 < 5f) yield return null;
            _r.log_callbacks_received = LogBridge.Received;
            _r.log_callbacks_from_other_threads = LogBridge.ReceivedFromOtherThreads;
            _r.log_backend_delegate = LogBridge.Received == 100 ? "ok" : "fail";
            int drained = LogBridge.Drain(e => { });
            Debug.Log("[S1] callbacks received=" + _r.log_callbacks_received + " drained=" + drained);

            // ---- 1 M points, zero copy ----
            try
            {
                step.Restart();
                var lease = ctx.MakePoints(PointCount, 12345);
                _r.timings.make_points_ms = step.Elapsed.TotalMilliseconds;
                _r.points = lease.Array.Length;

                step.Restart();
                gb = new GraphicsBuffer(GraphicsBuffer.Target.Structured, PointCount, PointStride);
                gb.SetData(lease.Array);
                _r.timings.graphics_buffer_upload_ms = step.Elapsed.TotalMilliseconds;
                _r.gpu_buffer_ok = true;

                step.Restart();
                mesh = new Mesh { indexFormat = IndexFormat.UInt32 };
                mesh.SetVertexBufferParams(PointCount,
                    new VertexAttributeDescriptor(VertexAttribute.Position, VertexAttributeFormat.Float32, 3),
                    new VertexAttributeDescriptor(VertexAttribute.Color, VertexAttributeFormat.UNorm8, 4));
                const MeshUpdateFlags fl = MeshUpdateFlags.DontValidateIndices | MeshUpdateFlags.DontRecalculateBounds | MeshUpdateFlags.DontResetBoneBounds | MeshUpdateFlags.DontNotifyMeshUsers;
                mesh.SetVertexBufferData(lease.Array, 0, 0, PointCount, 0, fl);
                var idx = new NativeArray<uint>(PointCount, Allocator.Persistent, NativeArrayOptions.UninitializedMemory);
                for (int i = 0; i < PointCount; i++) idx[i] = (uint)i;
                mesh.SetIndexBufferParams(PointCount, IndexFormat.UInt32);
                mesh.SetIndexBufferData(idx, 0, 0, PointCount, fl);
                idx.Dispose();
                mesh.SetSubMesh(0, new SubMeshDescriptor(0, PointCount, MeshTopology.Points) { bounds = new Bounds(Vector3.zero, Vector3.one * 2.2f) }, fl);
                mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 2.2f);
                _r.timings.mesh_upload_ms = step.Elapsed.TotalMilliseconds;
                _r.mesh_ok = mesh.GetIndexCount(0) == PointCount;

                lease.Release();
                _r.open_leases_after_release = ctx.OpenLeases;
                ok = true;
            }
            catch (Exception e) { _r.error = "points: " + e; }
            if (!ok) { Finish(false, core, ctx, gb, mesh); yield break; }

            // ---- draw a few frames ----
            var mpb = new MaterialPropertyBlock();
            mpb.SetBuffer("_Points", gb);
            var rp = new RenderParams(bufferMaterial) { worldBounds = new Bounds(Vector3.zero, Vector3.one * 10f), matProps = mpb };
            double sum = 0; int n = 0;
            for (int f = 0; f < 8; f++)
            {
                Graphics.DrawMesh(mesh, Matrix4x4.Translate(new Vector3(-0.9f, 0, 0)) * Matrix4x4.Scale(Vector3.one * 0.8f), meshMaterial, 0);
                Graphics.RenderPrimitives(rp, MeshTopology.Points, PointCount, 1);
                yield return null;
                if (f >= 3) { sum += Time.unscaledDeltaTime * 1000.0; n++; }
            }
            _r.timings.avg_frame_ms_with_1M_points = sum / Math.Max(1, n);

            _r.ok = _r.points == PointCount && _r.log_callbacks_received == 100 && _r.gpu_buffer_ok && _r.mesh_ok && _r.open_leases_after_release == 0;
            WriteJson();   // preliminary result in case the optional test below kills the process

            // ---- optional: [UnmanagedCallersOnly] back end ----
            try
            {
                if (!LogBridge.IsModeSupportedAtCompileTime(LogBridge.Mode.UnmanagedCallersOnly))
                    _r.log_backend_unmanaged_callers_only = "not compiled";
                else
                {
                    LogBridge.ResetCounters();
                    ctx.SetLogCallback(LogBridge.Mode.UnmanagedCallersOnly);
                    for (int i = 0; i < 100; i++) ctx.DebugLog(2, "uco " + i, true);
                    t0 = Time.realtimeSinceStartup;
                    while (LogBridge.Received < 100 && Time.realtimeSinceStartup - t0 < 5f) { }
                    _r.log_backend_unmanaged_callers_only = LogBridge.Received == 100 ? "ok" : ("partial " + LogBridge.Received);
                }
            }
            catch (Exception e) { _r.log_backend_unmanaged_callers_only = "exception " + e.GetType().Name + ": " + e.Message; }

            Finish(_r.ok, core, ctx, gb, mesh);
        }

        void WriteJson()
        {
            string json = JsonUtility.ToJson(_r, true);
            Debug.Log("[S1] result " + json);
            if (!string.IsNullOrEmpty(_outPath))
            {
                Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(_outPath)));
                File.WriteAllText(_outPath, json);
            }
        }

        void Finish(bool ok, NativeCore core = null, NativeContext ctx = null, GraphicsBuffer gb = null, Mesh mesh = null)
        {
            _r.ok = ok;
            try { ctx?.ClearLogCallback(); ctx?.Dispose(); core?.Dispose(); } catch (Exception e) { _r.error += " dispose: " + e.Message; }
            gb?.Dispose();
            if (mesh != null) Destroy(mesh);
            WriteJson();
            if (Application.isBatchMode) Application.Quit(ok ? 0 : 1);
        }
    }
}