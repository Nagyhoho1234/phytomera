using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using CropSim.Core;
using CropSim.Native;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    /// <summary>Presentation of the native daily simulation. No crop growth equations live in Unity.</summary>
    public sealed class SimulationController : MonoBehaviour
    {
        [DllImport("kernel32.dll")] static extern uint SetErrorMode(uint mode);
        public Camera PlantCamera;
        public Material PlantMaterial;
        public PanelSettings Panel;
        public readonly Timeline Timeline = new Timeline();
        public RunReport Report { get; private set; }
        public SimulationSession Simulation { get; private set; }
        public string OutputDirectory { get; private set; }
        NativeCore _core;
        NativeContext _context;
        Mesh _mesh;
        MeshFilter _filter;
        MeshRenderer _renderer;
        VisualElement _root;
        Label _status, _day;
        SliderInt _slider;
        DropdownField _crop, _variant, _paramset;
        TextField _seed;
        Button _run;
        Toggle _cloudToggle;
        MetricsChart _chart;
        Foldout _parametersPanel;
        string _language = "en";
        bool _busy;
        float _elapsed;
        JObject _final;
        NativeJob _activeJob;
        ScannerSession _scanner;
        PointCloudRenderer _cloud;
        int _scanDay = -1;
        int _plantReturns;
        bool _showCloud;
        public bool Recording { get; set; }
        public bool IsBusy => _busy;
        public int CurrentDay => Timeline.Current?.Day ?? 0;
        public void SetCaptureView(bool capture)
        {
            _renderer.enabled = capture || !_showCloud;
        }

        public static string Arg(string name, string fallback = null)
        {
            var args = Environment.GetCommandLineArgs();
            for (int i = 0; i + 1 < args.Length; i++) if (args[i] == name) return args[i + 1];
            return fallback;
        }
        public static bool HasArg(string name) => Environment.GetCommandLineArgs().Contains(name);
        public static string DataDirectory
        {
            get
            {
                string configured = Environment.GetEnvironmentVariable("CROPSIM_DATA_DIR");
                if (!string.IsNullOrEmpty(configured)) return configured;
                string packaged = Path.GetFullPath(Path.Combine(Application.dataPath, "..", "data"));
                return Directory.Exists(packaged) ? packaged : Path.Combine(NativePaths.RepoRoot, "data");
            }
        }
        IEnumerator Start() => Guarded(Startup());
        IEnumerator Guarded(IEnumerator routine)
        {
            var stack = new Stack<IEnumerator>(); stack.Push(routine);
            try
            {
                while (stack.Count != 0)
                {
                    object next = null; bool moved = false; Exception failure = null;
                    try { moved = stack.Peek().MoveNext(); if (moved) next = stack.Peek().Current; }
                    catch (Exception e) { failure = e; }
                    if (failure != null) { _busy = false; _run?.SetEnabled(true); Fail(failure); yield break; }
                    if (!moved) { (stack.Pop() as IDisposable)?.Dispose(); continue; }
                    if (next is IEnumerator nested) stack.Push(nested); else yield return next;
                }
            }
            finally { while (stack.Count != 0) (stack.Pop() as IDisposable)?.Dispose(); }
        }
        IEnumerator Startup()
        {
#if UNITY_STANDALONE_WIN || UNITY_EDITOR_WIN
            SetErrorMode(0x8003);
#endif
            Application.SetStackTraceLogType(LogType.Error, StackTraceLogType.Full);
            OutputDirectory = Path.GetFullPath(Arg("-output", Path.Combine(Application.persistentDataPath, "runs")));
            Directory.CreateDirectory(OutputDirectory);
            var plant = new GameObject("Simulated plant"); _filter = plant.AddComponent<MeshFilter>(); _renderer = plant.AddComponent<MeshRenderer>();
            _mesh = new Mesh { name = "Daily native plant", indexFormat = IndexFormat.UInt32 }; _filter.sharedMesh = _mesh; _renderer.sharedMaterial = PlantMaterial;
            SetupUi();
            try
            {
                _core = NativeCore.Load(NativePaths.ResolveDll(), Application.isEditor ? NativeCore.DefaultShadowDir(NativePaths.ProjectRoot) : null);
                _context = _core.CreateContext();
                _status.text = "Ready. Choose crop, parameter set and model variant.";
            }
            catch (Exception e) { Fail(e); yield break; }
            yield return null;
            string spec = Arg("-runSpec");
            if (HasArg("-bundle")) yield return RunScenario("{}", Arg("-bundle"));
            else if (spec != null) yield return RunScenario(File.ReadAllText(spec));
            else if (HasArg("-selftest") || HasArg("-capture")) yield return RunScenario(DefaultSpec(Arg("-crop", "tomato"), Arg("-variant", "B"), 42, Arg("-paramset")));
            if (HasArg("-scan") && Report != null)
            {
                int peak = Report.Days.Select((day, index) => new { day, index }).OrderByDescending(item => item.day.Get("leaf_area_m2")).First().index;
                if (int.TryParse(Arg("-scanDay"), out int selected)) peak = selected;
                ShowIndex(peak);
                yield return ScanCurrent(false);
                if (_scanDay != CurrentDay || _cloud == null || _plantReturns == 0) throw new InvalidOperationException("Scanner selftest produced no plant returns.");
                _showCloud = true; _renderer.enabled = false; yield return null;
            }
            if (HasArg("-capture") && Report != null)
                yield return GetComponent<GrowthRecorder>().Capture(Arg("-capture"), 300, 30, result => { if (!result) Fail(new Exception("Capture failed; see log.")); });
            if (HasArg("-selftest"))
            {
                if (Report == null || Report.Days.Count < 2) { Fail(new Exception("Selftest did not create a complete daily run.")); yield break; }
                Export();
                string lifecycle = _final?["lifecycle"]?.ToString(Formatting.None) ?? "{}";
                File.WriteAllText(Path.Combine(OutputDirectory, "player_selftest.json"), new JObject { ["ok"] = true, ["days"] = Report.Days.Count, ["last_day"] = Report.Days.Last().Day, ["crop"] = Report.Crop, ["hash"] = Report.Days.Last().StateHash, ["lifecycle"] = JObject.Parse(lifecycle), ["adapter"] = SystemInfo.graphicsDeviceName }.ToString());
                yield return null; Application.Quit(0);
            }
        }
        string DefaultSpec(string crop, string variant, ulong seed, string paramset)
        {
            var spec = new JObject { ["template"] = Path.Combine(DataDirectory, "crops", crop, crop + ".yaml"), ["seed"] = seed, ["variant"] = variant };
            if (!string.IsNullOrEmpty(paramset) && paramset != "default") spec["paramset"] = paramset;
            return spec.ToString(Formatting.None);
        }
        void SetupUi()
        {
            string priorCrop = _crop?.value ?? "tomato", priorVariant = _variant?.value ?? "B", priorSet = _paramset?.value ?? "default", priorSeed = _seed?.value ?? "42";
            var document = GetComponent<UIDocument>() ?? gameObject.AddComponent<UIDocument>(); document.panelSettings = Panel;
            _root = document.rootVisualElement; _root.Clear(); _root.style.unityFont = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            _root.style.color = new Color(.88f, .94f, 1); _root.style.fontSize = 14;
            var side = new ScrollView(); side.style.width = 360; side.style.maxHeight = Length.Percent(95); side.style.backgroundColor = new Color(.035f, .055f, .09f, .95f); side.style.paddingLeft = 14; side.style.paddingRight = 14; side.style.paddingTop = 12; side.style.paddingBottom = 12; side.style.marginLeft = 12; side.style.marginTop = 12;
            _root.Add(side);
            var heading = new Label(Labels.Get("title", _language)); heading.style.fontSize = 20; heading.style.unityFontStyleAndWeight = FontStyle.Bold; side.Add(heading);
            side.Add(new Label(Labels.Get("evidence", _language)) { style = { whiteSpace = WhiteSpace.Normal, fontSize = 11 } });
            var language = new DropdownField("Language / Nyelv", new List<string> { "en", "hu" }, _language == "hu" ? 1 : 0); language.RegisterValueChangedCallback(e => { _language = e.newValue; if (Report != null) Report.Language = _language; SetupUi(); }); side.Add(language);
            var crops = new List<string> { "tomato", "maize", "potato" }; _crop = new DropdownField(Labels.Get("crop", _language), crops, Math.Max(0, crops.IndexOf(priorCrop))); side.Add(_crop);
            _paramset = new DropdownField("Parameter set", new List<string> { "default" }, 0); side.Add(_paramset); _crop.RegisterValueChangedCallback(e => RefreshParamsets()); RefreshParamsets();
            if (_paramset.choices.Contains(priorSet)) _paramset.SetValueWithoutNotify(priorSet);
            var variants = new List<string> { "B", "F", "S" }; _variant = new DropdownField("Model", variants, Math.Max(0, variants.IndexOf(priorVariant))); side.Add(_variant);
            _seed = new TextField("Seed") { value = priorSeed }; side.Add(_seed);
            _run = new Button(() => { if (!ulong.TryParse(_seed.value, out ulong seed)) { _status.text = "Seed must be an unsigned integer."; return; } StartCoroutine(Guarded(RunScenario(DefaultSpec(_crop.value, _variant.value, seed, _paramset.value)))); }) { text = Labels.Get("run", _language) }; side.Add(_run);
            side.Add(new Button(() => _activeJob?.Cancel()) { text = "Cancel active job" });
            var play = new Button(() => Timeline.Playing = !Timeline.Playing) { text = Labels.Get("play", _language) }; side.Add(play);
            side.Add(new Button(() => { Timeline.Step(); ShowIndex(Timeline.Index); }) { text = Labels.Get("step", _language) });
            _slider = new SliderInt(0, Math.Max(0, Timeline.Days.Count - 1)); _slider.RegisterValueChangedCallback(e => { if (!_busy && Timeline.Days.Count != 0) ShowIndex(e.newValue); }); side.Add(_slider);
            _day = new Label(); side.Add(_day);
            _chart = new MetricsChart { Days = Timeline.Days }; _chart.style.height = 140; side.Add(_chart);
            var metric = new DropdownField("Chart metric", new List<string> { "height_m", "leaf_area_m2", "leaf_count", "biomass_g", "harvest_g" }, 0);
            metric.RegisterValueChangedCallback(e => { _chart.Metric = e.newValue; _chart.MarkDirtyRepaint(); }); side.Add(metric);
            side.Add(new Button(FitCamera) { text = "Fit plant in view" });
            side.Add(new Label("Right-drag to orbit; mouse wheel to zoom.") { style = { fontSize = 11 } });
            _parametersPanel = new Foldout { text = "Parameters and evidence", value = false }; side.Add(_parametersPanel); RefreshEvidence();
            side.Add(new Button(() => GUIUtility.systemCopyBuffer = TableExport.Tsv(Timeline.Days)) { text = Labels.Get("copy", _language) });
            side.Add(new Button(Export) { text = Labels.Get("export", _language) });
            side.Add(new Button(() => { if (!_busy && !Recording && Simulation != null) { try { Simulation.SaveBundle(Path.Combine(OutputDirectory, "run.csim.json")); _status.text = "Standalone run bundle saved."; } catch (Exception e) { Fail(e); } } }) { text = "Save standalone run bundle" });
            var loadPath = new TextField("Bundle path") { value = Path.Combine(OutputDirectory, "run.csim.json") }; side.Add(loadPath);
            side.Add(new Button(() => StartCoroutine(Guarded(RunScenario("{}", loadPath.value)))) { text = "Load run bundle" });
            side.Add(new Button(() => { if (!_busy && !Recording && Simulation != null) { try { Simulation.ExportMesh(Path.Combine(OutputDirectory, "plant_day_" + CurrentDay + ".obj"), CurrentDay); Simulation.ExportOrgans(Path.Combine(OutputDirectory, "organs_day_" + CurrentDay + ".json"), CurrentDay); _status.text = "Geometry and organ records saved."; } catch (Exception e) { Fail(e); } } }) { text = "Export current geometry and organs" });
            side.Add(new Button(() => StartCoroutine(Guarded(ScanCurrent(false)))) { text = "Scan current day (soil occludes)" });
            side.Add(new Button(() => StartCoroutine(Guarded(ScanCurrent(true)))) { text = "Scan see-through soil (FICTION)" });
            _cloudToggle = new Toggle("Point cloud view") { value = _showCloud }; _cloudToggle.RegisterValueChangedCallback(e => { _showCloud = e.newValue; _renderer.enabled = !_showCloud; }); side.Add(_cloudToggle);
            var colour = new DropdownField("Cloud colour", new List<string> { "Intensity", "Height", "ReturnNumber", "Label", "Day" }, 1);
            colour.RegisterValueChangedCallback(e => { if (_cloud != null) _cloud.Mode = (ColorMode)Enum.Parse(typeof(ColorMode), e.newValue); }); side.Add(colour);
            side.Add(new Button(() => { if (!_busy && Simulation != null) StartCoroutine(Guarded(GetComponent<GrowthRecorder>().Capture(Path.Combine(OutputDirectory, "growth.mp4"), 300, 30, ok => _status.text = ok ? "Video saved." : "Capture failed; see log."))); }) { text = Labels.Get("record", _language) });
            _status = new Label { text = _busy ? "Running…" : "Ready.", style = { whiteSpace = WhiteSpace.Normal, marginTop = 10 } }; side.Add(_status);
            if (Timeline.Days.Count != 0) ShowIndex(Timeline.Index);
        }
        void RefreshParamsets()
        {
            string directory = Path.Combine(DataDirectory, "crops", _crop.value, "paramsets");
            _paramset.choices = new List<string> { "default" };
            if (Directory.Exists(directory)) _paramset.choices.AddRange(Directory.GetFiles(directory, "*.yaml").Select(Path.GetFileNameWithoutExtension).OrderBy(x => x));
            _paramset.SetValueWithoutNotify("default");
        }
        public IEnumerator RunScenario(string json, string bundlePath = null)
        {
            if (_busy || Recording) yield break;
            _busy = true; _run.SetEnabled(false); Timeline.Playing = false;
            Timeline.Load(Array.Empty<DaySummary>()); _mesh.Clear(); _final = null;
            _showCloud = false; _renderer.enabled = true; _cloudToggle?.SetValueWithoutNotify(false);
            Exception failure = null;
            try
            {
                _cloud?.Dispose(); _cloud = null; _scanner?.Dispose(); _scanner = null; _scanDay = -1;
                Simulation?.Dispose(); Simulation = null; Report = null;
                Simulation = bundlePath == null ? new SimulationSession(_core, _context, json) : SimulationSession.LoadBundle(_core, _context, bundlePath);
                var input = JObject.Parse(json);
                var initial = JObject.Parse(Simulation.Snapshot(0));
                string diagnostics = Simulation.Diagnostics();
                var provenance = JObject.Parse(diagnostics);
                Report = new RunReport { Crop = initial.Value<string>("crop") ?? "", Variant = initial.Value<string>("variant") ?? "B", Seed = ulong.Parse(provenance["seed"]?.ToString(Formatting.None) ?? "42", CultureInfo.InvariantCulture), Language = _language, Provenance = diagnostics };
                Report.ProvenanceSummary = "Template hash " + provenance["template_hash"]?.ToString(Formatting.None) + ". " + provenance["limits"]?.ToString() + " Full source records: provenance.json.";
                _activeJob = Simulation.RunUntilEndAsync();
            }
            catch (Exception e) { failure = e; }
            if (failure != null) { _busy = false; _run.SetEnabled(true); Fail(failure); yield break; }
            while (_activeJob != null)
            {
                bool done = false;
                try { done = _activeJob.IsComplete; _status.text = "Simulating " + Math.Round(100 * _activeJob.Progress) + "%"; }
                catch (Exception e) { failure = e; done = true; }
                if (done)
                {
                    try { if (failure == null) _activeJob.Complete(); }
                    catch (Exception e) { failure = e; }
                    finally { _activeJob.Dispose(); _activeJob = null; }
                    break;
                }
                yield return null;
            }
            if (failure != null) { _busy = false; _run.SetEnabled(true); Fail(failure); yield break; }
            int finalDay = Simulation.CurrentDay;
            for (int day = 0; day <= finalDay; day++)
            {
                JObject snapshot = JObject.Parse(Simulation.Snapshot(day));
                var summary = new DaySummary { Day = day, Stage = snapshot.Value<string>("stage") ?? "", StateHash = Simulation.StateHash(day) };
                var metrics = snapshot["metrics"] as JObject;
                if (metrics != null) foreach (var property in metrics.Properties()) if (property.Value.Type == JTokenType.Float || property.Value.Type == JTokenType.Integer) summary.Metrics[property.Name] = property.Value.Value<double>();
                Report.Days.Add(summary); _final = snapshot;
                if (day % 30 == 0) { _status.text = "Reading day " + day + " / " + finalDay; yield return null; }
            }
            var firstHarvest = Report.Days.FirstOrDefault(day => day.Get("harvest_g") > 0);
            Report.Lifecycle = (_final["lifecycle"]?["stop_reason"]?.ToString() ?? "configured endpoint") + "; last day " + finalDay + "; configured earliest harvest " + (_final["lifecycle"]?["first_harvest_day"]?.ToString() ?? "not specified") + "; actual first harvest " + (firstHarvest == null ? "not reached" : firstHarvest.Day.ToString(CultureInfo.InvariantCulture)) + ". Maturity, harvest and management termination are separate events.";
            Timeline.Load(Report.Days); _slider.highValue = Math.Max(0, Timeline.Days.Count - 1); _chart.Days = Timeline.Days;
            _busy = false; _run.SetEnabled(true); ShowIndex(Timeline.Days.Count - 1); FitCamera();
            _status.text = "Completed: " + Report.Crop + ", " + Report.Lifecycle;
            RefreshEvidence();
            File.WriteAllText(Path.Combine(OutputDirectory, "run_spec.json"), json); File.WriteAllText(Path.Combine(OutputDirectory, "provenance.json"), Report.Provenance);
            Debug.Log("[CropSim] crop=" + Report.Crop + " final_day=" + finalDay + " hash=" + Timeline.Current.StateHash + " " + Report.Lifecycle);
        }
        public void ShowIndex(int index)
        {
            if (Simulation == null || Timeline.Days.Count == 0) return;
            var summary = Timeline.SeekIndex(index); _slider.SetValueWithoutNotify(Timeline.Index);
            _day.text = Labels.Get("day", _language) + " " + summary.Day + " · " + summary.Stage + "\nheight " + summary.Get("height_m").ToString("F3", CultureInfo.InvariantCulture) + " m · leaf area " + summary.Get("leaf_area_m2").ToString("F3", CultureInfo.InvariantCulture) + " m²";
            var copy = Simulation.GetMesh(summary.Day); var positions = new Vector3[copy.Vertices.Length]; var normals = new Vector3[positions.Length]; var colors = new Color32[positions.Length];
            for (int i = 0; i < positions.Length; i++) { var v = copy.Vertices[i]; positions[i] = new Vector3(v.x, v.y, v.z); normals[i] = new Vector3(v.nx, v.ny, v.nz); colors[i] = new Color32((byte)v.rgba, (byte)(v.rgba >> 8), (byte)(v.rgba >> 16), (byte)(v.rgba >> 24)); }
            _mesh.Clear(); _mesh.vertices = positions; _mesh.normals = normals; _mesh.colors32 = colors; _mesh.triangles = copy.Indices; _mesh.RecalculateBounds(); _chart?.MarkDirtyRepaint();
        }
        IEnumerator ScanCurrent(bool fiction)
        {
            if (_busy || Recording || Simulation == null || Timeline.Days.Count == 0) yield break;
            Timeline.Playing = false; _busy = true; _run.SetEnabled(false); int day = CurrentDay;
            Exception failure = null;
            try
            {
                _scanner?.Dispose();
                var b = _mesh.bounds; float r = Mathf.Max(.4f, b.extents.magnitude);
                // Native scanner coordinates are right-handed, Z up, metres.
                var scanner = new JObject { ["positions"] = new JArray { new JArray(b.center.x + 2 * r, b.center.z, b.center.y) }, ["target"] = new JArray(b.center.x, b.center.z, b.center.y), ["angular_step_deg"] = .75, ["fov_deg"] = 65, ["max_range_m"] = 100, ["range_noise_m"] = .001 };
                _scanner = new ScannerSession(_core, _context, scanner.ToString(Formatting.None));
                _activeJob = _scanner.Run(Simulation, day, fiction);
            }
            catch (Exception e) { failure = e; }
            while (_activeJob != null)
            {
                bool done = false;
                try { done = _activeJob.IsComplete; }
                catch (Exception e) { failure = e; done = true; }
                if (done)
                {
                    try { if (failure == null) _activeJob.Complete(); } catch (Exception e) { failure = e; }
                    finally { _activeJob.Dispose(); _activeJob = null; }
                    break;
                }
                _status.text = "Scanning day " + day; yield return null;
            }
            try
            {
                if (failure != null) throw failure;
                var points = _scanner.Points(); _plantReturns = points.Count(p => p.organ_id != 0); _cloud?.Dispose(); _cloud = null;
                if (points.Length != 0)
                {
                    var display = new Unity.Collections.NativeArray<PcPoint>(points.Length, Unity.Collections.Allocator.Temp);
                    var extra = new Unity.Collections.NativeArray<uint>(points.Length, Unity.Collections.Allocator.Temp);
                    try
                    {
                        for (int i = 0; i < points.Length; i++)
                        {
                            var p = points[i]; uint intensity = (uint)Mathf.RoundToInt(Mathf.Clamp01(p.intensity) * 65535);
                            display[i] = new PcPoint { pos = new Vector3((float)p.x, (float)p.z, (float)p.y), packed = intensity | (1u << 16) | ((uint)p.organ_class << 22) }; extra[i] = p.day;
                        }
                        _cloud = new PointCloudRenderer(Resources.Load<Shader>("PcSplat"), Resources.Load<ComputeShader>("PcDecimate")) { DayMax = Simulation.CurrentDay, HeightRange = new Vector2(below(), Math.Max(.1f, _mesh.bounds.max.y)) };
                        _cloud.Upload(display, extra); _cloud.SetBudget(Math.Min(points.Length, 500000));
                    }
                    finally { display.Dispose(); extra.Dispose(); }
                }
                _scanDay = day; _scanner.Export(Path.Combine(OutputDirectory, "scan_day_" + day + ".ply"), "ply");
                var statistics = JObject.Parse(_scanner.Statistics()); statistics["plant_returns"] = _plantReturns;
                statistics["simulated_data"] = true; statistics["day"] = day; statistics["state_hash"] = Simulation.StateHash(day);
                statistics["crop"] = Report.Crop; statistics["seed"] = Report.Seed;
                statistics["organ_class_counts"] = JObject.FromObject(points.GroupBy(p => p.organ_class).ToDictionary(group => group.Key.ToString(CultureInfo.InvariantCulture), group => group.Count()));
                File.WriteAllText(Path.Combine(OutputDirectory, "scan_day_" + day + ".json"), statistics.ToString());
                _status.text = points.Length + " simulated TLS returns (" + _plantReturns + " plant) at day " + day + (fiction ? "; see-through soil FICTION." : "; soil occludes underground organs.");
            }
            catch (Exception e) { Fail(e); }
            finally { _busy = false; _run.SetEnabled(true); }
        }
        float below() => _mesh.bounds.min.y;
        void FitCamera()
        {
            var bounds = _mesh.bounds; float extent = Math.Max(.3f, bounds.extents.magnitude);
            PlantCamera.transform.position = bounds.center + new Vector3(1.7f, .6f, -2.7f) * extent;
            PlantCamera.transform.LookAt(bounds.center); PlantCamera.nearClipPlane = .005f; PlantCamera.farClipPlane = Math.Max(100, extent * 20);
        }
        void RefreshEvidence()
        {
            if (_parametersPanel == null) return; _parametersPanel.contentContainer.Clear();
            if (Report == null) return;
            var parameters = JObject.Parse(Report.Provenance)["used_parameters"] as JObject;
            if (parameters == null) return;
            foreach (var parameter in parameters.Properties())
            {
                string text = parameter.Name + " = " + parameter.Value["v"]?.ToString(Formatting.None) + " [" + parameter.Value["conf"] + "] " + parameter.Value["unit"] + " " + parameter.Value["rows"]?.ToString(Formatting.None);
                _parametersPanel.Add(new Label(text) { style = { whiteSpace = WhiteSpace.Normal, fontSize = 11, marginBottom = 5 } });
            }
        }
        public void Export()
        {
            if (Report == null || Report.Days.Count == 0) return;
            try { Report.Language = _language; ReportWriter.WriteDocx(Path.Combine(OutputDirectory, "report_" + _language + ".docx"), Report); File.WriteAllText(Path.Combine(OutputDirectory, "metrics.tsv"), TableExport.Tsv(Report.Days)); _status.text = "Report and table saved in " + OutputDirectory; }
            catch (Exception e) { Fail(e); }
        }
        void Update()
        {
            if (!Recording && !_busy && Timeline.Days.Count != 0 && Input.mousePosition.x > Screen.width * .26f)
            {
                var target = _mesh.bounds.center;
                if (Input.GetMouseButton(1))
                {
                    PlantCamera.transform.RotateAround(target, Vector3.up, Input.GetAxis("Mouse X") * 3);
                    PlantCamera.transform.RotateAround(target, PlantCamera.transform.right, -Input.GetAxis("Mouse Y") * 3);
                    PlantCamera.transform.LookAt(target);
                }
                float scroll = Input.mouseScrollDelta.y;
                if (scroll != 0) { var offset = PlantCamera.transform.position - target; float distance = Mathf.Clamp(offset.magnitude * Mathf.Pow(.85f, scroll), .1f, 1000); PlantCamera.transform.position = target + offset.normalized * distance; }
            }
            if (!Recording && _showCloud && _scanDay == CurrentDay) _cloud?.Draw(PlantCamera);
            if (Timeline.Playing && !_busy && !Recording) { _elapsed += Time.unscaledDeltaTime; if (_elapsed >= .10f) { _elapsed = 0; Timeline.Step(); try { ShowIndex(Timeline.Index); } catch (Exception e) { Timeline.Playing = false; Fail(e); } } }
        }
        void Fail(Exception error) { Debug.LogError("[CropSim] " + error); if (_status != null) _status.text = error.Message; if (Application.isBatchMode) Application.Quit(20); }
        void OnDestroy() { _activeJob?.Dispose(); _cloud?.Dispose(); _scanner?.Dispose(); Simulation?.Dispose(); _context?.Dispose(); _core?.Dispose(); if (_mesh != null) Destroy(_mesh); }
    }

    public sealed class MetricsChart : VisualElement
    {
        public IReadOnlyList<DaySummary> Days;
        public string Metric = "height_m";
        public MetricsChart() { generateVisualContent += Draw; }
        void Draw(MeshGenerationContext context)
        {
            if (Days == null || Days.Count < 2) return;
            float w = contentRect.width, h = contentRect.height; if (w <= 0 || h <= 0) return;
            double max = Math.Max(.001, Days.Max(d => d.Get(Metric)));
            var p = context.painter2D; p.lineWidth = 2; p.strokeColor = new Color(.15f, .9f, .6f); p.BeginPath();
            for (int i = 0; i < Days.Count; i++) { var v = new Vector2(i * w / (Days.Count - 1), h - (float)(Days[i].Get(Metric) / max) * (h - 8) - 4); if (i == 0) p.MoveTo(v); else p.LineTo(v); }
            p.Stroke();
        }
    }
}
