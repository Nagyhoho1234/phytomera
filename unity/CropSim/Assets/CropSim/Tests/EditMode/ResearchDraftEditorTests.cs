using System;
using System.IO;
using System.Linq;
using CropSim.Core;
using CropSim.Native;
using CropSim.Runtime;
using Newtonsoft.Json.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;

namespace CropSim.Tests
{
    public sealed class ResearchDraftEditorTests
    {
        const string Beam = "research-draft-interval-0-beam-0-par";
        string _output;
        EditorWindow _window;

        [SetUp]
        public void SetUp()
        {
            _output = Path.Combine(Path.GetTempPath(), "cropsim-draft-ui-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(_output);
            _window = ScriptableObject.CreateInstance<EditorWindow>();
            _window.Show();
        }

        [TearDown]
        public void TearDown()
        {
            if (_window != null) _window.Close();
            if (Directory.Exists(_output)) Directory.Delete(_output, true);
        }

        [Test]
        public void OfflineDraftShowsFieldErrorAndReopensTheSavedRange()
        {
            var panel = Mount();
            Assert.That(panel.Q<Button>("research-start-native").enabledSelf, Is.False);
            Submit(panel, "research-draft-new");
            Assert.That(panel.Q<TextField>(Beam).value, Is.EqualTo("230"));
            panel.Q<TextField>(Beam).value = "-1";
            Submit(panel, "research-draft-apply-forcing");
            Assert.That(panel.Q<Label>("research-draft-forcing-error").text, Does.Contain("DAT 1")
                .And.Contain("intervals/0/beams/0/normal_par_umol_photons_m2_s"));
            Assert.That(panel.Q<TextField>(Beam).value, Is.EqualTo("-1"));

            panel.Q<TextField>(Beam).value = "143.5";
            panel.Q<TextField>("research-draft-last-dat").value = "2";
            Submit(panel, "research-draft-apply-forcing");
            panel.Q<TextField>("research-draft-name").value = "beam edit";
            Submit(panel, "research-draft-save");
            string path = panel.Q<TextField>("research-scenario-path").value;
            var saved = ResearchScenarioDraft.Open(path);
            Assert.That(saved.ReadDay(1).Intervals[0].Beams[0].NormalPar, Is.EqualTo(143.5));
            Assert.That(saved.ReadDay(2).Intervals[0].Beams[0].NormalPar, Is.EqualTo(143.5));
            Assert.That(saved.ReadDay(3).Intervals[0].Beams[0].NormalPar, Is.EqualTo(230));
            Assert.That(panel.Q<Label>("research-draft-saved").text, Does.Contain(saved.Saved.Sha256));

            panel = Mount();
            panel.Q<Foldout>("research-draft-reopen-settings").value = true;
            Submit(panel, "research-draft-reopen");
            Assert.That(panel.Q<TextField>(Beam).value, Is.EqualTo("143.5"));
            Assert.That(panel.Q<TextField>("research-scenario-path").value, Is.EqualTo(path));
        }

        [Test]
        public void ManagementPreservesOrderAndUnsignedOrganIdsWithPendingEligibility()
        {
            string fixture = Path.Combine(NativePaths.RepoRoot, "tests", "data", "single_plant", "research",
                "ctrlplant-ref-d1s1-dat1.csrun.gz");
            var wrongRun = ResearchRunImporter.Load(fixture);
            var panel = Mount(() => new[] { wrongRun });
            Submit(panel, "research-draft-new");
            panel.Q<Foldout>("research-draft-event-settings").value = true;
            Submit(panel, "research-draft-add-event");
            panel.Q<TextField>("research-draft-event-0-id").value = "3";
            Submit(panel, "research-draft-add-event");
            panel.Q<DropdownField>("research-draft-event-1-kind").value = "thin_fruit";
            panel.Q<TextField>("research-draft-event-1-id").value = "4294967296";
            Submit(panel, "research-draft-apply-events");
            Assert.That(panel.Q<Label>("research-draft-management-error").text, Does.Contain("events/1/organ_id"));
            panel.Q<TextField>("research-draft-event-1-id").value = "4294967295";
            Submit(panel, "research-draft-event-1-up");
            Assert.That(panel.Q<Label>("research-draft-event-0-eligibility").text, Does.Contain("pending"));
            Assert.That(panel.Q<DropdownField>("research-draft-event-0-candidates").enabledSelf, Is.False);
            Submit(panel, "research-draft-apply-events");
            panel.Q<TextField>("research-draft-name").value = "ordered management";
            Submit(panel, "research-draft-save");
            var saved = ResearchScenarioDraft.Open(panel.Q<TextField>("research-scenario-path").value);
            Assert.That(saved.ReadDay(1).Events.Select(item => item.OrganId), Is.EqualTo(new long[] { uint.MaxValue, 3 }));
            Assert.That(saved.ReadDay(1).Events.Select(item => item.Kind), Is.EqualTo(new[] { "thin_fruit", "prune_leaf" }));
        }

        [Test]
        public void RemovingOneOfTwoParallelBeamsPreservesTheSurvivingBeamsProvenance()
        {
            string template = Path.Combine(NativePaths.RepoRoot, "examples", "research", "w4_plant_v1.json");
            var scenario = JObject.Parse(File.ReadAllText(template));
            const string normalPar = "normal_par_umol_photons_m2_s";
            var beams = (JArray)scenario["days"][0]["intervals"][0]["beams"];
            var second = (JObject)beams[0].DeepClone();
            second[normalPar] = 300.0;
            beams.Add(second);
            for (int i = 0; i < 2; i++)
                scenario["provenance"]["/days/0/intervals/0/beams/" + i + "/toward_light/2"] = new JObject
                {
                    ["origin"] = i == 0 ? "Source A" : "Source B",
                    ["confidence"] = "M",
                    ["units"] = "dimensionless",
                    ["description"] = "Measured direction component."
                };
            string source = Path.Combine(_output, "parallel-beams.json");
            File.WriteAllText(source, scenario.ToString());
            var panel = Mount();
            panel.Q<TextField>("research-scenario-path").value = "\"" + source + "\"";
            Submit(panel, "research-draft-open");
            Submit(panel, "research-draft-interval-0-beam-0-remove");
            Assert.That(panel.Q<TextField>(Beam).value, Is.EqualTo("300"));
            panel.Q<TextField>(Beam).value = "143.5";
            Submit(panel, "research-draft-apply-forcing");
            panel.Q<TextField>("research-draft-name").value = "surviving beam";
            Submit(panel, "research-draft-save");
            var reopened = ResearchScenarioDraft.Open(panel.Q<TextField>("research-scenario-path").value);
            Assert.That(reopened.ReadDay(1).Intervals[0].Beams.Count, Is.EqualTo(1));
            const string pointer = "/days/0/intervals/0/beams/0/";
            Assert.That(reopened.ProvenanceAt(pointer + "toward_light/2").Origin, Is.EqualTo("Source B"));
            Assert.That(reopened.ProvenanceAt(pointer + normalPar).Description, Does.Contain("300").And.Contain("143.5"));
        }

        [Test]
        public void AuthoredLaunchUsesTheSavedPathAndDigest()
        {
            string fakeRuntime = Path.Combine(_output, "test-runtime");
            Directory.CreateDirectory(fakeRuntime);
            File.WriteAllBytes(Path.Combine(fakeRuntime, ResearchExecutionRuntime.ExecutableName), Array.Empty<byte>());
            File.WriteAllBytes(Path.Combine(fakeRuntime, ResearchExecutionRuntime.LibraryName), Array.Empty<byte>());
            (string path, string day, string hash) launched = default;
            var panel = Mount(runtime: fakeRuntime, launch: (path, day, hash) => launched = (path, day, hash));
            Submit(panel, "research-draft-new");
            Assert.That(panel.Q<Button>("research-draft-run").enabledSelf, Is.False);
            panel.Q<TextField>("research-draft-name").value = "launch snapshot";
            Submit(panel, "research-draft-save");
            string savedPath = panel.Q<TextField>("research-scenario-path").value;
            var opened = ResearchScenarioDraft.Open(savedPath);
            panel.Q<TextField>("research-scenario-path").value = "different.json";
            panel.Q<TextField>("research-scenario-day").value = "0";
            Submit(panel, "research-draft-run");

            Assert.That(launched.path, Is.EqualTo(savedPath));
            Assert.That(launched.day, Is.EqualTo("0"));
            Assert.That(launched.hash, Is.EqualTo(opened.Saved.Sha256));

            launched = default;
            panel.Q<TextField>("research-scenario-path").value = "  \"" + savedPath + "\"  ";
            Submit(panel, "research-start-native");
            Assert.That(launched.path, Is.EqualTo(savedPath));
            Assert.That(launched.hash, Is.EqualTo(opened.Saved.Sha256));
        }

        ResearchExecutionPanel Mount(Func<ResearchRun[]> committed = null, string runtime = null,
            Action<string, string, string> launch = null)
        {
            var panel = new ResearchExecutionPanel((_, _) => Assert.Fail("Unexpected file launch."),
                () => { }, runtime, _output, () => committed?.Invoke(), launch) { value = true };
            _window.rootVisualElement.Clear();
            _window.rootVisualElement.Add(panel);
            return panel;
        }

        static void Submit(VisualElement panel, string control)
        {
            var button = panel.Q<Button>(control);
            Assert.That(button, Is.Not.Null, control);
            Assert.That(button.enabledInHierarchy, Is.True, control);
            using var submit = NavigationSubmitEvent.GetPooled();
            submit.target = button;
            button.SendEvent(submit);
        }
    }
}
