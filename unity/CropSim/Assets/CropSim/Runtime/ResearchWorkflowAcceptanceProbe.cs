using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.UIElements;
using Debug = UnityEngine.Debug;
using Object = UnityEngine.Object;

namespace CropSim.Runtime
{
    // The release verifier opts in explicitly. The probe acts on the shipped document and
    // records its answers in the caller's isolated output directory.
    public sealed class ResearchWorkflowAcceptanceProbe : MonoBehaviour
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Install()
        {
            string task = SimulationController.Arg("-researchWorkflowCase");
            if (string.IsNullOrEmpty(task)) return;
            new GameObject("Research workflow acceptance").AddComponent<ResearchWorkflowAcceptanceProbe>();
        }

        IEnumerator Start()
        {
            string output = SimulationController.Arg("-output");
            if (string.IsNullOrWhiteSpace(output))
            {
                Debug.LogError("Workflow acceptance requires an isolated -output directory.");
                Application.Quit(31);
                yield break;
            }
            Directory.CreateDirectory(output);
            using var run = Exercise(SimulationController.Arg("-researchWorkflowCase"), output,
                SimulationController.Arg("-researchWorkflowFixtures"), SimulationController.Arg("-researchWorkflowFineCheckpoint"),
                savedDraft: SimulationController.Arg("-researchWorkflowSavedDraft"));
            while (true)
            {
                bool more = false;
                try { more = run.MoveNext(); }
                catch (Exception error)
                {
                    Debug.LogException(error);
                    File.WriteAllText(Path.Combine(output, "workflow-fail.txt"), error.ToString());
                    Application.Quit(31);
                }
                if (!more) break;
                yield return run.Current;
            }
            if (!File.Exists(Path.Combine(output, "workflow-fail.txt")))
            {
                File.WriteAllText(Path.Combine(output, "workflow-pass.txt"), SystemInfo.graphicsDeviceName + Environment.NewLine);
                Application.Quit(0);
            }
        }

        // The hardware Editor gate calls the same journey against its production Play Mode scene.
        public static IEnumerator<object> Exercise(string task, string output, string fixtures, string fineCheckpoint = null,
            bool requireBundledStartup = true, string savedDraft = null)
        {
            Directory.CreateDirectory(output);
            Require(SystemInfo.supportsAsyncGPUReadback && SystemInfo.graphicsDeviceType != GraphicsDeviceType.Null &&
                    !SystemInfo.graphicsDeviceName.Contains("Microsoft"), "Workflow verification needs hardware GPU readback.");
            UIDocument document = null;
            foreach (var frame in Until(() =>
                         {
                             document = Object.FindFirstObjectByType<SimulationController>()?.GetComponent<UIDocument>();
                             return document?.rootVisualElement?.Q<Button>("open-research") != null;
                         }, "the production document")) yield return frame;
            if (task == "ordinary-render")
            {
                foreach (var frame in ObserveOrdinaryRender(document, output)) yield return frame;
                yield break;
            }
            var ui = new Journey(document, output, fixtures);
            ui.OpenResearch();
            if (requireBundledStartup)
            {
                if (Application.isBatchMode) Click(Query<Button>(ui.Viewer, "research-load-example"));
                foreach (var frame in Until(() => ui.Viewer.Q<SliderInt>("research-day")?.highValue == 80,
                             "the bundled DAT 80 example")) yield return frame;
                ui.Record("bundled startup");
            }

            IEnumerable journey = task switch
            {
                "journey" => ui.Run(),
                "fine" => ui.Fine(fineCheckpoint),
                "reopen" => ui.Reopen(savedDraft),
                "cancel" or "back" or "close" => ui.Interrupt(task),
                _ => throw new ArgumentException($"Unknown Research workflow acceptance case: {task}")
            };
            foreach (var frame in journey) yield return frame;
        }

        [Serializable]
        sealed class StartupObservation
        {
            public string adapter, graphicsApi, source, storedSha256, payloadSha256, modelProfile, stateHash;
            public string researchStatus, plantStatus;
            public string documentPosition, documentWidth, documentHeight, documentLeft, documentRight, documentTop, documentBottom;
            public int screenWidth, screenHeight, profileVersion, displayedDat = -1, committedDat = -1, width, height;
            public int targetDisplay, displayCount, renderingWidth, renderingHeight;
            public int mainSystemWidth, mainSystemHeight, mainRenderingWidth, mainRenderingHeight;
            public float pixelsPerPoint, configuredPanelScale;
            public bool mainDisplayActive;
            public bool researchPanelVisible, viewportVisible, imageVisible, hasPanelTarget, hasExistingPlantTarget;
            public Rect panelTreeBounds, documentRootBounds, documentParentBounds, researchPanelBounds, workspaceBounds;
            public Rect viewportBounds, imageBounds;
            public double nonBackgroundFraction;
        }

        static IEnumerable ObserveOrdinaryRender(UIDocument document, string output)
        {
            Require(!Application.isBatchMode, "The passive startup observer requires ordinary non-batch initialization.");
            var observation = new StartupObservation
            {
                adapter = SystemInfo.graphicsDeviceName,
                graphicsApi = SystemInfo.graphicsDeviceType.ToString(),
            };
            string path = Path.Combine(output, "ordinary-startup-observation.json");
            float deadline = Time.realtimeSinceStartup + 40;
            try
            {
                while (Time.realtimeSinceStartup < deadline)
                {
                    var root = document.rootVisualElement;
                    var panel = root.Q<ResearchPanel>("research-panel");
                    var run = panel?.RunFor(0);
                    var viewport = panel?.Viewport;
                    var image = viewport?.Q<Image>("research-plant-image");
                    var target = image?.image as RenderTexture;
                    observation.screenWidth = Screen.width;
                    observation.screenHeight = Screen.height;
                    observation.targetDisplay = document.panelSettings.targetDisplay;
                    observation.configuredPanelScale = document.panelSettings.scale;
                    observation.displayCount = Display.displays.Length;
                    var mainDisplay = Display.main;
                    if (mainDisplay != null)
                    {
                        observation.mainSystemWidth = mainDisplay.systemWidth;
                        observation.mainSystemHeight = mainDisplay.systemHeight;
                        observation.mainRenderingWidth = mainDisplay.renderingWidth;
                        observation.mainRenderingHeight = mainDisplay.renderingHeight;
                        observation.mainDisplayActive = mainDisplay.active;
                    }
                    if (observation.targetDisplay >= 0 && observation.targetDisplay < observation.displayCount)
                    {
                        var display = Display.displays[observation.targetDisplay];
                        observation.renderingWidth = display.renderingWidth;
                        observation.renderingHeight = display.renderingHeight;
                    }
                    float scale = root.scaledPixelsPerPoint;
                    observation.pixelsPerPoint = float.IsNaN(scale) || float.IsInfinity(scale) ? 0 : scale;
                    observation.displayedDat = panel?.Day ?? -1;
                    observation.committedDat = run?.Metadata.CommittedDay ?? -1;
                    observation.source = panel?.PathFor(0);
                    observation.modelProfile = run?.Metadata.ModelProfile;
                    observation.profileVersion = run?.Metadata.ProfileVersion ?? 0;
                    observation.storedSha256 = run?.Metadata.FileSha256;
                    observation.payloadSha256 = run?.Metadata.PayloadSha256;
                    observation.researchStatus = panel?.Status;
                    observation.plantStatus = viewport?.Q<Label>("research-plant-status")?.text;
                    observation.stateHash = run != null ? run.Days[Math.Min(run.Metadata.CommittedDay, panel.Day)].StateHash : null;
                    observation.researchPanelVisible = panel != null && panel.visible && panel.resolvedStyle.display == DisplayStyle.Flex;
                    observation.viewportVisible = viewport != null && viewport.visible;
                    observation.imageVisible = image != null && image.visible && image.resolvedStyle.display == DisplayStyle.Flex;
                    observation.panelTreeBounds = root.panel?.visualTree?.worldBound ?? default;
                    observation.documentRootBounds = root.worldBound;
                    observation.documentParentBounds = root.parent?.worldBound ?? default;
                    observation.documentPosition = root.style.position.value.ToString();
                    observation.documentWidth = root.style.width.ToString();
                    observation.documentHeight = root.style.height.ToString();
                    observation.documentLeft = root.style.left.ToString();
                    observation.documentRight = root.style.right.ToString();
                    observation.documentTop = root.style.top.ToString();
                    observation.documentBottom = root.style.bottom.ToString();
                    observation.researchPanelBounds = panel?.worldBound ?? default;
                    observation.workspaceBounds = viewport?.parent?.worldBound ?? default;
                    observation.viewportBounds = viewport?.worldBound ?? default;
                    observation.imageBounds = image?.worldBound ?? default;
                    observation.hasPanelTarget = document.panelSettings.targetTexture != null;
                    observation.hasExistingPlantTarget = target != null && target.IsCreated();
                    observation.width = target?.width ?? 0;
                    observation.height = target?.height ?? 0;
                    if (observation.displayedDat == 80 && observation.committedDat == 80 && observation.researchPanelVisible &&
                        observation.viewportVisible && observation.imageVisible && observation.hasExistingPlantTarget &&
                        !observation.hasPanelTarget && observation.viewportBounds.width > 0 && observation.viewportBounds.height > 0 &&
                        observation.imageBounds.width > 0 && observation.imageBounds.height > 0)
                    {
                        Require(observation.storedSha256 == "c5d75d24ae15394bf9718b0a2fa11c3193ed8801d20fa63ae0a06290c5fc5c91",
                            "Ordinary startup selected a different bundle from the shipped demonstration.");
                        var read = AsyncGPUReadback.Request(target, 0, TextureFormat.RGBA32);
                        while (!read.done && Time.realtimeSinceStartup < deadline) yield return null;
                        Require(read.done && !read.hasError, "Ordinary startup GPU readback failed.");
                        var pixels = read.GetData<Color32>();
                        Require(pixels.Length > 0, "Ordinary startup GPU readback returned no pixels.");
                        var corner = pixels[0];
                        int colored = 0;
                        for (int i = 0; i < pixels.Length; ++i)
                        {
                            var pixel = pixels[i];
                            if (Math.Abs(pixel.r - corner.r) + Math.Abs(pixel.g - corner.g) + Math.Abs(pixel.b - corner.b) > 30)
                                ++colored;
                        }
                        observation.nonBackgroundFraction = (double)colored / pixels.Length;
                        if (observation.nonBackgroundFraction > 0.01) yield break;
                    }
                    yield return null;
                }
                throw new InvalidOperationException("Ordinary automatic DAT 80 startup did not draw a nonblank existing plant target.");
            }
            finally { File.WriteAllText(path, JsonUtility.ToJson(observation, true)); }
        }

        sealed class Journey
        {
            readonly UIDocument _document;
            readonly string _output;
            readonly string _fixtures;
            readonly string _jobs;
            readonly string _ledger;
            readonly string _paths;

            public Journey(UIDocument document, string output, string fixtures)
            {
                _document = document;
                _output = output;
                _fixtures = fixtures;
                _jobs = Path.Combine(output, "research", "native-runs");
                _ledger = Path.Combine(output, "workflow-ui.tsv");
                _paths = Path.Combine(output, "workflow-paths.tsv");
                File.WriteAllText(_ledger, "phase\tstatus\tA\tB\tDAT\n");
                File.WriteAllText(_paths, "case\tbundle\n");
            }

            public ResearchPanel Viewer => Query<ResearchPanel>(_document.rootVisualElement, "research-panel");
            SliderInt Timeline => Get<SliderInt>("research-day");
            string A => Identity(0);
            string B => Identity(1);
            string Status => Get<Label>("research-status").text;
            Button Continue => Get<Button>("research-continue-native");
            Button CancelContinuation => Get<Button>("research-cancel-continuation");
            TextField Target => Get<TextField>("research-checkpoint-day");
            TextField RawPath => Get<TextField>("research-scenario-path");
            TextField RunTarget => Get<TextField>("research-scenario-day");
            Foldout Execution => Get<Foldout>("research-execution-settings");

            T Get<T>(string name) where T : VisualElement => Query<T>(Viewer, name);
            string Fixture(params string[] relative) => Path.Combine(new[] { _fixtures }.Concat(relative).ToArray());
            string[] Jobs() => Directory.Exists(_jobs) ? Directory.GetDirectories(_jobs).OrderBy(p => p).ToArray() : Array.Empty<string>();

            string Identity(int slot)
            {
                var run = Viewer.RunFor(slot);
                if (run == null) return "Empty";
                int dat = Math.Min(Timeline.value, run.Metadata.CommittedDay);
                return $"{SlotInput(slot)} | DAT {dat} {run.Days[dat].StateHash}";
            }

            string SlotInput(int slot)
            {
                var run = Viewer.RunFor(slot);
                return run == null ? "Empty" :
                    $"{Viewer.PathFor(slot)} | stored {run.Metadata.FileSha256} | decoded {run.Metadata.PayloadSha256}";
            }

            public void Record(string phase) => File.AppendAllText(_ledger,
                $"{Cell(phase)}\t{Cell(Status)}\t{Cell(A)}\t{Cell(B)}\t{Timeline.value}\n");

            void Artifact(string key, string path) => File.AppendAllText(_paths, $"{key}\t{path}\n");

            public void OpenResearch()
            {
                var viewer = _document.rootVisualElement.Q("research-panel");
                if (viewer == null || viewer.resolvedStyle.display != DisplayStyle.Flex)
                    Click(Query<Button>(_document.rootVisualElement, "open-research"));
            }

            IEnumerable Load(string slot, string path, string expectedRejection = null)
            {
                string a = A, b = B;
                int day = Timeline.value;
                var previous = Jobs();
                Get<Foldout>("research-import-settings").value = true;
                Get<TextField>("research-path-" + slot).value = path;
                Button load = ByText<Button>(Viewer, "Load run " + slot);
                Click(load);
                foreach (var frame in Until(() => load.enabledInHierarchy, "import " + path)) yield return frame;
                if (expectedRejection == null)
                    Require(string.IsNullOrEmpty(Status), "Unexpected import rejection: " + Status);
                else
                {
                    Require(Includes(Status, "load failed") && expectedRejection.Split('|').Any(part => Includes(Status, part)),
                        "Import outcome: " + Status);
                    Unchanged(a, b, previous, day);
                }
                Record("Load run " + slot + " | " + Path.GetFileName(path));
            }

            void SelectCheckpoint(string slot, int target)
            {
                Get<Foldout>("research-continuation-settings").value = true;
                Get<DropdownField>("research-checkpoint-slot").value = "Run " + slot;
                Target.value = target.ToString(System.Globalization.CultureInfo.InvariantCulture);
            }

            string NewBundle(string[] prior, string key)
            {
                string[] added = Jobs().Except(prior).ToArray();
                Require(added.Length == 1 && !added[0].EndsWith(".pending", StringComparison.Ordinal),
                    "Expected one new committed job and zero pending jobs for " + key);
                string path = Path.Combine(added[0], "run.csrun");
                Require(File.Exists(path) && File.Exists(Path.Combine(added[0], "receipt.json")) &&
                        File.Exists(Path.Combine(added[0], "COMMITTED")), "Incomplete job " + added[0]);
                Artifact(key, path);
                return path;
            }

            void Unchanged(string oldA, string oldB, string[] prior, int day)
            {
                Require(A == oldA && B == oldB && Timeline.value == day && Jobs().SequenceEqual(prior),
                    "Both views, the selected DAT and existing jobs must survive the operation.");
            }

            string Export(string button, string key)
            {
                var folder = Path.Combine(_output, "research");
                var before = Directory.Exists(folder) ? Directory.GetFiles(folder, "*.tsv") : Array.Empty<string>();
                ByText<Foldout>(Viewer, "Export this day").value = true;
                Click(ByText<Button>(Viewer, button));
                var added = Directory.GetFiles(folder, "*.tsv").Except(before).ToArray();
                Require(added.Length == 1, "Expected one displayed export for " + key);
                Artifact(key, added[0]);
                return added[0];
            }

            public IEnumerable Run()
            {
                foreach (var frame in Author()) yield return frame;
                foreach (var frame in Manage()) yield return frame;
                foreach (string family in new[] { "plant", "controlled" })
                {
                    foreach (var frame in Load("B", Fixture(family, "day2.csrun"))) yield return frame;
                    foreach (bool compressed in new[] { false, true })
                    {
                        string suffix = compressed ? ".csrun.gz" : ".csrun";
                        foreach (var frame in Load("A", Fixture(family, "day2" + suffix))) yield return frame;
                        string oldB = SlotInput(1);
                        var prior = Jobs();
                        SelectCheckpoint("A", 3);
                        Click(Continue);
                        foreach (var frame in Until(() => !CancelContinuation.enabledInHierarchy, "continuation " + family + suffix))
                            yield return frame;
                        string key = family + (compressed ? "-gzip" : "-raw");
                        NewBundle(prior, key);
                        Require(Timeline.value == 3 && SlotInput(1) == oldB, "Continuation did not open DAT 3 and preserve Run B.");
                        Record("research-continue-native | " + key);
                    }
                }
                foreach (var frame in Reject()) yield return frame;
                foreach (var frame in CancelPrepared()) yield return frame;
            }

            IEnumerable Author()
            {
                foreach (var frame in Load("B", Fixture("plant", "day2.csrun"))) yield return frame;
                string oldB = SlotInput(1);
                Execution.value = true;
                Click(Get<Button>("research-draft-new"));
                Get<DropdownField>("research-draft-dat").value = "1";
                string diskLine = Get<Label>("research-draft-preflight").text.Split('\n').SingleOrDefault(line =>
                    line.StartsWith("Staging disk free", StringComparison.Ordinal) && line.EndsWith(" GiB", StringComparison.Ordinal));
                Require(diskLine != null, "The authoring form did not measure free space for this Windows output path.");
                Record("draft preflight | " + diskLine);
                var beam = Get<TextField>("research-draft-interval-0-beam-0-par");
                Require(double.TryParse(beam.value, System.Globalization.NumberStyles.Float,
                    System.Globalization.CultureInfo.InvariantCulture, out double original) && original == 230,
                    "Expected the first beam to carry 230 µmol photons m⁻² s⁻¹.");
                beam.value = "143.5";
                Click(Get<Button>("research-draft-apply-forcing"));
                string saved = SaveDraft("acceptance-edited-forcing");
                Get<Foldout>("research-draft-reopen-settings").value = true;
                Get<DropdownField>("research-draft-saved-list").value = Path.GetFileName(Path.GetDirectoryName(saved));
                Click(Get<Button>("research-draft-reopen"));
                Get<DropdownField>("research-draft-dat").value = "1";
                Require(Get<TextField>("research-draft-interval-0-beam-0-par").value == "143.5", "Reopened beam value differs.");
                RunTarget.value = "1";
                var prior = Jobs();
                Click(Get<Button>("research-draft-run"));
                foreach (var frame in WaitRun("edited saved draft")) yield return frame;
                string bundle = NewBundle(prior, "edited-forcing");
                Require(Hash(Path.Combine(Path.GetDirectoryName(bundle), "scenario.json")) == Hash(saved) && SlotInput(1) == oldB,
                    "The draft did not run its saved bytes or changed Run B.");
                Artifact("edited-forcing-saved", saved);
                var view = Get<DropdownField>("research-view");
                view.value = "Compare A and B";
                Timeline.value = 1;
                Export("Save displayed DAT TSV", "edited-forcing-export");
                view.value = "Run A";
                Timeline.value = 1;
                Record("research-draft-new | edit 230 to 143.5 | save | reopen | run | compare | export");
                foreach (var frame in Capture("edited-draft", "research-draft-interval-0-beam-0-par")) yield return frame;

                string oldA = A, originalB = B, originalHash = Hash(saved);
                var originalBytes = File.ReadAllBytes(saved);
                prior = Jobs();
                File.AppendAllText(saved, "\n");
                try
                {
                    Click(Get<Button>("research-draft-run"));
                    foreach (var frame in WaitRun("saved draft mutation")) yield return frame;
                    Require(Includes(Status, "saved scenario changed"), "Saved-draft digest rejection: " + Status);
                    Unchanged(oldA, originalB, prior, 1);
                    Record("saved draft changed on disk | staging rejected | unchanged pair and jobs");
                }
                finally { File.WriteAllBytes(saved, originalBytes); }
                Require(Hash(saved) == originalHash, "Saved draft bytes were not restored after the adversarial test.");

                Get<Foldout>("research-controlled-settings").value = true;
                Get<DropdownField>("research-controlled-case").value = "CTRLPLANT-REF-D1S1";
                Get<DropdownField>("research-controlled-depth").value = "1";
                Click(Get<Button>("research-controlled-open"));
                Require(Viewer.Q<Button>("research-draft-apply-forcing") == null &&
                        Get<TextField>("research-draft-interval-0-beam-0-par").isReadOnly,
                    "Controlled forcing is unexpectedly editable.");
                Record("research-controlled-open | prescribed settings read-only");
            }

            string SaveDraft(string name)
            {
                var before = Directory.GetFiles(_output, "scenario.json", SearchOption.AllDirectories);
                Get<TextField>("research-draft-name").value = name;
                Click(Get<Button>("research-draft-save"));
                string[] after = Directory.GetFiles(_output, "scenario.json", SearchOption.AllDirectories).Except(before).ToArray();
                Require(after.Length == 1, "Expected one new draft file: " + Get<Label>("research-draft-saved").text);
                return after[0];
            }

            public IEnumerable Reopen(string saved)
            {
                Require(File.Exists(saved), "Pass the persisted draft from the earlier packaged process.");
                string lineage = Path.Combine(Path.GetDirectoryName(saved), "lineage.json");
                string scenarioBefore = Hash(saved), lineageBefore = Hash(lineage);
                Execution.value = true;
                RawPath.value = saved;
                Click(Get<Button>("research-draft-open"));
                Get<DropdownField>("research-draft-dat").value = "1";
                Get<Foldout>("research-draft-provenance").value = true;
                yield return null;
                Require(Get<TextField>("research-draft-interval-0-beam-0-par").value == "143.5" &&
                        Get<Button>("research-draft-run").enabledInHierarchy &&
                        Includes(Get<Label>("research-draft-saved").text, scenarioBefore.Replace("-", "")) &&
                        Get<Foldout>("research-draft-provenance").Query<Label>().ToList().Any(label =>
                            Includes(label.text, "Changed from 230 to 143.5.")) &&
                        Hash(saved) == scenarioBefore && Hash(lineage) == lineageBefore,
                    "Fresh player did not reopen the saved value, snapshot and lineage intact.");
                Record("restarted player reopened the same saved bytes and lineage | " + saved + " | " + scenarioBefore);
            }

            IEnumerable WaitRun(string detail)
            {
                foreach (var frame in Until(() => !Get<Button>("research-cancel-native").enabledInHierarchy, detail))
                    yield return frame;
            }

            IEnumerable Manage()
            {
                foreach (var frame in Load("A", Fixture("plant", "day2.csrun"))) yield return frame;
                Execution.value = true;
                RawPath.value = Fixture("management", "eligible.json");
                Click(Get<Button>("research-draft-open"));
                Get<DropdownField>("research-draft-dat").value = "1";
                Get<Foldout>("research-draft-event-settings").value = true;
                Require(Get<Label>("research-draft-event-0-eligibility").text.StartsWith("Eligible", StringComparison.Ordinal),
                    "The matching prefix did not report eligibility for the attached leaf.");
                Click(Get<Button>("research-draft-event-0-down"));
                Require(Get<TextField>("research-draft-event-0-id").value == "6", "The management reorder control did not move leaf 6 first.");
                Click(Get<Button>("research-draft-event-1-up"));
                Require(Get<TextField>("research-draft-event-0-id").value == "7", "The draft did not restore leaf 7 as the first event.");
                Click(Get<Button>("research-draft-apply-events"));
                SaveDraft("acceptance-eligible-management");
                var prior = Jobs();
                string oldB = SlotInput(1);
                RunTarget.value = "1";
                Click(Get<Button>("research-draft-run"));
                foreach (var frame in WaitRun("eligible opening management")) yield return frame;
                NewBundle(prior, "management");
                Require(SlotInput(1) == oldB, "Opening management changed Run B.");
                Export("Save displayed DAT TSV", "management-export");
                Export("Save organ and event TSV", "management-records");
                Record("attached leaves 7 then 6 | native execution | displayed records and daily export");

                Get<DropdownField>("research-draft-dat").value = "1";
                Get<TextField>("research-draft-interval-0-beam-0-par").value = "143.5";
                Click(Get<Button>("research-draft-apply-forcing"));
                Get<DropdownField>("research-draft-dat").value = "2";
                Require(Includes(Get<Label>("research-draft-prefix").text, "eligibility pending"),
                    "Editing earlier forcing did not invalidate the opening-DAT 2 prefix.");
                Click(Get<Button>("research-draft-discard"));
                Record("earlier forcing edit returned opening preview to pending");

                string oldA = A, oldDisplayedB = B;
                int day = Timeline.value;
                prior = Jobs();
                RawPath.value = Fixture("management", "ineligible.json");
                Click(Get<Button>("research-start-native"));
                foreach (var frame in WaitRun("native management rejection")) yield return frame;
                Require(Includes(Status, "invalid or duplicate removal target"), "Expected native management rejection: " + Status);
                Unchanged(oldA, oldDisplayedB, prior, day);
                Record("ineligible native event preserved both displayed runs");

                foreach (var frame in Load("A", Fixture("controlled", "day2.csrun"))) yield return frame;
                foreach (var frame in Load("B", Fixture("controlled", "day2.csrun.gz"))) yield return frame;
                Require(Includes(Get<Label>("research-draft-prefix").text, "eligibility pending"),
                    "A different native family supplied management preview eligibility.");
                Record("unrelated displayed runs returned opening preview to pending");
            }

            IEnumerable Reject()
            {
                foreach (var frame in Load("A", Fixture("plant", "day2.csrun"))) yield return frame;
                foreach (int target in new[] { 2, 1, 81 })
                {
                    string a = A, b = B;
                    int day = Timeline.value;
                    var prior = Jobs();
                    SelectCheckpoint("A", target);
                    Require(!Continue.enabledInHierarchy && Includes(Get<Label>("research-checkpoint-admission").text, "Enter a valid"),
                        "Invalid checkpoint target was not rejected by the form: " + target);
                    Unchanged(a, b, prior, day);
                    Record("checkpoint target rejected | " + target);
                }
                foreach (var (filename, diagnostic) in new[] { ("day2-tampered-trailer.csrun.gz", "gzip|compression|crc|corrupt"),
                             ("oversize-stored.csrun.gz", "512 MiB"), ("day2-unsupported-format.csrun", "format") })
                    foreach (var frame in Load("A", Fixture("plant", filename), expectedRejection: diagnostic)) yield return frame;
                foreach (var frame in Load("A", Fixture("plant", "day2-unsupported-build.csrun"))) yield return frame;
                foreach (var frame in RejectLoaded("unsupported build", "unexpected native research build", false)) yield return frame;
                foreach (var frame in Load("A", Fixture("plant", "day2-hidden-tamper.csrun"))) yield return frame;
                foreach (var frame in RejectLoaded("tampered stored record", "stored record differs from canonical W4 plant replay",
                             true, nativeFailure: true)) yield return frame;
                foreach (var frame in Load("A", Fixture("plant", "oversize-decoded.csrun.gz"))) yield return frame;
                foreach (var frame in RejectLoaded("decoded oversize", "continuation byte limits", false)) yield return frame;
                string changed = Path.Combine(_output, "changed-after-load.csrun");
                File.Copy(Fixture("plant", "day2.csrun"), changed);
                foreach (var frame in Load("A", changed)) yield return frame;
                File.AppendAllText(changed, "\n");
                foreach (var frame in RejectLoaded("source changed after display import", "source changed after import",
                             launches: true)) yield return frame;

                Execution.value = true;
                RawPath.value = Fixture("controlled", "invalid-forcing.json");
                RunTarget.value = "1";
                string oldA = A, oldB = B;
                int selected = Timeline.value;
                var jobs = Jobs();
                Click(Get<Button>("research-start-native"));
                foreach (var frame in WaitRun("pasted invalid controlled input")) yield return frame;
                Require(Includes(Status, "canonical controlled case"), "Expected the native canonical input gate: " + Status);
                Unchanged(oldA, oldB, jobs, selected);
                Record("invalid pasted controlled input reached native validation and preserved A/B");
            }

            IEnumerable RejectLoaded(string detail, string diagnostic, bool launches, bool nativeFailure = false)
            {
                string a = A, b = B;
                int day = Timeline.value;
                var prior = Jobs();
                SelectCheckpoint("A", 3);
                var admission = Get<Label>("research-checkpoint-admission");
                if (launches)
                {
                    Require(Continue.enabledInHierarchy, "The form never attempted the checkpoint integrity gate: " + detail);
                    Click(Continue);
                    foreach (var frame in Until(() => !CancelContinuation.enabledInHierarchy, detail)) yield return frame;
                    Require(Includes(Status, diagnostic) && (!nativeFailure || Includes(Status, "exited with code")),
                        "Wrong checkpoint integrity diagnostic: " + Status);
                }
                else Require(!Continue.enabledInHierarchy && Includes(admission.text, diagnostic),
                    "Wrong resource or build admission reason: " + admission.text);
                Unchanged(a, b, prior, day);
                Record("checkpoint rejected | " + detail + " | " + admission.text);
            }

            IEnumerable CancelPrepared()
            {
                foreach (var frame in Load("A", Fixture("plant", "day2.csrun"))) yield return frame;
                string a = A, b = B;
                int day = Timeline.value;
                var prior = Jobs();
                SelectCheckpoint("A", 3);
                Click(Continue);
                // Hold this frame until the worker has validated the result and written the
                // pending receipt, so the button beats the queued main-thread commit.
                var timer = System.Diagnostics.Stopwatch.StartNew();
                string pending = null;
                while (timer.Elapsed < TimeSpan.FromSeconds(30))
                {
                    pending = Jobs().SingleOrDefault(p => p.EndsWith(".pending", StringComparison.Ordinal) &&
                        File.Exists(Path.Combine(p, "receipt.json")) && File.Exists(Path.Combine(p, "run.csrun")) &&
                        !File.Exists(Path.Combine(p, "COMMITTED")));
                    if (pending != null) break;
                    Thread.Sleep(10);
                }
                Require(pending != null, "The continuation did not produce its prepared receipt before commit.");
                Click(CancelContinuation);
                foreach (var frame in Until(() => Jobs().SequenceEqual(prior) && !CancelContinuation.enabledInHierarchy,
                             "prepared continuation cancellation")) yield return frame;
                Unchanged(a, b, prior, day);
                Record("research-cancel-continuation | prepared receipt existed before cancellation");
            }

            public IEnumerable Fine(string checkpoint)
            {
                Require(File.Exists(checkpoint), "Fine continuation requires the retained checkpoint path.");
                foreach (var frame in Load("B", Fixture("controlled", "day2.csrun"))) yield return frame;
                string oldB = SlotInput(1);
                foreach (var frame in Load("A", checkpoint)) yield return frame;
                var jobs = Jobs();
                SelectCheckpoint("A", 80);
                string admission = Get<Label>("research-checkpoint-summary").text;
                Require(Includes(admission, "MiB free"), "The continuation form did not measure staging disk space.");
                Record("fine DAT 68 to 80 ready to begin | " + admission);
                Click(Continue);
                foreach (var frame in Until(() => !CancelContinuation.enabledInHierarchy, "retained fine continuation", 600))
                    yield return frame;
                NewBundle(jobs, "fine-gzip");
                Require(SlotInput(1) == oldB && Timeline.value == 80, "Fine continuation did not open DAT 80 and retain B.");
                foreach (int dat in new[] { 80, 28, 27 })
                {
                    Timeline.value = dat;
                    Export("Save displayed DAT TSV", "fine-dat" + dat);
                    Export("Save organ and event TSV", "fine-records-dat" + dat);
                    foreach (var frame in Capture("fine-dat" + dat)) yield return frame;
                    Record("fine reverse scrub and export | DAT " + dat);
                }
            }

            public IEnumerable Interrupt(string task)
            {
                foreach (var frame in Load("B", Fixture("controlled", "day2.csrun.gz"))) yield return frame;
                foreach (var frame in Load("A", Fixture("controlled", "day2.csrun"))) yield return frame;
                var previous = Jobs();
                SelectCheckpoint("A", 3);
                Click(Continue);
                foreach (var frame in Until(() => !CancelContinuation.enabledInHierarchy, "the prior committed continuation"))
                    yield return frame;
                string bundle = NewBundle(previous, "interrupt-prior");
                string receipt = Path.Combine(Path.GetDirectoryName(bundle), "receipt.json");
                string bundleHash = Hash(bundle), receiptHash = Hash(receipt);
                string a = A, b = B;
                int day = Timeline.value;
                var prior = Jobs();
                SelectCheckpoint("A", 80);
                File.WriteAllText(Path.Combine(_output, "workflow-interrupt-ready.txt"), receiptHash + Environment.NewLine);
                Click(Continue);
                Record("research-continue-native | awaiting owned active child");
                string handshake = Path.Combine(_output, "workflow-child-observed.txt");
                if (task == "close")
                {
                    foreach (var frame in Until(() => false, "the external WM_CLOSE of the Unity player", 90)) yield return frame;
                    yield break;
                }
                foreach (var frame in Until(() => File.Exists(handshake), "the external owned-child observation")) yield return frame;
                string action = task == "cancel" ? "research-cancel-continuation" : "close-research";
                Click(Get<Button>(action));
                foreach (var frame in Until(() => Jobs().SequenceEqual(prior) && !CancelContinuation.enabledInHierarchy,
                             "native cancellation cleanup")) yield return frame;
                if (task == "back") Click(Query<Button>(_document.rootVisualElement, "open-research"));
                Require(Includes(Status, "cancel"), "Missing cancellation status: " + Status);
                Unchanged(a, b, prior, day);
                Require(Hash(bundle) == bundleHash && Hash(receipt) == receiptHash, "An interruption changed the previous committed job.");
                Record(action + " | owned native child cancelled and prior views preserved");
            }

            IEnumerable Capture(string name, string focus = null)
            {
                var image = Get<Image>("research-plant-image");
                var panelSettings = _document.panelSettings;
                var previous = panelSettings.targetTexture;
                bool previousClear = panelSettings.clearColor;
                var target = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32);
                try
                {
                    target.Create();
                    panelSettings.clearColor = true;
                    panelSettings.targetTexture = target;
                    for (int i = 0; i < 8; ++i) yield return null;
                    if (focus != null)
                    {
                        var field = Get<VisualElement>(focus);
                        ExpandParents(field);
                        field.GetFirstAncestorOfType<ScrollView>()?.ScrollTo(field);
                        for (int i = 0; i < 4; ++i) yield return null;
                        Require(field.worldBound.width > 0 && field.worldBound.height > 0, "The edited input has no visible layout.");
                    }
                    Require(image.image is RenderTexture && image.worldBound.width > 0 && image.worldBound.height > 0,
                        "No offscreen plant camera image is visible for " + name);
                    SaveTarget(Path.Combine(_output, name + ".png"), target);
                    SaveTarget(Path.Combine(_output, name + "-plant.png"), (RenderTexture)image.image);
                    Record("hardware AsyncGPUReadback | " + name + " | " + SystemInfo.graphicsDeviceName);
                }
                finally
                {
                    panelSettings.targetTexture = previous;
                    panelSettings.clearColor = previousClear;
                    target.Release();
                    Object.Destroy(target);
                }
            }
        }

        static T Query<T>(VisualElement root, string name) where T : VisualElement =>
            root.Q<T>(name) ?? throw new InvalidOperationException($"Missing UI Toolkit control {name} ({typeof(T).Name}).");

        static T ByText<T>(VisualElement root, string text) where T : BindableElement
        {
            return root.Query<T>().ToList().Single(element => element switch
            {
                Button button => button.text == text,
                Foldout foldout => foldout.text == text,
                _ => false
            });
        }

        static void Click(Button button)
        {
            ExpandParents(button);
            Require(button.panel != null && button.enabledInHierarchy,
                "Cannot activate detached or disabled control " + button.name + " (" + button.text + ").");
            for (VisualElement element = button; element != null; element = element.parent)
                Require(element.visible && element.style.display.value != DisplayStyle.None,
                    "Cannot activate hidden control " + button.name + " in " + element.name);
            if (button.worldBound.width > 0 && button.worldBound.height > 0)
                button.GetFirstAncestorOfType<ScrollView>()?.ScrollTo(button);
            using var evt = NavigationSubmitEvent.GetPooled();
            evt.target = button;
            button.SendEvent(evt);
            Debug.Log("[ResearchWorkflow] Activated " + button.name + " | " + button.text);
        }

        static void ExpandParents(VisualElement control)
        {
            for (VisualElement element = control.parent; element != null; element = element.parent)
                if (element is Foldout foldout) foldout.value = true;
        }

        static IEnumerable Until(Func<bool> ready, string condition, float seconds = 90)
        {
            float deadline = Time.realtimeSinceStartup + seconds;
            while (!ready() && Time.realtimeSinceStartup < deadline) yield return null;
            Require(ready(), "Timed out waiting for " + condition);
        }

        static void SaveTarget(string path, RenderTexture target)
        {
            var read = AsyncGPUReadback.Request(target, 0, TextureFormat.RGBA32);
            read.WaitForCompletion();
            Require(!read.hasError, "GPU readback failed for " + path);
            var pixels = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
            try
            {
                pixels.LoadRawTextureData(read.GetData<byte>());
                pixels.Apply(false);
                File.WriteAllBytes(path, ImageConversion.EncodeToPNG(pixels));
            }
            finally { Object.Destroy(pixels); }
        }

        static string Hash(string path)
        {
            using var file = File.OpenRead(path);
            using var digest = SHA256.Create();
            return BitConverter.ToString(digest.ComputeHash(file));
        }

        static string Cell(string text) => (text ?? "").Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ');
        static bool Includes(string value, string text) => value?.IndexOf(text, StringComparison.OrdinalIgnoreCase) >= 0;
        static void Require(bool condition, string detail)
        {
            if (!condition) throw new InvalidOperationException(detail);
        }
    }
}
