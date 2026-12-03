using System;
using System.Collections;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using CropSim.Runtime;
using UnityEngine;
using UnityEngine.UIElements;
using Debug = UnityEngine.Debug;

namespace CropSim.Editor
{
    public static partial class ResearchVisualAcceptance
    {
        static IEnumerable ExerciseExecution(string output, string fixtures, UIDocument document, PanelSettings settings)
        {
            using var surface = new Surface(new Vector2Int(1280, 720));
            settings.targetTexture = surface.Texture;
            document.panelSettings = settings;
            var root = document.rootVisualElement;
            var viewer = root.Q("research-panel");
            var viewport = viewer.Q("research-viewport");
            var execution = viewer.Q<Foldout>("research-execution-settings");
            var run = execution.Q<Button>("research-start-native");
            var cancel = execution.Q<Button>("research-cancel-native");
            var imports = viewer.Q<Foldout>("research-import-settings");
            var pathA = viewer.Q<TextField>("research-path-A");
            var loadA = viewer.Query<Button>().ToList().Single(button => button.text == "Load run A");
            var status = viewer.Q<Label>("research-status");
            var timeline = viewer.Q<SliderInt>("research-day");
            var view = viewer.Q<DropdownField>("research-view");
            var summaryA = viewer.Q<Label>("research-summary-A");
            var summaryB = viewer.Q<Label>("research-summary-B");
            var jobs = Path.Combine(SimulationController.Arg("-output"), "research", "native-runs");
            var ledger = Path.Combine(output, "execution-ui.txt");

            void Record(string phase)
            {
                var line = phase + " | " + status.text + " | A " + summaryA.text.Replace('\n', ' ')
                           + " | B " + summaryB.text.Replace('\n', ' ') + " | selected DAT " + timeline.value;
                File.AppendAllText(ledger, line + Environment.NewLine);
                Debug.Log("[ResearchExecutionAcceptance] " + line);
            }

            string[] JobDirectories() => Directory.Exists(jobs) ? Directory.GetDirectories(jobs) : Array.Empty<string>();

            void Start(string fixture)
            {
                execution.value = true;
                execution.Q<TextField>("research-scenario-path").value = fixture;
                execution.Q<TextField>("research-scenario-day").value = "1";
                Require(run.enabledInHierarchy, "The native run button is unavailable.");
                Submit(run);
                Require(!run.enabledInHierarchy && cancel.enabledInHierarchy, "The run did not enter its cancellable state.");
            }

            string baselineB = summaryB.text;
            Require(baselineB.Contains("LOD-D1S1"), "Run B was not loaded before execution.");
            view.value = "Run A";
            timeline.value = 0;
            execution.value = true;
            foreach (var frame in Settle()) yield return frame;
            Save(output, "execution-form", surface.Texture, root, viewer, viewport, viewer.Q<Image>("research-plant-image"));

            string scenario = Path.Combine(fixtures, "controlled-valid.json");
            Start(scenario);
            Require(JobDirectories().All(path => path.EndsWith(".pending", StringComparison.Ordinal)),
                "A run became visible before the UI could publish a validated result.");
            foreach (var frame in Until(() => run.enabledInHierarchy, "first native run")) yield return frame;
            Require(status.text.Contains("committed DAT 1 of 80") && status.text.Contains("Saved") &&
                    summaryA.text.Contains("Subdivision depth 4") && summaryB.text == baselineB,
                "The native run did not open as A while retaining B. " + status.text);
            string previousA = summaryA.text;
            var previous = JobDirectories();
            Require(previous.Length == 1 && !previous[0].EndsWith(".pending", StringComparison.Ordinal),
                "Expected one atomically published result.");
            string bundle = Path.Combine(previous[0], "run.csrun");
            string bundleHash = Digest(bundle);
            Require(File.ReadAllBytes(Path.Combine(previous[0], "scenario.json")).SequenceEqual(File.ReadAllBytes(scenario)),
                "Published scenario bytes changed.");
            Require(timeline.highValue == 1 && timeline.value == 1, "The execution did not select the committed DAT 1.");
            timeline.value = 0;
            Submit(viewer.Q<Button>("research-play"));
            foreach (var frame in Until(() => timeline.value == 1, "native result playback")) yield return frame;
            foreach (var frame in Settle()) yield return frame;
            Save(output, "execution-dat1", surface.Texture, root, viewer, viewport, viewer.Q<Image>("research-plant-image"));
            Record("published native run and played to DAT 1");

            void RequirePrevious()
            {
                Require(previousA == summaryA.text && baselineB == summaryB.text && timeline.value == 1 &&
                        JobDirectories().SequenceEqual(previous) && Digest(bundle) == bundleHash,
                    "A failed operation changed the displayed pair or previously committed files.");
            }

            Start(Path.Combine(fixtures, "invalid-native-forcing.json"));
            foreach (var frame in Until(() => run.enabledInHierarchy, "native rejection")) yield return frame;
            Require(status.text.Contains("exited with code"), "Invalid forcing did not reach native validation. " + status.text);
            RequirePrevious();
            Record("native failure preserved A/B");

            string partial = Path.Combine(output, "zero-byte.csrun");
            File.WriteAllBytes(partial, Array.Empty<byte>());
            foreach (string candidate in new[] { partial, Path.Combine(fixtures, "fine-escaped-duplicate.gz") })
            {
                imports.value = true;
                pathA.value = candidate;
                Submit(loadA);
                foreach (var frame in Until(() => loadA.enabledInHierarchy, "failed bundle import")) yield return frame;
                Require(status.text.Contains("load failed") &&
                        (candidate == partial || status.text.Contains("Duplicate", StringComparison.OrdinalIgnoreCase)),
                    "The invalid input did not fail as expected. " + status.text);
                RequirePrevious();
                Record("rejected " + Path.GetFileName(candidate) + " and preserved A/B");
            }
            imports.value = false;

            Start(scenario);
            // Hold the main thread through worker preparation so cancellation is ordered before the
            // queued UI continuation, after the native exit and complete validated output.
            string ready = WaitForPreparedJob(JobDirectories);
            Require(File.Exists(Path.Combine(ready, "run.csrun")) &&
                    JobDirectories().Where(path => path != ready).SequenceEqual(previous),
                "The prepared candidate was published early.");
            Submit(cancel);
            foreach (var frame in Until(() => run.enabledInHierarchy, "late cancellation")) yield return frame;
            Require(status.text.Contains("cancelled", StringComparison.OrdinalIgnoreCase), "Missing cancellation outcome. " + status.text);
            RequirePrevious();
            Record("late cancellation after complete prepared receipt preserved A/B");

            foreach (var frame in Settle()) yield return frame;
            Save(output, "execution-cancelled", surface.Texture, root, viewer, viewport, viewer.Q<Image>("research-plant-image"));

            Start(scenario);
            WaitForPreparedJob(JobDirectories);
            Submit(viewer.Q<Button>("close-research"));
            foreach (var frame in Until(() => JobDirectories().SequenceEqual(previous), "navigation cancellation"))
                yield return frame;
            Submit(root.Q<Button>("open-research"));
            foreach (var frame in Until(() => run.enabledInHierarchy, "Research to reopen")) yield return frame;
            Require(status.text.Contains("cancelled", StringComparison.OrdinalIgnoreCase),
                "Leaving Research did not cancel its prepared run. " + status.text);
            RequirePrevious();
            Record("leaving Research cancelled the prepared request and preserved A/B");

            imports.value = true;
            pathA.value = bundle;
            Submit(loadA);
            foreach (var frame in Until(() => loadA.enabledInHierarchy, "reopen committed bundle")) yield return frame;
            Require(string.IsNullOrEmpty(status.text), "The saved native bundle could not be reopened. " + status.text);
            RequirePrevious();
            Record("reopened committed bundle through manual import");
            settings.targetTexture = null;
        }

        static string WaitForPreparedJob(Func<string[]> directories)
        {
            var timer = Stopwatch.StartNew();
            while (timer.Elapsed < TimeSpan.FromSeconds(30))
            {
                var pending = directories().SingleOrDefault(path => path.EndsWith(".pending", StringComparison.Ordinal));
                if (pending != null && File.Exists(Path.Combine(pending, "receipt.json"))) return pending;
                Thread.Sleep(10);
            }
            throw new InvalidOperationException("No fully validated native output before the cancellation deadline.");
        }

        static IEnumerable Until(Func<bool> ready, string condition)
        {
            float deadline = Time.realtimeSinceStartup + 90;
            while (!ready() && Time.realtimeSinceStartup < deadline) yield return null;
            Require(ready(), "Timed out waiting for " + condition);
        }

        static IEnumerable Settle()
        {
            float deadline = Time.realtimeSinceStartup + 0.3f;
            while (Time.realtimeSinceStartup < deadline) yield return null;
        }

        static string Digest(string path)
        {
            using var file = File.OpenRead(path);
            using var sha = SHA256.Create();
            return BitConverter.ToString(sha.ComputeHash(file));
        }
    }
}
