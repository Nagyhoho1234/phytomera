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
    public sealed partial class SimulationController : MonoBehaviour
    {
        [DllImport("kernel32.dll")] static extern uint SetErrorMode(uint mode);
        public Camera PlantCamera;
        public Material PlantMaterial;
        public PanelSettings Panel;
        readonly ComparisonRun _runA = new ComparisonRun(), _runB = new ComparisonRun();
        ComparisonRun Slot(ComparisonSlot slot) => slot == ComparisonSlot.A ? _runA : _runB;
        ComparisonRun SelectedRun => Slot(SelectedSlot);
        public Timeline Timeline => SelectedRun.Timeline;
        public RunReport Report => SelectedRun.Report;
        public SimulationSession Simulation => SelectedRun.Session;
        public string OutputDirectory { get; private set; }
        public bool Comparing { get; private set; }
        public ComparisonSlot SelectedSlot { get; private set; }
        public ComparisonAlignment Alignment { get; private set; }
        public IReadOnlyList<ComparisonFrame> ComparisonFrames { get; private set; } = Array.Empty<ComparisonFrame>();
        public int ComparisonIndex { get; private set; }
        NativeCore _core;
        NativeContext _context;
        Mesh _mesh;
        MeshFilter _filter;
        MeshRenderer _renderer;
        Mesh _peerMesh;
        MeshRenderer _peerRenderer;
        MeshCopy _copyA, _copyB;
        OrganInspectorPanel _inspector;
        bool _captureView, _comparisonPlaying;
        VisualElement _root;
        ScrollView _simulationSidebar;
        VisualElement _legacyResearchRow;
        ResearchPanel _researchPanel;
        ResearchPlantView _researchPlant;
        bool _researchVisible;
        Label _status, _day;
        SliderInt _slider;
        ScenarioEditorPanel _scenarioEditor;
        ScenarioEditorPanel _editorA, _editorB;
        ComparisonPanel _comparisonPanel;
        Toggle _cloudToggle;
        MetricsChart _chart;
        Foldout _parametersPanel;
        string _language = Arg("-language", "en") == "hu" ? "hu" : "en";
        bool _busy;
        float _elapsed;
        NativeJob _activeJob;
        ComparisonSlot? _jobSlot;
        bool _cancelRequested;
        ScannerSession _scanner;
        PointCloudRenderer _cloud;
        int _scanDay = -1;
        ComparisonSlot _scanSlot;
        int _plantReturns;
        bool _showCloud;
        public bool Recording { get; set; }
        public bool IsBusy => _busy;
        DaySummary VisibleSelected => Comparing && !_captureView ? AlignedFrame?.For(SelectedSlot) : Timeline.Current;
        ComparisonFrame AlignedFrame => ComparisonIndex < ComparisonFrames.Count ? ComparisonFrames[ComparisonIndex] : null;
        public int CurrentDay => VisibleSelected?.Day ?? (Comparing && !_captureView ? -1 : 0);
        public void SetCaptureView(bool capture)
        {
            _captureView = capture;
            if (Comparing && !capture) PresentAligned();
            else if (Timeline.Current != null) PresentSelected(Timeline.Index);
            FitCamera();
            _comparisonPanel?.Refresh();
        }

        public static string Arg(string name, string fallback = null)
        {
            var args = Environment.GetCommandLineArgs();
            for (int i = 0; i + 1 < args.Length; i++) if (args[i] == name) return args[i + 1];
            return fallback;
        }
        public static bool HasArg(string name) => Environment.GetCommandLineArgs().Contains(name);
        static bool HasSimulationArguments => HasArg("-selftest") || HasArg("-runSpec") || HasArg("-bundle")
            || HasArg("-comparisonA") || HasArg("-comparisonB") || HasArg("-capture") || HasArg("-scan") || HasArg("-lesson") || HasArg("-shot") || HasArg("-shellProfile");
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
                    if (failure != null) { Fail(failure); yield break; }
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
            if (HasArg("-researchA") || HasArg("-researchB") || HasArg("-researchDay")
                || HasArg("-researchScenario") || HasArg("-researchRunDays")
                || HasArg("-researchExport") || HasArg("-quitAfterResearch"))
            {
                yield return RunResearchArguments();
                if (HasArg("-shot")) { for (int i = 0; i < 30; i++) yield return null; if (HasArg("-textDump")) { UiLocalizer.Apply(_root, _language); File.WriteAllLines(Option("-textDump", true), CollectVisibleText(_root)); } yield return CaptureShell(Option("-shot", true)); }
                if (HasArg("-quitAfterResearch"))
                {
                    Application.Quit(0);
                    yield break;
                }
            }
            else if (!Application.isEditor && !Application.isBatchMode && !HasSimulationArguments
                && File.Exists(ResearchPanel.BundledExamplePath()))
            {
                SetResearchVisible(true);
                _ = _researchPanel.LoadExampleAsync();
            }
            try
            {
                _core = NativeCore.Load(NativePaths.ResolveDll(), Application.isEditor ? NativeCore.DefaultShadowDir(NativePaths.ProjectRoot) : null);
                _context = _core.CreateContext();
                _status.text = "Ready. Choose crop, parameter set and model profile.";
            }
            catch (Exception e) { Fail(e); yield break; }
            yield return null;
            if (HasArg("-lesson"))
            {
                yield return RunLessonSelftest();
                yield return ShotIfRequested();
                if (HasArg("-selftest")) { yield return null; Application.Quit(0); }
                yield break;
            }
            if (HasArg("-comparisonA") || HasArg("-comparisonB"))
            {
                yield return RunComparisonArguments();
                yield break;
            }
            string spec = Arg("-runSpec");
            if (HasArg("-bundle")) yield return RunScenario("{}", Arg("-bundle"));
            else if (HasArg("-shellProfile") && spec == null)
            {
                // Same path as the shell's Model profile button and Run: select the profile, then run its draft.
                SelectProfile(Arg("-shellProfile"));
                if (HasArg("-shellScenario")) SelectScenario(Arg("-shellScenario"));
                var request = EditorFor(SelectedSlot).SnapshotDraft();
                yield return RunScenario(request.InputJson, requestedDay: request.RequestedDay);
            }
            else if (spec != null)
            {
                string json = File.ReadAllText(spec);
                int? day = ScenarioModel.ReadRequestedDay(Arg("-runDay"));
                if (JObject.Parse(json).ContainsKey("run_spec_version"))
                    json = ScenarioModel.Parse(json, Path.GetDirectoryName(Path.GetFullPath(spec))).PrepareRun(day).InputJson;
                yield return RunScenario(json, requestedDay: day);
            }
            else if (HasArg("-selftest") || HasArg("-capture")) yield return RunScenario(DefaultSpec(Arg("-crop", "tomato"), Arg("-variant", "B"), 42, Arg("-paramset")));
            if (HasArg("-scan") && Report != null)
            {
                int peak = Report.Days.Select((day, index) => new { day, index }).OrderByDescending(item => item.day.Get("leaf_area_m2")).First().index;
                if (int.TryParse(Arg("-scanDay"), out int selected)) peak = selected;
                ShowIndex(peak);
                yield return ScanCurrent(false);
                if (_scanDay != CurrentDay || _cloud == null || _plantReturns == 0) throw new InvalidOperationException("Scanner selftest produced no plant returns.");
                _showCloud = true; UpdateSceneLayout(); yield return null;
            }
            if (HasArg("-capture") && Report != null)
                yield return GetComponent<GrowthRecorder>().Capture(Arg("-capture"), 300, 30, result => { if (!result) Fail(new Exception("Capture failed; see log.")); });
            yield return ShotIfRequested();
            if (HasArg("-selftest"))
            {
                if (Report == null || Report.Days.Count < 2) { Fail(new Exception("Selftest did not create a complete daily run.")); yield break; }
                Export();
                string lifecycle = SelectedRun.Final?["lifecycle"]?.ToString(Formatting.None) ?? "{}";
                File.WriteAllText(Path.Combine(OutputDirectory, "player_selftest.json"), new JObject { ["ok"] = true, ["days"] = Report.Days.Count, ["last_day"] = Report.Days.Last().Day, ["crop"] = Report.Crop, ["hash"] = Report.Days.Last().StateHash, ["lifecycle"] = JObject.Parse(lifecycle), ["adapter"] = SystemInfo.graphicsDeviceName }.ToString());
                yield return null; Application.Quit(0);
            }
        }

        static string Option(string name, bool required = false)
        {
            if (!HasArg(name) && !required) return null;
            string value = Arg(name);
            if (string.IsNullOrWhiteSpace(value) || value.StartsWith("-", StringComparison.Ordinal))
                throw new FormatException("Supply a value for " + name + ".");
            return value;
        }

        IEnumerator RunResearchArguments()
        {
            string scenario = Option("-researchScenario");
            string runDays = Option("-researchRunDays", required: scenario != null);
            if (scenario != null && HasArg("-researchA"))
                throw new ArgumentException("Choose one Research Run A source: -researchScenario or -researchA.");
            if (runDays != null && scenario == null)
                throw new ArgumentException("-researchRunDays requires -researchScenario.");
            string pathA = Option("-researchA", required: scenario == null);
            string pathB = Option("-researchB");
            string day = Option("-researchDay");
            SetResearchVisible(true);
            var importedA = scenario == null ? _researchPanel.ImportAsync(0, pathA)
                : _researchPanel.ExecuteScenarioAsync(scenario, runDays);
            while (!importedA.IsCompleted) yield return null;
            if (!importedA.GetAwaiter().GetResult()) throw new InvalidDataException(_researchPanel.Status);
            var exports = new JArray();
            if (pathB != null)
            {
                var importedB = _researchPanel.ImportAsync(1, pathB);
                while (!importedB.IsCompleted) yield return null;
                if (!importedB.GetAwaiter().GetResult()) throw new InvalidDataException(_researchPanel.Status);
                if (!_researchPanel.SelectComparison())
                    throw new InvalidDataException("This pair cannot be compared in Research.");
            }
            if (day != null)
            {
                if (!int.TryParse(day, NumberStyles.None, CultureInfo.InvariantCulture, out int dat))
                    throw new FormatException("Research DAT must be a nonnegative integer.");
                _researchPanel.SelectDay(dat);
            }
            void Save(bool organRecords)
            {
                string path = _researchPanel.Export(organRecords);
                if (path == null) throw new IOException(_researchPanel.Status);
                exports.Add(path);
            }
            if (HasArg("-researchExport"))
            {
                Save(organRecords: false);
                Save(organRecords: true);
                if (pathB != null)
                {
                    _researchPanel.SelectRecordSlot(1);
                    Save(organRecords: true);
                    _researchPanel.SelectRecordSlot(0);
                }
            }
            yield return null;
            var runs = new JObject();
            for (int slot = 0; slot < (pathB == null ? 1 : 2); slot++)
            {
                var run = _researchPanel.RunFor(slot);
                runs[slot == 0 ? "A" : "B"] = new JObject
                {
                    ["format"] = run.Metadata.Format,
                    ["file_sha256"] = run.Metadata.FileSha256,
                    ["payload_sha256"] = run.Metadata.PayloadSha256,
                    ["committed_dat"] = run.Metadata.CommittedDay,
                    ["state_hash"] = run.Days[_researchPanel.Day].StateHash
                };
            }
            var result = new JObject
            {
                ["ok"] = true,
                ["displayed_dat"] = _researchPanel.Day,
                ["last_visible_dat"] = _researchPanel.LastVisibleDay,
                ["adapter"] = SystemInfo.graphicsDeviceName,
                ["runs"] = runs,
                ["exports"] = exports
            };
            if (scenario != null)
            {
                result["executed_scenario_sha256"] = _researchPanel.ExecutedScenarioHashFor(0);
                result["committed_bundle"] = _researchPanel.PathFor(0);
            }
            File.WriteAllText(Path.Combine(OutputDirectory, "research_selftest.json"), result.ToString());
        }

        IEnumerator RunComparisonArguments()
        {
            string completion = Path.Combine(OutputDirectory, "comparison_selftest.json");
            File.WriteAllText(completion, new JObject { ["ok"] = false }.ToString());
            var inputA = ScenarioModel.LoadFile(Option("-comparisonA", required: true)).PrepareRun(ScenarioModel.ReadRequestedDay(Option("-comparisonDayA")));
            var inputB = ScenarioModel.LoadFile(Option("-comparisonB", required: true)).PrepareRun(ScenarioModel.ReadRequestedDay(Option("-comparisonDayB")));
            string alignment = Option("-comparisonAlignment") ?? "chronological";
            if (alignment != "chronological" && alignment != "emergence") throw new FormatException("Comparison alignment must be chronological or emergence.");
            SetObservationSeed(ComparisonSlot.A, Option("-observationSeedA") ?? "");
            SetObservationSeed(ComparisonSlot.B, Option("-observationSeedB") ?? "");
            SetComparisonMode(true);
            yield return RunInSlot(ComparisonSlot.A, inputA.InputJson, requestedDay: inputA.RequestedDay);
            SelectRun(ComparisonSlot.B);
            yield return RunInSlot(ComparisonSlot.B, inputB.InputJson, requestedDay: inputB.RequestedDay);
            SetAlignment(alignment == "emergence" ? ComparisonAlignment.Emergence : ComparisonAlignment.Chronological);

            var runs = new JObject();
            foreach (var slot in new[] { ComparisonSlot.A, ComparisonSlot.B })
            {
                SelectRun(slot);
                WriteSelectedReport();
                var report = Report;
                var last = report.Days.Last();
                var entry = new JObject { ["last_day"] = last.Day, ["last_state_hash"] = last.StateHash,
                    ["terminal"] = report.Terminal, ["stop_reason"] = report.StopReason, ["requested_day"] = report.RequestedDay,
                    ["biological_seed"] = report.Seed, ["report"] = slot + "/report_" + _language + ".docx", ["metrics"] = slot + "/metrics.tsv" };
                if (HasArg("-comparisonScans"))
                {
                    int day = report.Days.OrderByDescending(row => row.Measurement("leaf_area_m2") ?? double.NegativeInfinity).First().Day;
                    int index = ComparisonFrames.Select((frame, i) => (frame, i)).First(item => item.frame.For(slot)?.Day == day).i;
                    ShowAlignedIndex(index);
                    yield return ScanCurrent(false);
                    if (_scanSlot != slot || _scanDay != day || _plantReturns <= 0)
                        throw new InvalidOperationException("Comparison scan for run " + slot + " produced no plant returns.");
                    string relative = slot + "/scan_day_" + day + ".json";
                    var statistics = JObject.Parse(File.ReadAllText(Path.Combine(OutputDirectory, relative)));
                    entry["scan"] = relative;
                    entry["effective_observation_seed"] = statistics["observation_seed"];
                }
                runs[slot.ToString()] = entry;
            }
            string directory = Path.Combine(OutputDirectory, "comparison");
            SaveComparison(Path.Combine(directory, "comparison.json"));
            ExportComparison(directory);
            var completed = new JObject { ["ok"] = true, ["alignment"] = alignment,
                ["manifest"] = "comparison/comparison.json", ["aligned_metrics"] = "comparison/comparison.tsv", ["report"] = "comparison/comparison.docx", ["runs"] = runs };
            File.WriteAllText(completion, completed.ToString());
            if (HasArg("-selftest")) { yield return null; Application.Quit(0); }
        }

        string DefaultSpec(string crop, string variant, ulong seed, string paramset)
        {
            var spec = new JObject { ["template"] = Path.Combine(DataDirectory, "crops", crop, crop + ".yaml"), ["seed"] = seed, ["variant"] = variant };
            if (!string.IsNullOrEmpty(paramset) && paramset != "default") spec["paramset"] = paramset;
            return spec.ToString(Formatting.None);
        }
        void SetupUi()
        {
            var document = GetComponent<UIDocument>() ?? gameObject.AddComponent<UIDocument>();
            document.panelSettings = Panel;
            _root = document.rootVisualElement;
            _root.Clear();
            // Research overlays the sidebar, so the document needs bounds even when its in-flow content is hidden.
            _root.StretchToParentSize();
            _root.style.unityFont = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            _root.style.color = new Color(.88f, .94f, 1); _root.style.fontSize = 14;
            var side = new ScrollView(); side.style.width = 360; side.style.maxHeight = Length.Percent(95); side.style.backgroundColor = new Color(.035f, .055f, .09f, .95f); side.style.paddingLeft = 14; side.style.paddingRight = 14; side.style.paddingTop = 12; side.style.paddingBottom = 12; side.style.marginLeft = 12; side.style.marginTop = 12;
            _simulationSidebar = side;
            _root.Add(side);
            var heading = new Label(Labels.Get("title", _language)); heading.style.fontSize = 20; heading.style.unityFontStyleAndWeight = FontStyle.Bold; side.Add(heading);
            side.Add(new Label(Labels.Get("evidence", _language)) { style = { whiteSpace = WhiteSpace.Normal, fontSize = 11 } });
            _status = new Label { text = _busy ? "Running…" : "Ready.", style = { whiteSpace = WhiteSpace.Normal, marginTop = 6, marginBottom = 6 } }; side.Add(_status);
            var language = new Picker("Language / Nyelv", new List<string> { "en", "hu" }, 150, inline: true) { name = "language" }; language.SetValueWithoutNotify(_language); language.Changed += value => { _language = value; SetupUi(); }; side.Add(language);
            _comparisonPanel ??= new ComparisonPanel(this);
            side.Add(_comparisonPanel);
            side.Add(new Button(() => CancelRun(SelectedSlot)) { text = Comparing ? "Cancel run " + SelectedSlot + " job" : "Cancel active job" });

            // Day slider and play controls live in the shared shell playback bar; the originals stay in the tree, hidden.
            var play = new Button(() => Timeline.Playing = !Timeline.Playing) { text = Labels.Get("play", _language) };
            var step = new Button(() => { Timeline.Step(); ShowIndex(Timeline.Index); }) { text = Labels.Get("step", _language) };
            _slider = new SliderInt(0, Math.Max(0, Timeline.Days.Count - 1)); _slider.RegisterValueChangedCallback(e => { if (!_busy && Timeline.Days.Count != 0) ShowIndex(e.newValue); });
            foreach (var shared in new VisualElement[] { play, step, _slider }) { shared.style.display = DisplayStyle.None; side.Add(shared); }
            _day = new Label { style = { whiteSpace = WhiteSpace.Normal } }; side.Add(_day);
            _chart = new MetricsChart { Days = Timeline.Days }; _chart.style.height = 140; side.Add(_chart);
            var metricKeys = new List<string> { "height_m", "leaf_area_m2", "leaf_count", "biomass_g", "harvest_g" };
            var metric = new Picker("Chart metric", metricKeys, 150, inline: true) { name = "chart-metric" };
            metric.Display = key => ShellText.Metric(key, _language); metric.SetChoices(metricKeys);
            metric.Changed += value => { _chart.Metric = value; _chart.MarkDirtyRepaint(); }; side.Add(metric);
            if (Comparing) foreach (var single in new VisualElement[] { _chart, metric }) single.style.display = DisplayStyle.None;
            side.Add(new Button(FitCamera) { text = "Fit plant in view" });
            side.Add(new Label("Right-drag to orbit; mouse wheel to zoom.") { style = { fontSize = 11 } });
            _inspector ??= new OrganInspectorPanel(_ => UpdateHighlight());
            side.Add(_inspector);
            side.Add(new Button(() => { if (!_busy && Simulation != null) StartCoroutine(Guarded(GetComponent<GrowthRecorder>().Capture(Path.Combine(ExportDirectory(), "growth.mp4"), 300, 30, ok => _status.text = ok ? "Video saved." : "Capture failed; see log."))); }) { text = Labels.Get("record", _language) });

            // Expert: everything that is not needed for the Crop, Model profile, Scenario workflow.
            var expert = new Foldout { text = "Expert", name = "expert-section", value = false };
            expert.style.marginTop = 8;
            _legacyResearchRow = new VisualElement { name = "legacy-research-row" };
            var openResearch = new Button(() => SelectProfile(ShellModel.W4)) { text = "Open Research runs", name = "open-research" };
            _legacyResearchRow.Add(openResearch);
            _legacyResearchRow.Add(new Label("Same as the W4 research (Twiggy Red) model profile in the top bar.") { style = { fontSize = 11, whiteSpace = WhiteSpace.Normal } });
            expert.Add(_legacyResearchRow);
            _scenarioEditor = EditorFor(SelectedSlot);
            _scenarioEditor.SetLanguage(_language);
            _scenarioEditor.SetCanRun(!_busy);
            expert.Add(_scenarioEditor);
            _parametersPanel = new Foldout { text = "Parameters and evidence", value = false }; expert.Add(_parametersPanel); RefreshEvidence();
            expert.Add(new Button(() => GUIUtility.systemCopyBuffer = TableExport.Tsv(Timeline.Days)) { text = Labels.Get("copy", _language) });
            expert.Add(new Button(Export) { text = Labels.Get("export", _language) });
            expert.Add(new Button(() => TryUi(() => { if (!_busy && !Recording && Simulation != null) { Simulation.SaveBundle(Path.Combine(ExportDirectory(), "run.csim.json")); _status.text = "Standalone run bundle saved."; } })) { text = "Save standalone run bundle" });
            var loadPath = new TextField("Bundle path") { value = Path.Combine(ExportDirectory(), "run.csim.json") }; expert.Add(loadPath);
            var resumeBundle = new Toggle("Continue bundle to endpoint"); expert.Add(resumeBundle);
            expert.Add(new Button(() => StartCoroutine(Guarded(RunScenario("{}", loadPath.value, resumeBundle: resumeBundle.value)))) { text = "Load run bundle" });
            expert.Add(new Button(() => TryUi(() => { if (!_busy && !Recording && VisibleSelected != null) { Simulation.ExportMesh(Path.Combine(ExportDirectory(), "plant_day_" + CurrentDay + ".obj"), CurrentDay); Simulation.ExportOrgans(Path.Combine(ExportDirectory(), "organs_day_" + CurrentDay + ".json"), CurrentDay); _status.text = "Geometry and organ records saved."; } })) { text = "Export current geometry and organs" });
            expert.Add(new Button(() => StartCoroutine(Guarded(ScanCurrent(false)))) { text = "Scan current day (soil occludes)" });
            expert.Add(new Button(() => StartCoroutine(Guarded(ScanCurrent(true)))) { text = "Scan see-through soil (FICTION)" });
            _cloudToggle = new Toggle("Point cloud view") { value = _showCloud }; _cloudToggle.RegisterValueChangedCallback(e => { _showCloud = e.newValue; UpdateSceneLayout(); FitCamera(); }); expert.Add(_cloudToggle);
            var colour = new DropdownField("Cloud colour", new List<string> { "Intensity", "Height", "ReturnNumber", "Label", "Day" }, 1);
            colour.RegisterValueChangedCallback(e => { if (_cloud != null) _cloud.Mode = (ColorMode)Enum.Parse(typeof(ColorMode), e.newValue); }); expert.Add(colour);
            side.Add(expert);
            _comparisonPanel.Refresh();
            BuildShell();
            if (Comparing) PresentAligned();
            else if (Timeline.Days.Count != 0) PresentSelected(Timeline.Index);
            if (_researchVisible) SetResearchVisible(true);
        }

        void SetResearchVisible(bool visible)
        {
            _researchVisible = visible;
            _simulationSidebar.style.display = visible ? DisplayStyle.None : DisplayStyle.Flex;
            if (visible)
            {
                if (_researchPanel == null)
                {
                    _researchPanel = new ResearchPanel(() => SetResearchVisible(false), OutputDirectory);
                    _researchPlant = new ResearchPlantView(_researchPanel.Viewport);
                    _researchPanel.DisplayedDayChanged += _researchPlant.SetDay;
                    _researchPanel.UseSharedPlayback(true);
                }
                if (_researchPanel.parent != _root) _root.Add(_researchPanel);
                // Sit between the shell's top bar and its shared playback bar.
                _researchPanel.style.top = AppShell.TopHeight;
                _researchPanel.style.bottom = AppShell.BottomHeight;
            }
            if (_legacyResearchRow != null) _legacyResearchRow.style.display = visible ? DisplayStyle.None : DisplayStyle.Flex;
            if (_researchPanel != null)
                _researchPanel.style.display = visible ? DisplayStyle.Flex : DisplayStyle.None;
            if (!visible)
            {
                _researchPanel?.PausePlayback();
                _researchPanel?.CancelExecution();
            }
            UpdateSceneLayout();
        }
        ScenarioEditorPanel EditorFor(ComparisonSlot slot)
        {
            ScenarioEditorPanel NewEditor()
            {
                string directory = slot == ComparisonSlot.A ? OutputDirectory : Path.Combine(OutputDirectory, "B");
                Directory.CreateDirectory(directory);
                return new ScenarioEditorPanel(DataDirectory, directory, request =>
                    StartCoroutine(Guarded(RunInSlot(slot, request.InputJson, requestedDay: request.RequestedDay))), () => ReadManagementPreview(slot));
            }
            return slot == ComparisonSlot.A ? _editorA ??= NewEditor() : _editorB ??= NewEditor();
        }

        public RunReport ReportFor(ComparisonSlot slot) => Slot(slot).Report;
        public ulong? ObservationSeedFor(ComparisonSlot slot) => Slot(slot).ObservationSeed;
        public void SetObservationSeed(ComparisonSlot slot, string text)
        {
            if (_busy || Recording) return;
            text = text.Trim();
            if (text.Length == 0) { Slot(slot).ObservationSeed = null; return; }
            if (!ulong.TryParse(text, NumberStyles.None, CultureInfo.InvariantCulture, out ulong seed))
            {
                _comparisonPanel?.Refresh();
                throw new FormatException("Observation seed must be a decimal uint64.");
            }
            Slot(slot).ObservationSeed = seed;
        }

        public void SetComparisonMode(bool enabled)
        {
            if (_busy || Recording || Comparing == enabled) return;
            Comparing = enabled;
            _comparisonPlaying = false;
            Timeline.Playing = false;
            if (!enabled) SelectedSlot = ComparisonSlot.A;
            ResetScan();
            if (enabled) RebuildAlignment();
            SetupUi();
            FitCamera();
        }

        public void SelectRun(ComparisonSlot slot)
        {
            if (_busy || Recording || !Comparing || SelectedSlot == slot) return;
            SelectedSlot = slot;
            ResetScan();
            SetupUi();
        }

        public void SetAlignment(ComparisonAlignment alignment)
        {
            if (!Comparing || _busy || Recording || alignment == Alignment) return;
            if (alignment == ComparisonAlignment.Emergence && !ComparisonModel.CanAlignEmergence(_runA.Report, _runB.Report))
                throw new InvalidOperationException("Both runs need a committed emergence day.");
            Alignment = alignment;
            RebuildAlignment();
            PresentAligned();
            _comparisonPanel?.Refresh();
        }

        void RebuildAlignment()
        {
            if (!ComparisonModel.CanAlignEmergence(_runA.Report, _runB.Report)) Alignment = ComparisonAlignment.Chronological;
            ComparisonFrames = ComparisonModel.Align(_runA.Report, _runB.Report, Alignment);
            ComparisonIndex = Math.Max(0, ComparisonFrames.Count - 1);
            for (int i = ComparisonFrames.Count - 1; i >= 0; i--)
                if (ComparisonFrames[i].A != null && ComparisonFrames[i].B != null) { ComparisonIndex = i; break; }
        }

        public void ShowAlignedIndex(int index)
        {
            if (!Comparing || _busy || Recording || ComparisonFrames.Count == 0) return;
            ComparisonIndex = Math.Max(0, Math.Min(index, ComparisonFrames.Count - 1));
            if (ComparisonIndex == ComparisonFrames.Count - 1) _comparisonPlaying = false;
            PresentAligned();
        }
        public void ToggleComparisonPlayback()
        {
            if (Comparing && !_busy && !Recording && ComparisonFrames.Count != 0) _comparisonPlaying = !_comparisonPlaying;
        }

        public void ApplyContrast(string label)
        {
            if (_busy || Recording) return;
            var source = EditorFor(ComparisonSlot.A).SnapshotDraft();
            var left = ScenarioModel.Parse(source.InputJson);
            var right = ScenarioModel.Parse(source.InputJson);
            if (label == "Ripe-fruit management")
            {
                left.SetCropOption("harvest", "remove_ripe");
                right.SetCropOption("harvest", "keep_ripe");
            }
            else
            {
                ScenarioPreset.Choices[0].Apply(left);
                ScenarioPreset.Choices.Single(preset => preset.Label == label).Apply(right);
            }
            left.SetIdentity("comparison-a", "Baseline [D]");
            right.SetIdentity("comparison-b", label + " [D]");
            EditorFor(ComparisonSlot.A).ReplaceDraft(left.PrepareRun(source.RequestedDay));
            EditorFor(ComparisonSlot.B).ReplaceDraft(right.PrepareRun(source.RequestedDay));
        }

        public void PairBiologicalSeeds()
        {
            if (_busy || Recording) return;
            var source = ScenarioModel.Parse(EditorFor(ComparisonSlot.A).SnapshotDraft().InputJson);
            var target = EditorFor(ComparisonSlot.B).SnapshotDraft();
            var draft = ScenarioModel.Parse(target.InputJson);
            draft.SetSeed(source.Seed.ToString(CultureInfo.InvariantCulture));
            EditorFor(ComparisonSlot.B).ReplaceDraft(draft.PrepareRun(target.RequestedDay));
        }

        public (IReadOnlyList<InputDifference> Differences, bool RadiationA, bool RadiationB) CompareDrafts()
        {
            if (_busy || Recording) throw new InvalidOperationException("Wait for the active job before resolving drafts.");
            var requestA = EditorFor(ComparisonSlot.A).SnapshotDraft();
            var requestB = EditorFor(ComparisonSlot.B).SnapshotDraft();
            JObject ResolveDraft(ScenarioRunRequest request)
            {
                using (var probe = new SimulationSession(_core, _context, request.InputJson))
                {
                    var source = JObject.Parse(probe.Diagnostics());
                    return new JObject { ["request_day"] = request.RequestedDay, ["scenario"] = JObject.Parse(request.InputJson),
                        ["resolved"] = source["resolved_inputs"], ["parameters"] = source["template"] };
                }
            }
            return (ComparisonModel.Differences(ResolveDraft(requestA), ResolveDraft(requestB)),
                ScenarioModel.Parse(requestA.InputJson).UsesRadiation, ScenarioModel.Parse(requestB.InputJson).UsesRadiation);
        }

        public IEnumerator RunScenario(string json, string bundlePath = null, int? requestedDay = null, bool resumeBundle = true)
            => RunInSlot(SelectedSlot, json, bundlePath, requestedDay, resumeBundle);

        public IEnumerator RunInSlot(ComparisonSlot slot, string json, string bundlePath = null, int? requestedDay = null, bool resumeBundle = true)
        {
            if (_busy || Recording) yield break;
            var target = Slot(slot);
            bool wasPlaying = target.Timeline.Playing, pairWasPlaying = _comparisonPlaying;
            target.Timeline.Playing = false;
            _comparisonPlaying = false;
            SetBusy(true, slot);
            SimulationSession candidate = null;
            bool published = false;
            try
            {
                candidate = bundlePath == null ? new SimulationSession(_core, _context, json) : SimulationSession.LoadBundle(_core, _context, bundlePath);
                if (bundlePath == null || resumeBundle)
                {
                    _activeJob = candidate.RunToAsync(requestedDay ?? -1);
                    try
                    {
                        while (!_activeJob.IsComplete)
                        {
                            _status.text = "Simulating " + slot + " · " + Math.Round(100 * _activeJob.Progress) + "%";
                            yield return null;
                        }
                        _activeJob.Complete();
                    }
                    finally { _activeJob.Dispose(); _activeJob = null; }
                }

                var result = new RunReadback();
                CheckCancellation(slot);
                string committed = bundlePath != null ? ComparisonManifest.ReadBundleInput(bundlePath).ToString(Formatting.None)
                    : Comparing || slot == ComparisonSlot.B ? CaptureNativeInput(candidate) : null;
                using (var reader = ReadRun(candidate, slot, bundlePath == null ? json : null, committed, requestedDay, result))
                    while (reader.MoveNext()) { yield return reader.Current; CheckCancellation(slot); }
                CheckCancellation(slot);
                var mesh = candidate.GetMesh(candidate.CurrentDay);
                target.Publish(candidate, result.Report, result.Final);
                candidate = null;
                published = true;
                ResetScan();
                RefreshPublished(Comparing || slot != SelectedSlot ? null : mesh);
                var report = result.Report;
                _status.text = "Completed " + slot + " · " + report.Crop + " · " + report.Lifecycle;
                string directory = ExportDirectory(slot);
                if (bundlePath == null) File.WriteAllText(Path.Combine(directory, "run_spec.json"), json);
                File.WriteAllText(Path.Combine(directory, "provenance.json"), report.Provenance);
                Debug.Log("[CropSim] crop=" + report.Crop + " final_day=" + report.Days.Last().Day + " hash=" + report.Days.Last().StateHash + " " + report.Lifecycle);
            }
            finally
            {
                candidate?.Dispose();
                if (!published) { target.Timeline.Playing = wasPlaying; _comparisonPlaying = pairWasPlaying; }
                SetBusy(false);
            }
        }

        sealed class RunReadback { public RunReport Report; public JObject Final; }

        IEnumerator<object> ReadRun(SimulationSession session, ComparisonSlot slot, string submitted, string committed, int? requestedDay, RunReadback result)
        {
            var initial = JObject.Parse(session.Snapshot(0));
            string diagnostics = session.Diagnostics();
            var provenance = JObject.Parse(diagnostics);
            var report = new RunReport { Crop = initial.Value<string>("crop") ?? "", Variant = initial.Value<string>("variant") ?? "B",
                Seed = ulong.Parse(provenance["seed"]?.ToString(Formatting.None) ?? "42", CultureInfo.InvariantCulture), Provenance = diagnostics,
                SubmittedInput = submitted, CommittedInput = committed, RequestedDay = requestedDay, Language = _language };
            report.ProvenanceSummary = "Template hash " + provenance["template_hash"]?.ToString(Formatting.None) + ". " + provenance["limits"]?.ToString() + " Full source records are in provenance.json.";
            int finalDay = session.CurrentDay;
            JObject final = initial;
            for (int day = 0; day <= finalDay; day++)
            {
                final = day == 0 ? initial : JObject.Parse(session.Snapshot(day));
                var summary = new DaySummary { Day = day, Stage = final.Value<string>("stage") ?? "", StateHash = session.StateHash(day),
                    AppliedManagementEvents = ScenarioManagementPreview.AppliedEvents(final["events"]) };
                if (final["metrics"] is JObject metrics)
                    foreach (var property in metrics.Properties())
                        if (property.Value.Type == JTokenType.Float || property.Value.Type == JTokenType.Integer) summary.Metrics[property.Name] = property.Value.Value<double>();
                YieldView.AddFrameMetrics(summary.Metrics, final["yield"] as JObject);
                report.Days.Add(summary);
                if (day % 30 == 0) { _status.text = "Reading " + slot + " · day " + day + " / " + finalDay; yield return null; }
            }
            var lifecycle = final["lifecycle"] as JObject;
            report.Terminal = lifecycle?.Value<bool>("terminal") ?? false;
            report.StopReason = lifecycle?.Value<string>("stop_reason") ?? "";
            report.EmergenceDay = lifecycle?.Value<int?>("actual_emergence_day");
            var firstHarvest = report.Days.FirstOrDefault(day => day.Get("harvest_g") > 0);
            report.Lifecycle = ComparisonModel.EndLabel(report) + ". Configured earliest harvest " + (lifecycle?["first_harvest_day"]?.ToString() ?? "unspecified")
                + ". Actual first harvest " + (firstHarvest == null ? "unreached" : firstHarvest.Day.ToString(CultureInfo.InvariantCulture)) + ".";
            result.Report = report;
            result.Final = final;
        }

        void SetBusy(bool busy, ComparisonSlot? slot = null)
        {
            _busy = busy;
            _jobSlot = slot;
            _cancelRequested = false;
            _scenarioEditor?.SetCanRun(!busy);
            _comparisonPanel?.Refresh();
        }

        public void CancelRun(ComparisonSlot slot)
        {
            if (slot != _jobSlot) return;
            _cancelRequested = true;
            _activeJob?.Cancel();
        }

        void CheckCancellation(ComparisonSlot slot)
        {
            if (_cancelRequested) throw new OperationCanceledException("Run " + slot + " cancelled before publication.");
        }

        public void SaveComparison(string path)
        {
            if (_busy || Recording) throw new InvalidOperationException("Wait for the active job before saving.");
            if (_runA.Session == null || _runB.Session == null) throw new InvalidOperationException("Complete both runs before saving a paired comparison.");
            string directory = Path.GetDirectoryName(Path.GetFullPath(path));
            string generation = Path.Combine(directory, "runs-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(generation);
            string pathA = Path.Combine(generation, "A.csim.json"), pathB = Path.Combine(generation, "B.csim.json");
            try
            {
                _runA.Session.SaveBundle(pathA);
                _runB.Session.SaveBundle(pathB);
                ComparisonManifest.Save(path, Alignment, pathA, _runA.Report, _runA.ObservationSeed, pathB, _runB.Report, _runB.ObservationSeed);
            }
            catch
            {
                File.Delete(pathA); File.Delete(pathB); Directory.Delete(generation);
                throw;
            }
            _status.text = "Paired manifest and two native bundles saved.";
        }

        public void ExportComparison(string directory)
        {
            if (_busy || Recording) throw new InvalidOperationException("Wait for the active job before exporting.");
            EnsureCommittedInputs();
            ComparisonReportWriter.Write(directory, _runA.Report, _runB.Report, Alignment, _language);
            _status.text = "Paired report, daily table and native provenance saved.";
        }

        public IReadOnlyList<InputDifference> CompareCommittedInputs()
        {
            if (_busy || Recording) throw new InvalidOperationException("Wait for the active job before reading committed inputs.");
            EnsureCommittedInputs();
            return ComparisonModel.ExecutedDifferences(_runA.Report, _runB.Report);
        }

        void EnsureCommittedInputs()
        {
            if (_runA.Session == null || _runB.Session == null) throw new InvalidOperationException("Both runs need committed native inputs.");
            if (_runA.Report.CommittedInput == null) _runA.Report.CommittedInput = CaptureNativeInput(_runA.Session);
            if (_runB.Report.CommittedInput == null) _runB.Report.CommittedInput = CaptureNativeInput(_runB.Session);
        }

        string CaptureNativeInput(SimulationSession session)
        {
            string path = Path.Combine(OutputDirectory, ".comparison-input-" + Guid.NewGuid().ToString("N") + ".csim.json");
            try
            {
                session.SaveBundle(path);
                return ComparisonManifest.ReadBundleInput(path).ToString(Formatting.None);
            }
            finally { File.Delete(path); }
        }

        internal void BeginLoadComparison(string path) => StartCoroutine(Guarded(LoadComparison(path)));

        public IEnumerator LoadComparison(string path)
        {
            if (_busy || Recording) yield break;
            bool wasPlaying = _comparisonPlaying, published = false;
            var initiatingSlot = SelectedSlot;
            _comparisonPlaying = false;
            SetBusy(true, initiatingSlot);
            SimulationSession candidateA = null, candidateB = null;
            try
            {
                var manifest = ComparisonManifest.Load(path);
                var a = new RunReadback();
                var b = new RunReadback();
                candidateA = SimulationSession.LoadBundle(_core, _context, manifest.VerifyBundle(ComparisonSlot.A));
                candidateB = SimulationSession.LoadBundle(_core, _context, manifest.VerifyBundle(ComparisonSlot.B));
                using (var reader = ReadRun(candidateA, ComparisonSlot.A, manifest.SubmittedInput(ComparisonSlot.A), manifest.NativeInput(ComparisonSlot.A), manifest.RequestedDay(ComparisonSlot.A), a))
                    while (reader.MoveNext()) { yield return reader.Current; CheckCancellation(initiatingSlot); }
                using (var reader = ReadRun(candidateB, ComparisonSlot.B, manifest.SubmittedInput(ComparisonSlot.B), manifest.NativeInput(ComparisonSlot.B), manifest.RequestedDay(ComparisonSlot.B), b))
                    while (reader.MoveNext()) { yield return reader.Current; CheckCancellation(initiatingSlot); }
                CheckCancellation(initiatingSlot);
                manifest.VerifyReport(ComparisonSlot.A, a.Report);
                manifest.VerifyReport(ComparisonSlot.B, b.Report);
                ulong? seedA = manifest.ObservationSeed(ComparisonSlot.A), seedB = manifest.ObservationSeed(ComparisonSlot.B);
                if (manifest.Alignment == ComparisonAlignment.Emergence && !ComparisonModel.CanAlignEmergence(a.Report, b.Report))
                    throw new FormatException("The paired manifest requests emergence alignment without both emergence days.");
                candidateA.GetMesh(candidateA.CurrentDay);
                candidateB.GetMesh(candidateB.CurrentDay);
                _runA.Publish(candidateA, a.Report, a.Final); candidateA = null;
                _runB.Publish(candidateB, b.Report, b.Final); candidateB = null;
                _runA.ObservationSeed = seedA;
                _runB.ObservationSeed = seedB;
                published = true;
                Comparing = true;
                Alignment = manifest.Alignment;
                ResetScan();
                RebuildAlignment();
                SetupUi();
                FitCamera();
                _status.text = "Loaded both committed runs.";
            }
            finally
            {
                candidateB?.Dispose(); candidateA?.Dispose();
                if (!published) _comparisonPlaying = wasPlaying;
                SetBusy(false);
            }
        }

        ScenarioManagementPreview ReadManagementPreview(ComparisonSlot slot)
        {
            var run = Slot(slot);
            var day = Comparing ? AlignedFrame?.For(slot) : run.Timeline.Current;
            if (_busy || Recording || run.Session == null || day == null || run.Report.SubmittedInput == null) return null;
            var storedInputs = JObject.Parse(run.Report.Provenance)["resolved_inputs"];
            if (storedInputs == null) return null;
            using (var probe = new SimulationSession(_core, _context, run.Report.SubmittedInput))
            {
                var currentInputs = JObject.Parse(probe.Diagnostics())["resolved_inputs"];
                if (!JToken.DeepEquals(storedInputs, currentInputs))
                    throw new FormatException("Native inputs changed since playback was recorded. Run the draft again before selecting targets.");
            }
            return new ScenarioManagementPreview(run.Report.SubmittedInput, run.Session.Snapshot(day.Day), run.Timeline.Days.Last().Day);
        }

        public void ShowIndex(int index)
        {
            if (Comparing && !_captureView) ShowAlignedIndex(index);
            else PresentSelected(index);
        }

        void RefreshPublished(MeshCopy ready)
        {
            _slider.highValue = Math.Max(0, Timeline.Days.Count - 1);
            _chart.Days = Timeline.Days;
            if (Comparing) { RebuildAlignment(); PresentAligned(); }
            else if (Timeline.Current != null) PresentSelected(Timeline.Index, ready);
            RefreshEvidence();
            _comparisonPanel?.Refresh();
            FitCamera();
        }

        void PresentSelected(int index, MeshCopy ready = null)
        {
            if (Simulation == null || Timeline.Days.Count == 0) return;
            var day = Timeline.SeekIndex(index);
            _slider.SetValueWithoutNotify(Timeline.Index);
            DrawRun(SelectedSlot, day, ready);
            if (!_captureView) PresentSelectedSummary(day);
            UpdateSceneLayout();
            _chart?.MarkDirtyRepaint();
        }

        void PresentAligned()
        {
            var frame = AlignedFrame;
            DrawRun(ComparisonSlot.A, frame?.A);
            DrawRun(ComparisonSlot.B, frame?.B);
            PresentSelectedSummary(frame?.For(SelectedSlot));
            UpdateSceneLayout();
            ApplyLessonCamera();
            _comparisonPanel?.ShowFrame();
        }

        void PresentSelectedSummary(DaySummary summary)
        {
            _inspector.style.display = summary == null ? DisplayStyle.None : DisplayStyle.Flex;
            if (summary == null)
            {
                _day.text = Comparing ? "Run " + SelectedSlot + " · day unavailable" : "";
                if (SelectedRun.Session == null) _inspector.ClearRun();
                return;
            }
            string Measure(string key) => summary.Measurement(key)?.ToString("F3", CultureInfo.InvariantCulture) ?? "unavailable";
            _day.text = (Comparing ? SelectedSlot + " · " : "") + Labels.Get("day", _language) + " " + summary.Day + " · " + summary.Stage
                + "\nheight " + Measure("height_m") + " m · leaf area " + Measure("leaf_area_m2") + " m²";
            if (summary.AppliedManagementEvents.Count != 0) _day.text += "\nScheduled management applied\n" + string.Join("\n", summary.AppliedManagementEvents);
            _inspector.Load(SelectedRun.Key, JObject.Parse(Simulation.Snapshot(summary.Day)), SelectedRun.Provenance,
                (Comparing ? SelectedSlot + " · " : "") + Report.Crop);
            UpdateHighlight();
        }

        Mesh MeshFor(ComparisonSlot slot) => slot == ComparisonSlot.A ? _mesh : _peerMesh;
        MeshRenderer RendererFor(ComparisonSlot slot) => slot == ComparisonSlot.A ? _renderer : _peerRenderer;
        void EnsurePeerView()
        {
            if (_peerMesh != null) return;
            var plant = new GameObject("Comparison plant B");
            _peerMesh = new Mesh { name = "Daily native plant B", indexFormat = IndexFormat.UInt32 };
            plant.AddComponent<MeshFilter>().sharedMesh = _peerMesh;
            _peerRenderer = plant.AddComponent<MeshRenderer>();
            _peerRenderer.sharedMaterial = PlantMaterial;
        }

        void DrawRun(ComparisonSlot slot, DaySummary summary, MeshCopy ready = null)
        {
            if (summary != null && slot == ComparisonSlot.B) EnsurePeerView();
            var mesh = MeshFor(slot);
            if (mesh == null) return;
            mesh.Clear();
            MeshCopy copy = null;
            if (summary != null)
            {
                var run = Slot(slot);
                run.Timeline.SeekIndex(summary.Day);
                copy = ready ?? run.Session.GetMesh(summary.Day);
                var positions = new Vector3[copy.Vertices.Length];
                var normals = new Vector3[positions.Length];
                for (int i = 0; i < positions.Length; i++)
                {
                    var vertex = copy.Vertices[i];
                    positions[i] = new Vector3(vertex.x, vertex.y, vertex.z);
                    normals[i] = new Vector3(vertex.nx, vertex.ny, vertex.nz);
                }
                mesh.vertices = positions;
                mesh.normals = normals;
                mesh.colors32 = VertexColors(copy, null);
                mesh.triangles = copy.Indices;
                mesh.RecalculateBounds();
            }
            if (slot == ComparisonSlot.A) _copyA = copy;
            else _copyB = copy;
        }

        static Color32[] VertexColors(MeshCopy copy, uint? highlight)
        {
            var colors = new Color32[copy.Vertices.Length];
            for (int i = 0; i < colors.Length; i++)
            {
                var vertex = copy.Vertices[i];
                uint rgba = vertex.rgba;
                colors[i] = highlight.HasValue && vertex.organ_id == highlight.Value ? new Color32(255, 215, 72, 255)
                    : new Color32((byte)rgba, (byte)(rgba >> 8), (byte)(rgba >> 16), (byte)(rgba >> 24));
            }
            return colors;
        }

        void UpdateHighlight()
        {
            if (_copyA != null) _mesh.colors32 = VertexColors(_copyA, SelectedSlot == ComparisonSlot.A ? _inspector.HighlightId : null);
            if (_copyB != null) _peerMesh.colors32 = VertexColors(_copyB, SelectedSlot == ComparisonSlot.B ? _inspector.HighlightId : null);
        }

        bool CloudVisible => !_captureView && _showCloud && _scanSlot == SelectedSlot && _scanDay == CurrentDay && _cloud != null;

        void UpdateSceneLayout()
        {
            bool paired = Comparing && !_captureView && !CloudVisible;
            float Radius(Mesh mesh) => mesh == null ? .18f : Math.Max(.18f, mesh.bounds.extents.magnitude);
            float gap = Math.Max(.4f, Radius(_mesh) + Radius(_peerMesh) + .25f);
            Vector3 offset = paired && PlantCamera != null ? PlantCamera.transform.right * (gap / 2) : Vector3.zero;
            if (_renderer != null)
            {
                _renderer.transform.position = -offset;
                _renderer.enabled = (!_researchVisible || _captureView) && !CloudVisible
                    && (paired || SelectedSlot == ComparisonSlot.A) && _copyA != null;
            }
            if (_peerRenderer != null)
            {
                _peerRenderer.transform.position = offset;
                _peerRenderer.enabled = (!_researchVisible || _captureView) && !CloudVisible
                    && (paired || SelectedSlot == ComparisonSlot.B) && _copyB != null;
            }
        }

        void ResetScan()
        {
            _cloud?.Dispose(); _cloud = null;
            _scanner?.Dispose(); _scanner = null;
            _scanDay = -1; _showCloud = false;
            _cloudToggle?.SetValueWithoutNotify(false);
        }

        string ExportDirectory(ComparisonSlot? slot = null)
        {
            var selected = slot ?? SelectedSlot;
            string path = Comparing || selected == ComparisonSlot.B ? Path.Combine(OutputDirectory, selected.ToString()) : OutputDirectory;
            Directory.CreateDirectory(path);
            return path;
        }

        internal void TryUi(Action action)
        {
            try { action(); }
            catch (Exception error) { if (_status != null) _status.text = error.Message; }
        }

        IEnumerator ScanCurrent(bool fiction)
        {
            if (_busy || Recording || Simulation == null || VisibleSelected == null) yield break;
            Timeline.Playing = false;
            _comparisonPlaying = false;
            SetBusy(true, SelectedSlot);
            int day = CurrentDay;
            var seed = SelectedRun.ObservationSeed;
            var bounds = MeshFor(SelectedSlot).bounds;
            Exception failure = null;
            try
            {
                _scanner?.Dispose();
                var b = bounds; float r = Mathf.Max(.4f, b.extents.magnitude);
                // Native scanner coordinates are right-handed, Z up, metres.
                var scanner = new JObject { ["positions"] = new JArray { new JArray(b.center.x + 2 * r, b.center.z, b.center.y) }, ["target"] = new JArray(b.center.x, b.center.z, b.center.y), ["angular_step_deg"] = .75, ["fov_deg"] = 65, ["max_range_m"] = 100, ["range_noise_m"] = .001 };
                if (seed.HasValue) scanner["observation_seed"] = seed.Value;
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
                var statistics = JObject.Parse(_scanner.Statistics());
                if (seed.HasValue && (statistics["effective_observation_seed"]?.Type != JTokenType.Integer
                    || statistics["effective_observation_seed"].ToString(Formatting.None) != seed.Value.ToString(CultureInfo.InvariantCulture)))
                    throw new InvalidOperationException("The native scanner did not acknowledge the independent observation seed.");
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
                        _cloud = new PointCloudRenderer(Resources.Load<Shader>("PcSplat"), Resources.Load<ComputeShader>("PcDecimate")) { DayMax = Simulation.CurrentDay, HeightRange = new Vector2(bounds.min.y, Math.Max(.1f, bounds.max.y)) };
                        _cloud.Upload(display, extra); _cloud.SetBudget(Math.Min(points.Length, 500000));
                    }
                    finally { display.Dispose(); extra.Dispose(); }
                }
                _scanDay = day; _scanSlot = SelectedSlot;
                string directory = ExportDirectory();
                _scanner.Export(Path.Combine(directory, "scan_day_" + day + ".ply"), "ply");
                statistics["plant_returns"] = _plantReturns;
                statistics["simulated_data"] = true; statistics["day"] = day; statistics["state_hash"] = Simulation.StateHash(day);
                statistics["crop"] = Report.Crop; statistics["seed"] = Report.Seed;
                statistics["biological_seed"] = Report.Seed;
                statistics["observation_seed"] = seed ?? Report.Seed;
                statistics["observation_seed_source"] = seed.HasValue ? "explicit" : "biological_fallback";
                statistics["organ_class_counts"] = JObject.FromObject(points.GroupBy(p => p.organ_class).ToDictionary(group => group.Key.ToString(CultureInfo.InvariantCulture), group => group.Count()));
                File.WriteAllText(Path.Combine(directory, "scan_day_" + day + ".json"), statistics.ToString());
                UpdateSceneLayout();
                _status.text = points.Length + " simulated TLS returns (" + _plantReturns + " plant) at day " + day + (fiction ? "; see-through soil FICTION." : "; soil occludes underground organs.");
            }
            finally { SetBusy(false); }
        }

        Bounds ViewBounds()
        {
            var active = MeshFor(SelectedSlot);
            var bounds = active == null ? new Bounds(Vector3.zero, Vector3.zero) : active.bounds;
            if (!Comparing || _captureView || CloudVisible) return bounds;
            bool showA = _copyA != null, showB = _copyB != null;
            if (showA) { bounds = _mesh.bounds; bounds.center += _renderer.transform.position; }
            if (showB)
            {
                var peer = _peerMesh.bounds;
                peer.center += _peerRenderer.transform.position;
                if (showA) bounds.Encapsulate(peer); else bounds = peer;
            }
            return bounds;
        }
        void FitCamera()
        {
            if (PlantCamera == null) return;
            UpdateSceneLayout();
            var bounds = ViewBounds(); float extent = Math.Max(.3f, bounds.extents.magnitude);
            PlantCamera.transform.position = bounds.center + new Vector3(1.7f, .6f, -2.7f) * extent;
            PlantCamera.transform.LookAt(bounds.center); PlantCamera.nearClipPlane = .005f; PlantCamera.farClipPlane = Math.Max(100, extent * 20);
            UpdateSceneLayout();
            ApplyLessonCamera();
        }
        void RefreshEvidence()
        {
            if (_parametersPanel == null) return; _parametersPanel.contentContainer.Clear();
            if (Report == null) return;
            var provenance = JsonConvert.DeserializeObject<JObject>(Report.Provenance, new JsonSerializerSettings { DateParseHandling = DateParseHandling.None });
            if (provenance["resolved_inputs"] is JObject resolved)
            {
                var lifecycle = resolved["lifecycle"];
                var forcing = resolved["forcing"];
                var info = resolved["scenario_info"] as JObject;
                var initialization = (JObject)resolved["initial_state"];
                string origin = (initialization?["calendar_origin"] as JObject)?.Value<string>("v") ?? "crop calendar origin";
                string propagule = (initialization?["propagule"] as JObject)?.Value<string>("v") ?? "propagule";
                string label = (string)info?["label"] ?? (string)info?["id"] ?? (string)resolved["crop"];
                string summary = label + " · " + resolved["paramset"] + " · " + resolved["model_profile"]?["id"] + " · seed " + resolved["biological_seed"]
                    + "\nDay 0 · " + origin + " · " + propagule
                    + "\n" + forcing?["temperature_source"] + " forcing · " + lifecycle?["endpoint_kind"] + " endpoint · safety day " + lifecycle?["safety_max_days"];
                if (resolved["management_events"] is JArray scheduled) summary += "\nScenario v2 · " + scheduled.Count + " scheduled management events";
                _parametersPanel.Add(new Label(summary) { style = { whiteSpace = WhiteSpace.Normal, fontSize = 11, marginBottom = 5 } });
            }
            var parameters = provenance["used_parameters"] as JObject;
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
            try { WriteSelectedReport(); }
            catch (Exception e) { Fail(e); }
        }

        void WriteSelectedReport()
        {
            string directory = ExportDirectory();
            Report.Language = _language;
            ReportWriter.WriteDocx(Path.Combine(directory, "report_" + _language + ".docx"), Report);
            File.WriteAllText(Path.Combine(directory, "metrics.tsv"), TableExport.Tsv(Report.Days));
            File.WriteAllText(Path.Combine(directory, "provenance.json"), Report.Provenance);
            _status.text = "Report and table saved in " + directory;
        }
        void Update()
        {
            if (_researchVisible) return;
            if (!Recording && !_busy && (Timeline.Days.Count != 0 || Comparing && ComparisonFrames.Count != 0) && Input.mousePosition.x > Screen.width * .26f)
            {
                var target = ViewBounds().center;
                if (Input.GetMouseButton(1))
                {
                    PlantCamera.transform.RotateAround(target, Vector3.up, Input.GetAxis("Mouse X") * 3);
                    PlantCamera.transform.RotateAround(target, PlantCamera.transform.right, -Input.GetAxis("Mouse Y") * 3);
                    PlantCamera.transform.LookAt(target);
                    UpdateSceneLayout();
                }
                float scroll = Input.mouseScrollDelta.y;
                if (scroll != 0) { var offset = PlantCamera.transform.position - target; float distance = Mathf.Clamp(offset.magnitude * Mathf.Pow(.85f, scroll), .1f, 1000); PlantCamera.transform.position = target + offset.normalized * distance; }
            }
            if (!Recording && CloudVisible) _cloud?.Draw(PlantCamera);
            if (_busy || Recording || !(Comparing ? _comparisonPlaying : Timeline.Playing)) return;
            _elapsed += Time.unscaledDeltaTime;
            if (_elapsed < .10f) return;
            _elapsed = 0;
            try
            {
                if (Comparing) ShowAlignedIndex(ComparisonIndex + 1);
                else { Timeline.Step(); ShowIndex(Timeline.Index); }
            }
            catch (Exception e) { _comparisonPlaying = false; Timeline.Playing = false; Fail(e); }
        }
        void Fail(Exception error) { Debug.LogError("[CropSim] " + error); if (_status != null) _status.text = error.Message; if (Application.isBatchMode) Application.Quit(20); }
        void OnDestroy()
        {
            if (_researchPanel != null && _researchPlant != null)
                _researchPanel.DisplayedDayChanged -= _researchPlant.SetDay;
            _researchPanel?.Dispose();
            _researchPlant?.Dispose();
            _activeJob?.Dispose(); ResetScan(); _runB.Dispose(); _runA.Dispose(); _context?.Dispose(); _core?.Dispose();
            void Release(UnityEngine.Object value) { if (value != null) { if (Application.isPlaying) Destroy(value); else DestroyImmediate(value); } }
            Release(_mesh); Release(_peerMesh); Release(_peerRenderer == null ? null : _peerRenderer.gameObject);
            if (_filter != null) Release(_filter.gameObject);
        }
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
