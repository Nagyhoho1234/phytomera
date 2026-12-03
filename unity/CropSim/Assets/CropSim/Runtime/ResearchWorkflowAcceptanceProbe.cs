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
                SimulationController.Arg("-researchWorkflowFixtures"), SimulationController.Arg("-researchWorkflowFineCheckpoint"));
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
            bool requireBundledStartup = true)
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
                "cancel" or "back" or "close" => ui.Interrupt(task),
                _ => throw new ArgumentException($"Unknown Research workflow acceptance case: {task}")
            };
            foreach (var frame in journey) yield return frame;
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

            public VisualElement Viewer => Query<VisualElement>(_document.rootVisualElement, "research-panel");
            SliderInt Timeline => Get<SliderInt>("research-day");
            string A => Get<Label>("research-summary-A").text;
            string B => Get<Label>("research-summary-B").text;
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

            public void Record(string phase) => File.AppendAllText(_ledger,
                $"{Cell(phase)}\t{Cell(Status)}\t{Cell(A)}\t{Cell(B)}\t{Timeline.value}\n");

            void Artifact(string key, string path) => File.AppendAllText(_paths, $"{key}\t{path}\n");

            public void OpenResearch()
            {
                var viewer = _document.rootVisualElement.Q("research-panel");
                if (viewer == null || viewer.resolvedStyle.display != DisplayStyle.Flex)
                    Click(Query<Button>(_document.rootVisualElement, "open-research"));
            }

            IEnumerable Load(string slot, string path, bool succeed = true)
            {
                string a = A, b = B;
                int day = Timeline.value;
                var previous = Jobs();
                Get<Foldout>("research-import-settings").value = true;
                Get<TextField>("research-path-" + slot).value = path;
                Button load = ByText<Button>(Viewer, "Load run " + slot);
                Click(load);
                foreach (var frame in Until(() => load.enabledInHierarchy, "import " + path)) yield return frame;
                Require(succeed ? string.IsNullOrEmpty(Status) : Includes(Status, "load failed"), "Import outcome: " + Status);
                if (!succeed) Unchanged(a, b, previous, day);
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
                Require(File.Exists(path) && File.Exists(Path.Combine(added[0], "receipt.json")), "Incomplete job " + added[0]);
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
                        string oldB = B;
                        var prior = Jobs();
                        SelectCheckpoint("A", 3);
                        Click(Continue);
                        foreach (var frame in Until(() => !CancelContinuation.enabledInHierarchy, "continuation " + family + suffix))
                            yield return frame;
                        string key = family + (compressed ? "-gzip" : "-raw");
                        NewBundle(prior, key);
                        Require(Timeline.value == 3 && B == oldB, "Continuation did not open DAT 3 and preserve Run B.");
                        Record("research-continue-native | " + key);
                    }
                }
                foreach (var frame in Reject()) yield return frame;
                foreach (var frame in CancelPrepared()) yield return frame;
            }

            IEnumerable Author()
            {
                foreach (var frame in Load("B", Fixture("plant", "day2.csrun"))) yield return frame;
                string oldB = B;
                Execution.value = true;
                Click(Get<Button>("research-draft-new"));
                Get<DropdownField>("research-draft-dat").value = "1";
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
                Require(Hash(Path.Combine(Path.GetDirectoryName(bundle), "scenario.json")) == Hash(saved) && B == oldB,
                    "The draft did not run its saved bytes or changed Run B.");
                Artifact("edited-forcing-saved", saved);
                var view = Get<DropdownField>("research-view");
                view.value = "Compare A and B";
                Timeline.value = 1;
                Export("Save displayed DAT TSV", "edited-forcing-export");
                view.value = "Run A";
                Timeline.value = 1;
                Record("research-draft-new | edit 230 to 143.5 | save | reopen | run | compare | export");
                foreach (var frame in Capture("edited-draft")) yield return frame;

                string oldA = A, originalHash = Hash(saved);
                var originalBytes = File.ReadAllBytes(saved);
                prior = Jobs();
                File.AppendAllText(saved, "\n");
                try
                {
                    Click(Get<Button>("research-draft-run"));
                    foreach (var frame in WaitRun("saved draft mutation")) yield return frame;
                    Require(Includes(Status, "saved scenario changed"), "Saved-draft digest rejection: " + Status);
                    Unchanged(oldA, oldB, prior, 1);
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
                string oldB = B;
                RunTarget.value = "1";
                Click(Get<Button>("research-draft-run"));
                foreach (var frame in WaitRun("eligible opening management")) yield return frame;
                NewBundle(prior, "management");
                Require(B == oldB, "Opening management changed Run B.");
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

                string oldA = A;
                int day = Timeline.value;
                prior = Jobs();
                RawPath.value = Fixture("management", "ineligible.json");
                Click(Get<Button>("research-start-native"));
                foreach (var frame in WaitRun("native management rejection")) yield return frame;
                Require(Includes(Status, "invalid or duplicate removal target"), "Expected native management rejection: " + Status);
                Unchanged(oldA, oldB, prior, day);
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
                foreach (string filename in new[] { "day2-tampered-trailer.csrun.gz", "oversize-stored.csrun.gz" })
                    foreach (var frame in Load("A", Fixture("plant", filename), succeed: false)) yield return frame;
                foreach (string filename in new[] { "day2-unsupported-build.csrun", "day2-hidden-tamper.csrun", "oversize-decoded.csrun.gz" })
                {
                    foreach (var frame in Load("A", Fixture("plant", filename))) yield return frame;
                    foreach (var frame in RejectLoaded(filename)) yield return frame;
                }
                string changed = Path.Combine(_output, "changed-after-load.csrun");
                File.Copy(Fixture("plant", "day2.csrun"), changed);
                foreach (var frame in Load("A", changed)) yield return frame;
                File.AppendAllText(changed, "\n");
                foreach (var frame in RejectLoaded("source changed after display import")) yield return frame;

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

            IEnumerable RejectLoaded(string detail)
            {
                string a = A, b = B;
                int day = Timeline.value;
                var prior = Jobs();
                SelectCheckpoint("A", 3);
                if (Continue.enabledInHierarchy) Click(Continue);
                foreach (var frame in Until(() => !CancelContinuation.enabledInHierarchy, detail)) yield return frame;
                Unchanged(a, b, prior, day);
                Record("checkpoint rejected | " + detail + " | " + Get<Label>("research-checkpoint-admission").text);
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
                        File.Exists(Path.Combine(p, "receipt.json")) && File.Exists(Path.Combine(p, "run.csrun")));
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
                string oldB = B;
                foreach (var frame in Load("A", checkpoint)) yield return frame;
                var jobs = Jobs();
                SelectCheckpoint("A", 80);
                Record("fine DAT 68 to 80 ready to begin");
                Click(Continue);
                foreach (var frame in Until(() => !CancelContinuation.enabledInHierarchy, "retained fine continuation", 600))
                    yield return frame;
                NewBundle(jobs, "fine-gzip");
                Require(B == oldB && Timeline.value == 80, "Fine continuation did not open DAT 80 and retain B.");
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

            IEnumerable Capture(string name)
            {
                var image = Get<Image>("research-plant-image");
                var panelSettings = _document.panelSettings;
                var previous = panelSettings.targetTexture;
                var target = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32);
                try
                {
                    target.Create();
                    panelSettings.targetTexture = target;
                    for (int i = 0; i < 8; ++i) yield return null;
                    Require(image.image is RenderTexture && image.worldBound.width > 0 && image.worldBound.height > 0,
                        "No offscreen plant camera image is visible for " + name);
                    SaveTarget(Path.Combine(_output, name + ".png"), target);
                    SaveTarget(Path.Combine(_output, name + "-plant.png"), (RenderTexture)image.image);
                    Record("hardware AsyncGPUReadback | " + name + " | " + SystemInfo.graphicsDeviceName);
                }
                finally
                {
                    panelSettings.targetTexture = previous;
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
            Require(button.enabledInHierarchy, "Cannot activate disabled control " + button.name + " (" + button.text + ").");
            using var evt = NavigationSubmitEvent.GetPooled();
            evt.target = button;
            button.SendEvent(evt);
            Debug.Log("[ResearchWorkflow] Activated " + button.name + " | " + button.text);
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
