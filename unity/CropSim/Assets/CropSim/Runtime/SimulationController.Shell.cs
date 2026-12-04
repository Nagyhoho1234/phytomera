using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Linq;
using CropSim.Core;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Unity.Collections;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    // Shell, shared playback and guided lessons. Presentation only: every number still comes from the native core.
    public sealed partial class SimulationController
    {
        AppShell _shell;
        LessonPanel _lessonPanel;
        Lesson _lesson;
        string _lessonMetric;
        public bool FreeCamera { get; set; }
        public string Language => _language;
        public Lesson ActiveLesson => _lesson;

        internal string ActiveProfile => _researchVisible ? ShellModel.W4 : ShellModel.CodeForNative(EditorFor(SelectedSlot).Profile);
        internal bool ResearchVisible => _researchVisible;
        YieldPanel _yieldPanel;
        internal string CurrentCrop => EditorFor(SelectedSlot).Crop ?? "tomato";

        void BuildShell()
        {
            _shell = new AppShell(this, _language);
            if (_lesson != null && !Comparing) _lesson = null;
            _lessonPanel = null;
            if (_lesson != null)
            {
                _lessonPanel = new LessonPanel(this, _lesson, _language, _lessonMetric);
                _root.Add(_lessonPanel);
            }
            _yieldPanel = new YieldPanel(this, _language);
            _root.Add(_yieldPanel);
            // Bars last so pop-up menus from the top bar draw above the lesson panel.
            _root.Add(_shell.Bottom);
            _root.Add(_shell.Top);
            // The sidebar sits between the two bars.
            _simulationSidebar.style.position = Position.Absolute;
            _simulationSidebar.style.left = 0; _simulationSidebar.style.top = AppShell.TopHeight; _simulationSidebar.style.bottom = AppShell.BottomHeight;
            _simulationSidebar.style.maxHeight = StyleKeyword.None;
            _simulationSidebar.style.marginTop = 8; _simulationSidebar.style.marginBottom = 8;
            _shell.Refresh();
            ShowWelcome();
            UiLocalizer.Start(_root, _language);
        }

        // ---- first-run welcome ------------------------------------------------

        bool _welcomeChecked, _welcomeOpen;
        WelcomePanel _welcome;

        /// <summary>Adds the welcome card on top of the shell on the first launch of an interactive session (or with -welcome).</summary>
        void ShowWelcome()
        {
            if (!_welcomeChecked)
            {
                _welcomeChecked = true;
                _welcomeOpen = HasArg("-welcome") || (!Application.isBatchMode && !HasSimulationArguments && !File.Exists(WelcomePanel.FlagPath));
            }
            if (!_welcomeOpen) return;
            _welcome = new WelcomePanel(this, _language);
            _root.Add(_welcome);
        }

        internal void CloseWelcome(bool startYieldLesson)
        {
            _welcomeOpen = false;
            _welcome?.RemoveFromHierarchy();
            _welcome = null;
            if (!HasArg("-welcome")) WelcomePanel.MarkSeen();
            if (startYieldLesson) StartLesson("yield-season");
        }

        public void SelectProfile(string code)
        {
            var profile = ShellModel.ByCode(code);
            if (!profile.Enabled || _busy || Recording) return;
            if (profile.Research)
            {
                if (_lesson != null) EndLesson();
                SetResearchVisible(true);
                if (_researchPanel.RunFor(0) == null && File.Exists(ResearchPanel.BundledExamplePath())) _ = _researchPanel.LoadExampleAsync();
            }
            else if (code == ShellModel.Yield)
            {
                // Y is tomato only: load the coupled greenhouse scenario (Vanthoor yield on the botanical architecture).
                if (_researchVisible) SetResearchVisible(false);
                EditorFor(SelectedSlot).ReplaceDraft(LessonCatalog.BuildYieldScenario(ShellModel.YieldSpring, DataDirectory));
            }
            else
            {
                if (_researchVisible) SetResearchVisible(false);
                EditorFor(SelectedSlot).SelectProfile(profile.NativeProfileId);
            }
            _shell?.Refresh();
        }

        public void SelectCrop(string crop)
        {
            if (_busy || Recording || _researchVisible) return;
            // The coupled yield profile exists for tomato only; another crop leaves it for the botanical profile.
            if (ActiveProfile == ShellModel.Yield && crop != "tomato") EditorFor(SelectedSlot).SelectProfile("botanical");
            EditorFor(SelectedSlot).SelectCrop(crop);
            _shell?.Refresh();
        }

        public void SelectScenario(string label)
        {
            if (_busy || Recording) return;
            if (_researchVisible) return; // research scenarios run from the Run button
            _shell?.SetScenarioValue(label);
            if (ActiveProfile == ShellModel.Yield) { EditorFor(SelectedSlot).ReplaceDraft(LessonCatalog.BuildYieldScenario(label, DataDirectory)); return; }
            EditorFor(SelectedSlot).ApplyPreset(label);
        }

        public void RunSelectedScenario()
        {
            if (_busy || Recording) return;
            if (!_researchVisible) { EditorFor(SelectedSlot).RunNow(); return; }
            string choice = _shell?.ScenarioChoice ?? ShellModel.W4Example;
            if (choice == ShellModel.W4Example) { _ = _researchPanel.LoadExampleAsync(); return; }
            string file = choice == ShellModel.W4WholePlant ? "w4_plant_v1.json" : "w4_controlled_v1.json";
            string path = Path.Combine(ResearchExecutionPanel.ExamplesDirectory(), file);
            if (!File.Exists(path)) throw new FileNotFoundException("The packaged research example is missing.", path);
            _ = _researchPanel.ExecuteScenarioAsync(path, "80");
        }

        internal ShellPlayback ShellPlaybackState()
        {
            if (_researchVisible && _researchPanel != null)
            {
                bool has = _researchPanel.RunFor(0) != null;
                return new ShellPlayback(has, _researchPanel.IsPlaying, _researchPanel.Day, _researchPanel.LastVisibleDay,
                    has ? "DAT " + _researchPanel.Day + " / " + _researchPanel.LastVisibleDay + (_language == "hu" ? " · W4 kutatás" : " · W4 research") : ShellText.Text("No W4 run loaded", _language));
            }
            if (Comparing)
            {
                if (ComparisonFrames.Count == 0) return new ShellPlayback(false, false, 0, 0, ShellText.Text("Run A and B to start playback", _language));
                var frame = AlignedFrame;
                return new ShellPlayback(!_busy, _comparisonPlaying, ComparisonIndex, ComparisonFrames.Count - 1,
                    ComparisonModel.AlignmentLabel(Alignment) + " " + (frame?.Day ?? 0));
            }
            var current = Timeline.Current;
            if (current == null) return new ShellPlayback(false, false, 0, 0, ShellText.Text("Run a scenario to start playback", _language));
            return new ShellPlayback(!_busy, Timeline.Playing, Timeline.Index, Timeline.Days.Count - 1,
                Labels.Get("day", _language) + " " + current.Day + " · " + current.Stage);
        }

        internal void ShellSeek(int index)
        {
            if (_researchVisible) { if (_researchPanel != null && index != _researchPanel.Day) _researchPanel.SelectDay(index); return; }
            if (!_busy && !Recording) ShowIndex(index);
        }

        internal void ShellTogglePlay()
        {
            if (_researchVisible) { _researchPanel?.TogglePlayback(); return; }
            if (_busy || Recording) return;
            if (Comparing)
            {
                if (!_comparisonPlaying && ComparisonIndex >= ComparisonFrames.Count - 1) ShowAlignedIndex(0);
                ToggleComparisonPlayback();
                return;
            }
            if (Timeline.Days.Count == 0) return;
            if (!Timeline.Playing && Timeline.Index >= Timeline.Days.Count - 1) ShowIndex(0);
            Timeline.Playing = !Timeline.Playing;
        }

        internal void ShellStep()
        {
            if (_researchVisible)
            {
                if (_researchPanel != null && _researchPanel.Day < _researchPanel.LastVisibleDay) _researchPanel.SelectDay(_researchPanel.Day + 1);
                return;
            }
            if (_busy || Recording) return;
            if (Comparing) ShowAlignedIndex(ComparisonIndex + 1);
            else if (Timeline.Days.Count != 0) { Timeline.Step(); ShowIndex(Timeline.Index); }
        }

        internal void ShellCopyTable()
        {
            if (_researchVisible) { _researchPanel?.Export(organRecords: false, copy: true); return; }
            if (Report == null) throw new InvalidOperationException("Run a scenario first.");
            GUIUtility.systemCopyBuffer = TableExport.Tsv(Timeline.Days);
            _status.text = ShellText.Text("Table copied.", _language);
        }

        internal void ShellExport()
        {
            if (_researchVisible) { _researchPanel?.Export(organRecords: false, copy: false); return; }
            if (_busy || Recording) return;
            if (Comparing && _runA.Session != null && _runB.Session != null) ExportComparison(Path.Combine(OutputDirectory, "comparison"));
            else Export();
        }

        // ---- guided lessons -------------------------------------------------

        public void StartLesson(string id)
        {
            if (_busy || Recording) return;
            StartCoroutine(Guarded(RunLesson(id, autoplay: true)));
        }

        public void EndLesson()
        {
            _lesson = null;
            _comparisonPlaying = false;
            SetupUi();
        }

        public IEnumerator RunLesson(string id, bool autoplay)
        {
            var lesson = LessonCatalog.ById(id);
            if (_busy || Recording) yield break;
            if (_researchVisible) SetResearchVisible(false);
            _lesson = null;
            string examples = LessonCatalog.ExamplesDirectory(DataDirectory);
            var requestA = LessonCatalog.Build(lesson.A, DataDirectory, examples);
            var requestB = LessonCatalog.Build(lesson.B, DataDirectory, examples);
            SetComparisonMode(true);
            SelectRun(ComparisonSlot.A);
            EditorFor(ComparisonSlot.A).ReplaceDraft(requestA);
            EditorFor(ComparisonSlot.B).ReplaceDraft(requestB);
            yield return RunInSlot(ComparisonSlot.A, requestA.InputJson, requestedDay: requestA.RequestedDay);
            SelectRun(ComparisonSlot.B);
            yield return RunInSlot(ComparisonSlot.B, requestB.InputJson, requestedDay: requestB.RequestedDay);
            SelectRun(ComparisonSlot.A);
            if (_runA.Session == null || _runB.Session == null) throw new InvalidOperationException("Lesson '" + id + "' did not produce both runs.");
            SetAlignment(ComparisonAlignment.Chronological);
            var metrics = ComparisonModel.Metrics(_runA.Report, _runB.Report);
            _lessonMetric = metrics.Contains(lesson.Metric) ? lesson.Metric : metrics.Contains("height_m") ? "height_m" : metrics.First();
            _lesson = lesson;
            FreeCamera = false;
            _comparisonPlaying = false;
            SetupUi();
            ShowAlignedIndex(0);
            if (autoplay) _comparisonPlaying = true;
            _status.text = (_language == "hu" ? "Lecke: " : "Lesson: ") + lesson.Title(_language);
        }

        // ---- lesson video (paired view with the lesson camera path; same off-screen recorder) ----

        internal int LessonFrameCount => Comparing && _lesson != null ? ComparisonFrames.Count : 0;
        bool _freeCameraBeforeCapture;
        internal void BeginLessonCapture() { _comparisonPlaying = false; _freeCameraBeforeCapture = FreeCamera; FreeCamera = false; }
        internal void ShowLessonFrame(int index)
        {
            if (!Comparing || ComparisonFrames.Count == 0) return;
            ComparisonIndex = Math.Max(0, Math.Min(index, ComparisonFrames.Count - 1));
            PresentAligned();
        }
        internal void EndLessonCapture(int index) { ShowLessonFrame(index); FreeCamera = _freeCameraBeforeCapture; }

        /// <summary>One click: records the active lesson (both plants, the lesson camera path) to lesson_&lt;id&gt;.mp4 under the output folder.</summary>
        public void RecordLessonVideo()
        {
            if (_lesson == null || _busy || Recording) return;
            string path = Path.Combine(OutputDirectory, "lessons", "lesson_" + _lesson.Id + ".mp4");
            string hu = _language == "hu" ? "hu" : "en";
            _status.text = hu == "hu" ? "Lecke videó rögzítése…" : "Recording lesson video…";
            StartCoroutine(Guarded(GetComponent<GrowthRecorder>().Capture(path, 300, 30,
                ok => _status.text = ok ? (hu == "hu" ? "Lecke videó mentve: " : "Lesson video saved: ") + path : (hu == "hu" ? "A rögzítés nem sikerült; lásd a naplót." : "Capture failed; see log."),
                lesson: true)));
        }

        /// <summary>Camera follows the lesson's keyframes as a function of playback progress.</summary>
        internal void ApplyLessonCamera()
        {
            if (_lesson == null || FreeCamera || PlantCamera == null || !Comparing || ComparisonFrames.Count == 0 || _captureView) return;
            float progress = ComparisonFrames.Count <= 1 ? 0 : (float)ComparisonIndex / (ComparisonFrames.Count - 1);
            var key = _lesson.Camera.Evaluate(progress);
            UpdateSceneLayout();
            var bounds = ViewBounds();
            float extent = Math.Max(.3f, bounds.extents.magnitude);
            float az = key.Azimuth * Mathf.Deg2Rad, el = key.Elevation * Mathf.Deg2Rad;
            var direction = new Vector3(Mathf.Cos(el) * Mathf.Sin(az), Mathf.Sin(el), -Mathf.Cos(el) * Mathf.Cos(az));
            PlantCamera.transform.position = bounds.center + direction * key.Distance * extent;
            PlantCamera.transform.LookAt(bounds.center);
            PlantCamera.nearClipPlane = .005f; PlantCamera.farClipPlane = Math.Max(100, extent * 20);
            UpdateSceneLayout();
        }

        IEnumerator RunLessonSelftest()
        {
            string id = Option("-lesson", required: true);
            var lesson = LessonCatalog.ById(id);
            yield return RunLesson(id, autoplay: false);
            string metric = _lessonMetric;
            double Last(RunReport r) => r.Days.Last().Measurement(metric) ?? double.NaN;
            double Max(RunReport r) => r.Days.Max(d => d.Measurement(metric) ?? double.NegativeInfinity);
            bool differs = ComparisonFrames.Any(f => f.Delta(metric).HasValue && Math.Abs(f.Delta(metric).Value) > 1e-9);
            if (_runA.Report.Days.Count < 2 || _runB.Report.Days.Count < 2) throw new InvalidOperationException("Lesson run is too short.");
            if (!differs) throw new InvalidOperationException("Lesson '" + id + "' shows no difference between A and B in " + metric + ".");
            if (_lesson == null || _lessonPanel == null) throw new InvalidOperationException("Lesson panel was not shown.");
            // Camera path: first and last frames must differ, and the pose must come from the path.
            ShowAlignedIndex(0); var start = PlantCamera.transform.position;
            ShowAlignedIndex(ComparisonFrames.Count - 1); var end = PlantCamera.transform.position;
            if ((start - end).sqrMagnitude < 1e-6f) throw new InvalidOperationException("The lesson camera path did not move.");
            string directory = Path.Combine(OutputDirectory, "comparison");
            ExportComparison(directory);
            if (HasArg("-lessonVideo"))
            {
                bool recorded = false;
                yield return GetComponent<GrowthRecorder>().Capture(Arg("-lessonVideo"), 300, 30, ok => recorded = ok, lesson: true);
                if (!recorded) throw new InvalidOperationException("Lesson video capture failed; see the log.");
            }
            int Sentences(string text) => System.Text.RegularExpressions.Regex.Split(text, @"(?<!\d)[.?!]\s+").Count(part => part.Length > 0); // Hungarian ordinals such as "45. nap" do not end a sentence
            var result = new JObject
            {
                ["ok"] = true, ["lesson"] = id, ["metric"] = metric,
                ["a_label"] = lesson.A.Label, ["b_label"] = lesson.B.Label,
                ["a_days"] = _runA.Report.Days.Count, ["b_days"] = _runB.Report.Days.Count,
                ["a_last"] = Last(_runA.Report), ["b_last"] = Last(_runB.Report), ["a_max"] = Max(_runA.Report), ["b_max"] = Max(_runB.Report),
                ["a_hash"] = _runA.Report.Days.Last().StateHash, ["b_hash"] = _runB.Report.Days.Last().StateHash,
                ["frames"] = ComparisonFrames.Count, ["differs"] = differs,
                ["camera_start"] = new JArray(start.x, start.y, start.z), ["camera_end"] = new JArray(end.x, end.y, end.z),
                ["sentences_en"] = Sentences(lesson.BodyEn), ["sentences_hu"] = Sentences(lesson.BodyHu),
                ["honesty_en"] = lesson.BodyStatesLimit("en"), ["honesty_hu"] = lesson.BodyStatesLimit("hu"),
                ["comparison_report"] = "comparison/comparison.docx",
                ["adapter"] = SystemInfo.graphicsDeviceName
            };
            File.WriteAllText(Path.Combine(OutputDirectory, "lesson_selftest.json"), result.ToString());
        }

        // ---- off-screen shell screenshot -------------------------------------

        /// <summary>Renders the plant camera and the UI document into separate off-screen textures and composites them. No screen capture.</summary>
        IEnumerator CaptureShell(string path, int width = 1600, int height = 900)
        {
            UiLocalizer.Apply(_root, _language);
            yield return null;
            yield return null;
            var gpu = GpuGate.Inspect(null);
            if (gpu.Software) throw new InvalidOperationException("Hardware GPU required for screenshots: " + gpu.Reason);
            var document = GetComponent<UIDocument>();
            var original = document.panelSettings;
            var ui = new RenderTexture(width, height, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { name = "Shell UI off-screen" };
            var plant = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { name = "Shell plant off-screen" };
            var settings = Instantiate(Panel);
            settings.targetTexture = ui; settings.clearColor = true; settings.colorClearValue = new Color(0, 0, 0, 0);
            document.panelSettings = settings;
            try
            {
                for (int i = 0; i < 6; i++) yield return null;
                yield return new WaitForEndOfFrame();
                var request = new UniversalRenderPipeline.SingleCameraRequest { destination = plant };
                float aspect = PlantCamera.aspect;
                PlantCamera.aspect = (float)width / height;
                UpdateSceneLayout();
                if (!RenderPipeline.SupportsRenderRequest(PlantCamera, request)) throw new InvalidOperationException("Off-screen render request is unsupported.");
                RenderPipeline.SubmitRenderRequest(PlantCamera, request);
                PlantCamera.ResetAspect();
                var plantPixels = Read(plant); var uiPixels = Read(ui);
                if (HasArg("-shotLayers"))
                {
                    var layer = new Texture2D(width, height, TextureFormat.RGBA32, false);
                    layer.SetPixels32(uiPixels); layer.Apply(false);
                    File.WriteAllBytes(path + ".ui.png", ImageConversion.EncodeToPNG(layer));
                    Destroy(layer);
                }
                var output = new Color32[plantPixels.Length];
                for (int i = 0; i < output.Length; i++)
                {
                    var u = uiPixels[i]; var p = plantPixels[i];
                    float a = u.a / 255f;
                    // UI Toolkit writes premultiplied colour; composite over the plant render.
                    output[i] = new Color32(
                        (byte)Mathf.Min(255, u.r + p.r * (1 - a)), (byte)Mathf.Min(255, u.g + p.g * (1 - a)), (byte)Mathf.Min(255, u.b + p.b * (1 - a)), 255);
                }
                var texture = new Texture2D(width, height, TextureFormat.RGBA32, false);
                try
                {
                    texture.SetPixels32(output); texture.Apply(false);
                    Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
                    File.WriteAllBytes(path, ImageConversion.EncodeToPNG(texture));
                }
                finally { Destroy(texture); }
                Debug.Log("[CropSim] Shell screenshot " + path + " on " + SystemInfo.graphicsDeviceName);
            }
            finally
            {
                document.panelSettings = original;
                Destroy(settings); ui.Release(); plant.Release(); Destroy(ui); Destroy(plant);
            }
        }

        /// <summary>-shot file.png [-shotProgress 0..1]: seek, let the layout settle, then capture off-screen.</summary>
        IEnumerator ShotIfRequested()
        {
            if (!HasArg("-shot")) yield break;
            string path = Option("-shot", required: true);
            if (double.TryParse(Arg("-shotProgress"), NumberStyles.Float, CultureInfo.InvariantCulture, out double progress))
            {
                progress = Math.Max(0, Math.Min(1, progress));
                if (Comparing) ShowAlignedIndex((int)Math.Round(progress * Math.Max(0, ComparisonFrames.Count - 1)));
                else if (Timeline.Days.Count != 0) ShowIndex((int)Math.Round(progress * (Timeline.Days.Count - 1)));
            }
            for (int i = 0; i < 20; i++) yield return null;
            if (HasArg("-uiDump")) { var field = _shell.Top.Q<DropdownField>("shell-crop"); DumpStyles(field, 0); DumpStyles(_shell.Top.Q<Button>("shell-profile-F"), 0); }
            if (HasArg("-textDump")) { UiLocalizer.Apply(_root, _language); File.WriteAllLines(Option("-textDump", required: true), CollectVisibleText(_root)); }
            yield return CaptureShell(path);
        }

        /// <summary>Every text and tooltip in the live UI tree (also inside collapsed foldouts), for the language audit.</summary>
        static System.Collections.Generic.List<string> CollectVisibleText(VisualElement root)
        {
            var lines = new System.Collections.Generic.List<string>();
            void Walk(VisualElement element, string path)
            {
                if (element.ClassListContains("unity-base-text-field__input")) return;
                string here = path + "/" + (string.IsNullOrEmpty(element.name) ? element.GetType().Name : element.name);
                if (element is TextElement text && !string.IsNullOrWhiteSpace(text.text)) lines.Add(here + " :: " + text.text.Replace("\n", " | "));
                if (!string.IsNullOrEmpty(element.tooltip)) lines.Add(here + " :: [tooltip] " + element.tooltip);
                if (element is DropdownField dropdown) lines.Add(here + " :: [choices] " + string.Join(" ; ", dropdown.choices.Select(dropdown.formatListItemCallback ?? (c => c))));
                foreach (var child in element.hierarchy.Children()) Walk(child, here);
            }
            Walk(root, "");
            return lines;
        }

        static void DumpStyles(VisualElement element, int depth)
        {
            var rs = element.resolvedStyle;
            Debug.Log("[UiDump] " + new string(' ', depth * 2) + element.GetType().Name + " ." + string.Join(".", element.GetClasses()) + " bg=" + rs.backgroundColor + " fg=" + rs.color + " img=" + (rs.backgroundImage.texture != null ? rs.backgroundImage.texture.name : rs.backgroundImage.sprite != null ? rs.backgroundImage.sprite.name : rs.backgroundImage.vectorImage != null ? "vector" : "none") + " tint=" + rs.unityBackgroundImageTintColor + " op=" + rs.opacity + " bw=" + rs.borderTopWidth + " bc=" + rs.borderTopColor);
            foreach (var child in element.Children()) DumpStyles(child, depth + 1);
        }

        static Color32[] Read(RenderTexture target)
        {
            var request = AsyncGPUReadback.Request(target, 0, TextureFormat.RGBA32);
            request.WaitForCompletion();
            if (request.hasError) throw new InvalidOperationException("GPU readback failed for " + target.name);
            // Same orientation as Texture2D (row 0 is the bottom row).
            return request.GetData<Color32>().ToArray();
        }
    }
}
