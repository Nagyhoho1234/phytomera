using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using Unity.Collections;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Debug = UnityEngine.Debug;

namespace PcSpike
{
    /// <summary>Spike S2 driver: interactive orbit view, windowed benchmark (-bench), off-screen render (-offscreen).</summary>
    public class PcApp : MonoBehaviour
    {
        static readonly Color Background = new Color(0.04f, 0.05f, 0.08f, 1f);

        string _benchPath, _offPath;
        bool _rtBench;
        RenderTexture _benchRt;
        int _points = 2_000_000;
        Camera _cam;
        PointCloudRenderer _pc;
        NativeArray<PcPoint> _pts;
        NativeArray<uint> _day;
        float _orbit;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Boot()
        {
            var go = new GameObject("PcApp");
            DontDestroyOnLoad(go);
            go.AddComponent<PcApp>();
        }

        static string Arg(string name)
        {
            var a = Environment.GetCommandLineArgs();
            for (int i = 0; i < a.Length - 1; i++) if (a[i] == name) return a[i + 1];
            return null;
        }
        static bool HasArg(string name) { foreach (var a in Environment.GetCommandLineArgs()) if (a == name) return true; return false; }

        static bool IsSoftwareAdapter(string n)
        {
            n = n.ToLowerInvariant();
            return n.Contains("microsoft basic") || n.Contains("remote display") || n.Contains("warp") || n.Contains("software") || n.Contains("llvmpipe") || n.Contains("null device");
        }

        void Start()
        {
            Application.targetFrameRate = -1;
            QualitySettings.vSyncCount = 0;
            Application.runInBackground = true;
            _benchPath = Arg("-bench");
            _offPath = Arg("-offscreen");
            _rtBench = HasArg("-rtbench");
            var p = Arg("-points");
            if (p != null) _points = int.Parse(p, CultureInfo.InvariantCulture);

            string dev = SystemInfo.graphicsDeviceName;
            Debug.Log($"[PcSpike] graphicsDeviceName='{dev}' type={SystemInfo.graphicsDeviceType} vendor={SystemInfo.graphicsDeviceVendor} vram={SystemInfo.graphicsMemorySize} MB version='{SystemInfo.graphicsDeviceVersion}' compute={SystemInfo.supportsComputeShaders} screen={Screen.width}x{Screen.height} fullscreen={Screen.fullScreen} unity={Application.unityVersion}");
            if (IsSoftwareAdapter(dev) && _offPath != null)
            {
                Debug.LogError("[PcSpike] FAIL: software graphics adapter in recording mode");
                Application.Quit(3);
                return;
            }

            var camGo = new GameObject("Cam");
            _cam = camGo.AddComponent<Camera>();
            _cam.clearFlags = CameraClearFlags.SolidColor;
            _cam.backgroundColor = Background;
            _cam.nearClipPlane = 0.05f; _cam.farClipPlane = 50f; _cam.fieldOfView = 40f;
            var ad = camGo.AddComponent<UniversalAdditionalCameraData>();
            ad.requiresDepthTexture = true;
            ad.renderPostProcessing = false;
            ad.antialiasing = AntialiasingMode.None;
            PlaceCamera(0.6f);

            var sh = Resources.Load<Shader>("PcSplat");
            var cs = Resources.Load<ComputeShader>("PcDecimate");
            _pc = new PointCloudRenderer(sh, cs);

            if (_offPath != null) StartCoroutine(RunGuard(OffscreenRoutine()));
            else if (_benchPath != null) StartCoroutine(RunGuard(BenchRoutine()));
            else
            {
                Generate(_points);
            }
        }

        IEnumerator RunGuard(IEnumerator inner)
        {
            while (true)
            {
                bool more;
                try { more = inner.MoveNext(); }
                catch (Exception e) { Debug.LogError("[PcSpike] exception: " + e); Application.Quit(1); yield break; }
                if (!more) yield break;
                yield return inner.Current;
            }
        }

        void Generate(int n)
        {
            if (_pts.IsCreated) _pts.Dispose();
            if (_day.IsCreated) _day.Dispose();
            var sw = Stopwatch.StartNew();
            PointGen.Generate(n, 7u, out _pts, out _day);
            double tGen = sw.Elapsed.TotalMilliseconds;
            sw.Restart();
            _pc.Upload(_pts, _day);
            Debug.Log($"[PcSpike] generated {n} points in {tGen:F1} ms, uploaded to GraphicsBuffer in {sw.Elapsed.TotalMilliseconds:F1} ms ({n * 16L / 1048576} MB)");
        }

        void PlaceCamera(float angle)
        {
            const float r = 3.4f;
            _cam.transform.position = new Vector3(Mathf.Cos(angle) * r, 1.3f, Mathf.Sin(angle) * r);
            _cam.transform.LookAt(new Vector3(0f, 0.6f, 0f));
        }

        void Update()
        {
            if (_pc == null) return;
            if (_offPath == null && _benchPath == null)
            {
                _orbit += Time.deltaTime * 0.4f;
                PlaceCamera(_orbit);
                if (Input.GetKeyDown(KeyCode.Escape)) Application.Quit(0);
            }
            if (!_rtBench && _offPath == null) _pc.Draw(_cam);
        }

        // ---------------------------------------------------------------- off-screen
        IEnumerator OffscreenRoutine()
        {
            Generate(_points);
            EdlFeature.Enabled = Arg("-edl") != "0";
            string m = Arg("-mode");
            _pc.Mode = m != null ? (ColorMode)Enum.Parse(typeof(ColorMode), m, true) : ColorMode.Height;
            _cam.enabled = false;
            var rt = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { name = "PcOff" };
            rt.Create();
            PlaceCamera(0.6f);
            for (int f = 0; f < 3; f++) yield return null;   // let pipeline warm up
            var req = new UniversalRenderPipeline.SingleCameraRequest { destination = rt };
            if (!RenderPipeline.SupportsRenderRequest(_cam, req))
            {
                Debug.LogError("[PcSpike] render request not supported by pipeline");
                Application.Quit(2); yield break;
            }
            // _pc.Draw is issued by Update() each frame for _cam; submit the request in the same frame after it.
            yield return null;
            _pc.Draw(_cam);
            RenderPipeline.SubmitRenderRequest(_cam, req);
            var rb = AsyncGPUReadback.Request(rt, 0, TextureFormat.RGBA32);
            rb.WaitForCompletion();
            if (rb.hasError) { Debug.LogError("[PcSpike] readback error"); Application.Quit(2); yield break; }
            var data = rb.GetData<Color32>();
            int w = rt.width, h = rt.height;
            // AsyncGPUReadback rows start at the bottom for RenderTextures; Texture2D.LoadRawTextureData has the same convention
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, false, false);
            tex.SetPixelData(data, 0);
            tex.Apply();
            var bytes = tex.EncodeToPNG();
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(_offPath)));
            File.WriteAllBytes(_offPath, bytes);

            // Read the actual corner pixel so linear/sRGB conversion cannot count the clear colour as points.
            Color32 bg = data[0];
            long nonBg = 0;
            for (int i = 0; i < data.Length; i++)
            {
                var c = data[i];
                if (Mathf.Abs(c.r - bg.r) > 2 || Mathf.Abs(c.g - bg.g) > 2 || Mathf.Abs(c.b - bg.b) > 2) nonBg++;
            }
            Debug.Log($"[PcSpike] edl={EdlFeature.Enabled} mode={_pc.Mode} offscreen PNG {_offPath} {w}x{h} points={_pc.Count} bytes={bytes.Length} background=({bg.r},{bg.g},{bg.b}) nonBackgroundPixels={nonBg} of {data.Length}");
            Application.Quit(nonBg > 1000 ? 0 : 4);
        }

        // ---------------------------------------------------------------- benchmark
        [Serializable] class Entry
        {
            public int points, budget, frames; public string colorMode; public bool edl;
            public double wall_ms_mean, wall_ms_p95, fps_mean, gpu_ms_mean, gpu_ms_p95, cpu_ms_mean, cpu_ms_p95;
            public int gpu_samples; public long vram_used_mib;
        }
        [Serializable] class Report
        {
            public string device, api, unity, resolution, note;
            public bool software_adapter;
            public long vram_baseline_mib;
            public int frames_per_config, warmup_frames;
            public List<Entry> entries = new List<Entry>();
        }

        static double Mean(List<double> v) { if (v.Count == 0) return 0; double s = 0; foreach (var x in v) s += x; return s / v.Count; }
        static double P95(List<double> v) { if (v.Count == 0) return 0; var a = v.ToArray(); Array.Sort(a); return a[Mathf.Min(a.Length - 1, (int)(a.Length * 0.95))]; }

        static long VramUsedMiB()
        {
            try
            {
                var psi = new ProcessStartInfo("nvidia-smi", "--query-gpu=memory.used --format=csv,noheader,nounits") { UseShellExecute = false, RedirectStandardOutput = true, CreateNoWindow = true };
                using (var p = Process.Start(psi)) { string s = p.StandardOutput.ReadLine(); p.WaitForExit(); return long.Parse(s.Trim(), CultureInfo.InvariantCulture); }
            }
            catch { return -1; }
        }

        IEnumerator BenchRoutine()
        {
            const int Frames = 600, Warm = 40;
            var rep = new Report
            {
                device = SystemInfo.graphicsDeviceName, api = SystemInfo.graphicsDeviceType.ToString(), unity = Application.unityVersion,
                resolution = $"{Screen.width}x{Screen.height}", software_adapter = IsSoftwareAdapter(SystemInfo.graphicsDeviceName),
                frames_per_config = Frames, warmup_frames = Warm,
                note = "wall = unscaled frame-to-frame time (vsync off); gpu/cpu from FrameTimingManager",
                vram_baseline_mib = VramUsedMiB(),
            };
            if (_rtBench)
            {
                // no window present: camera disabled, one render request into a 1080p RenderTexture per frame
                _cam.enabled = false;
                _benchRt = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                _benchRt.Create();
                rep.resolution = "1920x1080 (render texture, no present, GPU-synchronised per frame by 1-px readback)";
            }
            var timings = new FrameTiming[1];
            int[] counts = { 1_000_000, 2_000_000, 5_000_000, 10_000_000 };
            var modes = (ColorMode[])Enum.GetValues(typeof(ColorMode));

            foreach (int n in counts)
            {
                Generate(n);
                yield return null;
                foreach (bool edl in new[] { false, true })
                    foreach (var mode in modes)
                    {
                        yield return RunConfig(rep, n, n, mode, edl, Frames, Warm, timings);
                    }
            }
            // decimation: 10 M source rendered with budgets (compute pass included in the timings)
            _pc.SetBudget(2_000_000); // 10 M cloud still loaded
            foreach (int budget in new[] { 2_000_000, 5_000_000 })
                foreach (bool edl in new[] { false, true })
                    yield return RunConfig(rep, 10_000_000, budget, ColorMode.Height, edl, Frames, Warm, timings);

            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(_benchPath)));
            File.WriteAllText(_benchPath, JsonUtility.ToJson(rep, true), new UTF8Encoding(false));
            Debug.Log($"[PcSpike] bench written {_benchPath} entries={rep.entries.Count}");
            Application.Quit(0);
        }

        IEnumerator RunConfig(Report rep, int n, int budget, ColorMode mode, bool edl, int frames, int warm, FrameTiming[] ft)
        {
            _pc.SetBudget(budget);
            _pc.Mode = mode;
            EdlFeature.Enabled = edl;
            var wall = new List<double>(frames); var gpu = new List<double>(frames); var cpu = new List<double>(frames);
            float ang = 0f;
            for (int f = 0; f < warm + frames; f++)
            {
                ang = f * 0.0105f;       // one full orbit per ~600 frames
                PlaceCamera(ang);
                yield return null;      // Update() issues the draw for this frame (window mode)
                if (_rtBench)
                {
                    _pc.Draw(_cam);
                    var rq = new UniversalRenderPipeline.SingleCameraRequest { destination = _benchRt };
                    RenderPipeline.SubmitRenderRequest(_cam, rq);
                    // serialise CPU and GPU: wait for a 1-pixel readback so wall time includes the GPU work of this frame
                    AsyncGPUReadback.Request(_benchRt, 0, 0, 1, 0, 1, 0, 1, TextureFormat.RGBA32).WaitForCompletion();
                }
                FrameTimingManager.CaptureFrameTimings();
                uint got = FrameTimingManager.GetLatestTimings(1, ft);
                if (f >= warm)
                {
                    wall.Add(Time.unscaledDeltaTime * 1000.0);
                    if (got > 0)
                    {
                        if (ft[0].gpuFrameTime > 0) gpu.Add(ft[0].gpuFrameTime);
                        if (ft[0].cpuFrameTime > 0) cpu.Add(ft[0].cpuFrameTime);
                    }
                }
            }
            var e = new Entry
            {
                points = n, budget = budget, frames = frames, colorMode = mode.ToString(), edl = edl,
                wall_ms_mean = Mean(wall), wall_ms_p95 = P95(wall), gpu_ms_mean = Mean(gpu), gpu_ms_p95 = P95(gpu),
                cpu_ms_mean = Mean(cpu), cpu_ms_p95 = P95(cpu), gpu_samples = gpu.Count,
            };
            e.fps_mean = e.wall_ms_mean > 0 ? 1000.0 / e.wall_ms_mean : 0;
            if (!edl && mode == ColorMode.Height) e.vram_used_mib = VramUsedMiB();
            rep.entries.Add(e);
            Debug.Log($"[PcSpike] n={n} budget={budget} {mode} edl={edl}: wall {e.wall_ms_mean:F2}/{e.wall_ms_p95:F2} ms ({e.fps_mean:F1} fps) gpu {e.gpu_ms_mean:F2}/{e.gpu_ms_p95:F2} ms cpu {e.cpu_ms_mean:F2} ms");
        }

        void OnDestroy()
        {
            _pc?.Dispose();
            if (_pts.IsCreated) _pts.Dispose();
            if (_day.IsCreated) _day.Dispose();
        }
    }
}
