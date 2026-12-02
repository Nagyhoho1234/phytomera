using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using Unity.Collections;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Debug = UnityEngine.Debug;

namespace RecSpike
{
    /// <summary>
    /// Off-screen capture per design 7.7: Update-driven frame loop, render requests into a RenderTexture,
    /// RGBA to NV12 compute pass, AsyncGPUReadback ring, ffmpeg over stdin. No screen capture, no WaitForEndOfFrame.
    /// Exit codes: 0 ok, 10 bad args, 11 software adapter refused, 12 ffmpeg missing/failed, 13 render failure.
    /// </summary>
    public sealed class CaptureRunner : MonoBehaviour
    {
        const int RingSize = 6;
        const int CounterBits = 20;

        Args _a;
        int _frames, _w, _h, _fps;
        string _codec, _format, _out, _ffmpeg;
        bool _png;

        Camera _cam;
        RenderTexture _rt;
        ComputeShader _cs;
        GraphicsBuffer _nv12;
        int _kY, _kUV;
        readonly List<Renderer> _bitRenderers = new List<Renderer>();
        Material _bitOn, _bitOff;
        Transform _camRoot;

        FfmpegSink _sink;
        readonly Queue<Slot> _inflight = new Queue<Slot>();
        readonly List<Slot> _allSlots = new List<Slot>();
        int _next;           // next frame to render
        int _submitted;
        bool _running, _finished;
        readonly Stopwatch _clock = new Stopwatch();
        double _renderStart, _renderEnd;
        GpuInfo _gpu;
        string _chartResult = "skipped";
        int _treeBranches;
        double _sumRenderMs, _maxRenderMs;
        string _effectiveEncoder;

        IEnumerator Start()
        {
            Application.targetFrameRate = -1;
            QualitySettings.vSyncCount = 0;
            Application.runInBackground = true;

            _a = new Args(Environment.GetCommandLineArgs());
            Debug.Log("[RecSpike] args: " + string.Join(" ", Environment.GetCommandLineArgs()));
            Debug.Log("[RecSpike] Unity " + Application.unityVersion + " batchmode=" + Application.isBatchMode
                + " renderPipeline=" + (GraphicsSettings.currentRenderPipeline != null ? GraphicsSettings.currentRenderPipeline.name : "none"));

            // ---- GPU gate (before anything else) ----
            _gpu = GpuGate.Inspect(_a.Str("fakeAdapterName", null));
            bool allowSoft = string.Equals(_a.Str("adapterPolicy", "refuse_software"), "allow_software", StringComparison.OrdinalIgnoreCase);
            if (_gpu.Software && !allowSoft)
            {
                Debug.LogError("[RecSpike] GPU GATE: software adapter refused (" + _gpu.Reason + "): " + _gpu.Name);
                Quit(11);
                yield break;
            }
            if (_gpu.Software) Debug.LogWarning("[RecSpike] GPU GATE: software adapter ALLOWED by policy: " + _gpu.Name);
            else Debug.Log("[RecSpike] GPU GATE: pass (hardware adapter " + _gpu.Name + ")");

            // ---- arguments ----
            _frames = _a.Int("frames", 300);
            _w = _a.Int("width", 1920);
            _h = _a.Int("height", 1080);
            _fps = _a.Int("fps", 30);
            _codec = _a.Str("codec", "h264_nvenc");
            _format = _a.Str("format", "nv12").ToLowerInvariant();
            _out = _a.Str("out", null);
            _ffmpeg = ResolveFfmpeg();
            Debug.Log("[RecSpike] ffmpeg executable: " + _ffmpeg);
            _png = _codec == "png";
            if (_out == null || _frames <= 0 || _w <= 0 || _h <= 0 || _fps <= 0 || (_w % 4) != 0 || (_h % 2) != 0
                || (_format != "nv12" && _format != "rgba") || (_png && _format != "rgba"))
            {
                Debug.LogError("[RecSpike] bad arguments (need -out, positive -frames/-width/-height/-fps, width%4==0, height even, png requires rgba)");
                Quit(10);
                yield break;
            }

            // ---- encoder probe ----
            _effectiveEncoder = _codec;
            if (_codec.EndsWith("_nvenc", StringComparison.Ordinal))
            {
                if (!GpuGate.ProbeNvenc(_ffmpeg, _codec))
                {
                    _effectiveEncoder = _codec.StartsWith("hevc") ? "libx265" : "libx264";
                    Debug.LogWarning("[RecSpike] NVENC probe failed, falling back to " + _effectiveEncoder);
                    if (GpuGate.Run(_ffmpeg, "-hide_banner -version", 8000, out int vc) == null || vc != 0)
                    {
                        Debug.LogError("[RecSpike] ffmpeg missing"); Quit(12); yield break;
                    }
                }
            }
            else if (GpuGate.Run(_ffmpeg, "-hide_banner -version", 8000, out int vc2) == null || vc2 != 0)
            {
                Debug.LogError("[RecSpike] ffmpeg missing"); Quit(12); yield break;
            }

            // ---- UI Toolkit chart check (off-screen panel) ----
            if (!_a.Has("nochart"))
            {
                string chartPath = _a.Str("chart", null);
                if (chartPath == null)
                {
                    string o = Path.GetFullPath(_out);
                    string dir = Path.HasExtension(o) ? Path.GetDirectoryName(o) : Path.GetDirectoryName(o.TrimEnd('\\', '/'));
                    chartPath = Path.Combine(dir, "s3_chart.png");
                }
                yield return ChartCheck.Run(this, chartPath, r => _chartResult = r);
                Debug.Log("[RecSpike] CHART " + _chartResult);
            }

            // ---- scene, targets, sink ----
            try { SetupScene(); StartSink(); }
            catch (Exception e)
            {
                Debug.LogError("[RecSpike] setup failed: " + e);
                Quit(13);
                yield break;
            }
            Time.captureDeltaTime = 1f / _fps;
            _clock.Start();
            _renderStart = _clock.Elapsed.TotalSeconds;
            _running = true;
        }

        const string DefaultLgplFfmpeg = @"E:\tools\ffmpeg-lgpl\ffmpeg-n8.1.4-win64-lgpl-shared-8.1\bin\ffmpeg.exe";

        /// <summary>-ffmpeg arg, else env CROPSIM_FFMPEG, else the LGPL build, else ffmpeg on PATH.</summary>
        string ResolveFfmpeg()
        {
            string p = _a.Str("ffmpeg", null);
            if (!string.IsNullOrEmpty(p)) return p;
            p = Environment.GetEnvironmentVariable("CROPSIM_FFMPEG");
            if (!string.IsNullOrEmpty(p)) return p;
            if (File.Exists(DefaultLgplFfmpeg)) return DefaultLgplFfmpeg;
            return "ffmpeg";
        }

        void SetupScene()
        {
            var treeMesh = TreeBuilder.Build(1234, 8, out _treeBranches);
            Debug.Log("[RecSpike] tree: branches=" + _treeBranches + " vertices=" + treeMesh.vertexCount);

            var tree = new GameObject("Tree");
            tree.AddComponent<MeshFilter>().sharedMesh = treeMesh;
            tree.AddComponent<MeshRenderer>().sharedMaterials = new[]
            {
                Resources.Load<Material>("RecWood"), Resources.Load<Material>("RecGlow"),
            };
            var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
            Destroy(ground.GetComponent<Collider>());
            ground.transform.localScale = new Vector3(2f, 1f, 2f);
            ground.GetComponent<Renderer>().sharedMaterial = Resources.Load<Material>("RecGround");

            var lightGo = new GameObject("Sun");
            var light = lightGo.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.1f;
            light.color = new Color(1f, 0.95f, 0.85f);
            light.shadows = LightShadows.Soft;
            lightGo.transform.rotation = Quaternion.Euler(48f, 35f, 0f);
            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.12f, 0.14f, 0.2f);

            var volGo = new GameObject("PostFx");
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            vol.sharedProfile = Resources.Load<VolumeProfile>("RecVolume");

            var camGo = new GameObject("CaptureCamera");
            _cam = camGo.AddComponent<Camera>();
            _cam.enabled = false;                       // rendered only through render requests
            _cam.clearFlags = CameraClearFlags.SolidColor;
            _cam.backgroundColor = new Color(0.02f, 0.03f, 0.06f);
            _cam.fieldOfView = 40f;
            _cam.nearClipPlane = 0.1f; _cam.farClipPlane = 100f;
            _cam.aspect = _w / (float)_h;
            _cam.allowHDR = true;
            var ad = camGo.AddComponent<UniversalAdditionalCameraData>();
            ad.renderPostProcessing = true;
            ad.antialiasing = AntialiasingMode.FastApproximateAntialiasing;
            _camRoot = camGo.transform;

            // frame counter overlay: 20 binary blocks, MSB left, parented to the camera
            _bitOn = Resources.Load<Material>("RecBitOn");
            _bitOff = Resources.Load<Material>("RecBitOff");
            float half = Mathf.Tan(_cam.fieldOfView * 0.5f * Mathf.Deg2Rad);
            float dist = 1f;
            float visH = 2f * half * dist, visW = visH * _cam.aspect;
            float size = visH * 0.03f, step = size * 1.25f;
            for (int i = 0; i < CounterBits; i++)
            {
                var c = GameObject.CreatePrimitive(PrimitiveType.Cube);
                Destroy(c.GetComponent<Collider>());
                c.transform.SetParent(_camRoot, false);
                c.transform.localScale = new Vector3(size, size, 0.001f);
                float x = -visW * 0.5f + size + i * step;
                float y = -visH * 0.5f + size * 1.2f;
                c.transform.localPosition = new Vector3(x, y, dist);
                var r = c.GetComponent<Renderer>();
                r.sharedMaterial = _bitOff;
                r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false;
                _bitRenderers.Add(r);
            }

            // render target: sRGB 8-bit, as the product would use
            var desc = new RenderTextureDescriptor(_w, _h, GraphicsFormat.R8G8B8A8_SRGB, GraphicsFormat.D32_SFloat_S8_UInt)
            {
                msaaSamples = 1, useMipMap = false, autoGenerateMips = false,
            };
            _rt = new RenderTexture(desc) { name = "CaptureRT", filterMode = FilterMode.Point };
            _rt.Create();

            int bytes = _format == "nv12" ? _w * _h * 3 / 2 : _w * _h * 4;
            if (_format == "nv12")
            {
                _cs = Resources.Load<ComputeShader>("Nv12");
                _kY = _cs.FindKernel("CSY"); _kUV = _cs.FindKernel("CSUV");
                _nv12 = new GraphicsBuffer(GraphicsBuffer.Target.Raw, bytes / 4, 4);
                _cs.SetInt("_W", _w); _cs.SetInt("_H", _h);
                _cs.SetInt("_Flip", _a.Int("flip", 1)); _cs.SetInt("_Encode", 1);
            }
            for (int i = 0; i < RingSize; i++)
            {
                var s = new Slot { Data = new NativeArray<byte>(bytes, Allocator.Persistent, NativeArrayOptions.UninitializedMemory) };
                _allSlots.Add(s);
            }
        }

        string BuildFfmpegArgs()
        {
            var ci = CultureInfo.InvariantCulture;
            var sb = new StringBuilder("-hide_banner -y -loglevel info -f rawvideo ");
            sb.Append(_format == "nv12" ? "-pix_fmt nv12 " : "-pix_fmt rgba ");
            sb.Append(string.Format(ci, "-s {0}x{1} -r {2} -i - ", _w, _h, _fps));
            // RGBA readback comes bottom-up (Unity RT convention); NV12 is flipped in the compute pass
            if (_format == "rgba") sb.Append("-vf vflip ");
            string enc = _effectiveEncoder;
            if (enc == "png")
            {
                Directory.CreateDirectory(_out);
                sb.Append("-c:v png -start_number 0 \"" + Path.Combine(_out, "frame_%05d.png") + "\"");
                return sb.ToString();
            }
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(_out)));
            if (enc == "h264_nvenc") sb.Append("-c:v h264_nvenc -preset p5 -rc vbr -cq 19 -b:v 0 ");
            else if (enc == "hevc_nvenc") sb.Append("-c:v hevc_nvenc -preset p5 -rc vbr -cq 22 -b:v 0 -tag:v hvc1 ");
            else if (enc == "libx264") sb.Append("-c:v libx264 -preset veryfast -crf 18 ");
            else if (enc == "libx265") sb.Append("-c:v libx265 -preset ultrafast -crf 24 -tag:v hvc1 -x265-params log-level=error ");
            else sb.Append("-c:v " + enc + " ");
            sb.Append("-pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -movflags +faststart ");
            sb.Append("\"" + _out + "\"");
            return sb.ToString();
        }

        void StartSink()
        {
            string args = BuildFfmpegArgs();
            Debug.Log("[RecSpike] ffmpeg " + args);
            _sink = new FfmpegSink(_ffmpeg, args, _clock);
            foreach (var s in _allSlots) _sink.Free.Enqueue(s);
        }

        void Update()
        {
            if (!_running || _finished) return;

            if (_sink.Failed) { Fail(12, "ffmpeg pipe failed: " + _sink.FailMessage); return; }

            // 1. hand completed readbacks to the writer thread, strictly in order
            while (_inflight.Count > 0)
            {
                var s = _inflight.Peek();
                if (s.Request.hasError) { Fail(13, "AsyncGPUReadback error at frame " + s.Frame); return; }
                if (!s.Request.done) break;
                _inflight.Dequeue();
                _sink.Enqueue(s);
            }

            // 2. render the next frame if a ring slot is free (bounded queue: frame k+6 waits for frame k)
            if (_next < _frames && _sink.Free.TryDequeue(out var slot))
            {
                var sw = Stopwatch.StartNew();
                RenderFrame(_next, slot);
                sw.Stop();
                double ms = sw.Elapsed.TotalMilliseconds;
                _sumRenderMs += ms; if (ms > _maxRenderMs) _maxRenderMs = ms;
                _inflight.Enqueue(slot);
                _next++;
                if (_next == _frames) _renderEnd = _clock.Elapsed.TotalSeconds;
            }

            if (_next >= _frames && _inflight.Count == 0) Complete();
        }

        void RenderFrame(int k, Slot slot)
        {
            // frame k is a pure function of k: orbit pose, counter bits
            float ang = k * 1.2f * Mathf.Deg2Rad;
            float r = 10f;
            _camRoot.position = new Vector3(Mathf.Sin(ang) * r, 4.2f + 0.6f * Mathf.Sin(k * 0.05f), Mathf.Cos(ang) * r);
            _camRoot.LookAt(new Vector3(0f, 3.6f, 0f));
            for (int i = 0; i < CounterBits; i++)
            {
                bool on = ((k >> (CounterBits - 1 - i)) & 1) != 0;
                _bitRenderers[i].sharedMaterial = on ? _bitOn : _bitOff;
            }

            var req = new UniversalRenderPipeline.SingleCameraRequest { destination = _rt, mipLevel = 0, face = CubemapFace.Unknown, slice = 0 };
            if (!RenderPipeline.SupportsRenderRequest(_cam, req)) { Fail(13, "render request not supported"); return; }
            RenderPipeline.SubmitRenderRequest(_cam, req);

            slot.Frame = k;
            if (_format == "nv12")
            {
                _cs.SetTexture(_kY, "_Src", _rt); _cs.SetBuffer(_kY, "_Dst", _nv12);
                _cs.SetTexture(_kUV, "_Src", _rt); _cs.SetBuffer(_kUV, "_Dst", _nv12);
                _cs.Dispatch(_kY, (_w / 4 + 7) / 8, (_h + 7) / 8, 1);
                _cs.Dispatch(_kUV, (_w / 4 + 7) / 8, (_h / 2 + 7) / 8, 1);
                var arr = slot.Data;
                slot.Request = AsyncGPUReadback.RequestIntoNativeArray(ref arr, _nv12, arr.Length, 0);
            }
            else
            {
                var arr = slot.Data;
                slot.Request = AsyncGPUReadback.RequestIntoNativeArray(ref arr, _rt, 0);
            }
        }

        void Complete()
        {
            _finished = true;
            double readbackDone = _clock.Elapsed.TotalSeconds;
            int code = _sink.Finish();
            double total = _clock.Elapsed.TotalSeconds;
            bool ok = code == 0 && !_sink.Failed && _sink.Written == _frames;
            double renderFps = _frames / Math.Max(1e-6, _sink.LastWriteSeconds - _renderStart);
            double e2eFps = _frames / Math.Max(1e-6, total - _renderStart);
            double encodeTail = total - _sink.LastWriteSeconds;
            Debug.Log(string.Format(CultureInfo.InvariantCulture,
                "[RecSpike] THROUGHPUT frames={0} written={1} {2}x{3}@{4} codec={5} format={6} api={7} gpu=\"{8}\" " +
                "pipe_fps={9:F1} end_to_end_fps={10:F1} loop_s={11:F3} encode_tail_s={12:F3} total_s={13:F3} " +
                "avg_render_submit_ms={14:F2} max_render_submit_ms={15:F2}",
                _frames, _sink.Written, _w, _h, _fps, _effectiveEncoder, _format, SystemInfo.graphicsDeviceType, _gpu.Name,
                renderFps, e2eFps, _sink.LastWriteSeconds - _renderStart, encodeTail, total - _renderStart,
                _sumRenderMs / _frames, _maxRenderMs));
            if (!ok) { Debug.LogError("[RecSpike] ffmpeg exit=" + code + " written=" + _sink.Written + " failed=" + _sink.FailMessage); Quit(12); return; }
            try { WriteManifest(code, renderFps, e2eFps, total - _renderStart); } catch (Exception e) { Debug.LogWarning("[RecSpike] manifest: " + e.Message); }
            Debug.Log("[RecSpike] DONE ok");
            Quit(0);
        }

        void WriteManifest(int ffCode, double pipeFps, double e2eFps, double totalS)
        {
            string sha = "n/a";
            string path = _png ? Path.Combine(_out, "manifest.json") : _out + ".manifest.json";
            if (!_png && File.Exists(_out))
                using (var f = File.OpenRead(_out)) sha = BitConverter.ToString(SHA256.Create().ComputeHash(f)).Replace("-", "").ToLowerInvariant();
            var ci = CultureInfo.InvariantCulture;
            var sb = new StringBuilder();
            sb.Append("{\n");
            sb.Append("  \"output\": \"" + Esc(_out) + "\",\n  \"sha256\": \"" + sha + "\",\n");
            sb.Append("  \"frames\": " + _frames + ",\n  \"width\": " + _w + ",\n  \"height\": " + _h + ",\n  \"fps\": " + _fps + ",\n");
            sb.Append("  \"codec\": \"" + _effectiveEncoder + "\",\n  \"format\": \"" + _format + "\",\n");
            sb.Append("  \"adapter\": {\"name\": \"" + Esc(_gpu.Name) + "\", \"vendor_id\": \"0x" + _gpu.VendorId.ToString("X") + "\", \"type\": \"" + _gpu.Type + "\", \"memory_mb\": " + _gpu.MemoryMb + ", \"version\": \"" + Esc(_gpu.Version) + "\"},\n");
            sb.Append("  \"session\": \"" + Esc(Environment.GetEnvironmentVariable("SESSIONNAME") ?? "") + "\",\n");
            sb.Append("  \"ffmpeg_args\": \"" + Esc(_sink.Arguments) + "\",\n");
            sb.Append("  \"ffmpeg_exe\": \"" + Esc(_ffmpeg) + "\",\n");
            sb.Append("  \"ffmpeg_exit\": " + ffCode + ",\n");
            sb.Append("  \"pipe_fps\": " + pipeFps.ToString("F2", ci) + ",\n  \"end_to_end_fps\": " + e2eFps.ToString("F2", ci) + ",\n  \"total_seconds\": " + totalS.ToString("F3", ci) + ",\n");
            sb.Append("  \"unity\": \"" + Application.unityVersion + "\"\n}\n");
            File.WriteAllText(path, sb.ToString());
        }

        static string Esc(string s) => (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"");

        void Fail(int code, string msg)
        {
            if (_finished) return;
            _finished = true;
            Debug.LogError("[RecSpike] FAIL: " + msg);
            try { _sink?.Dispose(); } catch { }
            Quit(code);
        }

        void Quit(int code)
        {
            _running = false; _finished = true;
            Debug.Log("[RecSpike] exit code " + code);
            Application.Quit(code);
        }

        void OnDestroy()
        {
            foreach (var s in _allSlots) if (s.Data.IsCreated) { try { s.Request.WaitForCompletion(); } catch { } }
            if (_nv12 != null) { _nv12.Release(); _nv12 = null; }
            foreach (var s in _allSlots) if (s.Data.IsCreated) s.Data.Dispose();
        }
    }
}
