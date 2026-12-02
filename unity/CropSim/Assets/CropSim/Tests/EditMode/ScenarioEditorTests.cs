using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using CropSim.Core;
using CropSim.Native;
using CropSim.Runtime;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;

namespace CropSim.Tests
{
    public class ScenarioEditorTests
    {
        static string Fixture(string name) => Path.Combine(NativePaths.RepoRoot, "tests", "data", "single_plant", "contracts", name + ".json");
        static string TempFile() => Path.Combine(NativePaths.ProjectRoot, "Temp", "scenario-" + Guid.NewGuid().ToString("N") + ".json");

        [TestCase("rx958-reduced-weather")]
        [TestCase("potato-botanical-temperature")]
        [TestCase("tomato-fractal-mixed")]
        public void EditorFilesResolveToTheFrozenNativeFixture(string name)
        {
            string originalPath = Fixture(name);
            string saved = TempFile();
            try
            {
                var original = JObject.Parse(File.ReadAllText(originalPath));
                original["template"] = Path.GetFullPath(Path.Combine(Path.GetDirectoryName(originalPath), original.Value<string>("template")));
                ScenarioModel.LoadFile(originalPath).SaveFile(saved);
                var request = ScenarioModel.LoadFile(saved).PrepareRun(3);
                using (var core = NativeCore.Load(NativePaths.ResolveDll()))
                using (var context = core.CreateContext())
                using (var untouched = new SimulationSession(core, context, original.ToString(Formatting.None)))
                using (var roundTrip = new SimulationSession(core, context, request.InputJson))
                {
                    using (var job = untouched.RunToAsync(3)) job.Complete();
                    using (var job = roundTrip.RunToAsync(request.RequestedDay.Value)) job.Complete();
                    Assert.AreEqual(3, roundTrip.CurrentDay);
                    var resolved = JObject.Parse(roundTrip.Diagnostics())["resolved_inputs"];
                    var expected = JObject.Parse(File.ReadAllText(Fixture("expected-resolved")))[name];
                    AssertSubset(expected, resolved, name);
                    Assert.IsTrue(JToken.DeepEquals(JObject.Parse(untouched.Diagnostics())["resolved_inputs"], resolved));
                    for (int day = 0; day <= 3; day++) Assert.AreEqual(untouched.StateHash(day), roundTrip.StateHash(day));
                }
            }
            finally { File.Delete(saved); }
        }

        [Test]
        public void NativeCoverageRefusalLeavesCompletedRunAndDayZeroIntact()
        {
            var draft = ScenarioModel.LoadFile(Fixture("potato-botanical-temperature"));
            var request = draft.PrepareRun(3);
            using (var core = NativeCore.Load(NativePaths.ResolveDll()))
            using (var context = core.CreateContext())
            using (var committed = new SimulationSession(core, context, request.InputJson))
            {
                using (var job = committed.RunToAsync(request.RequestedDay.Value)) job.Complete();
                string hash = committed.StateHash(3);
                draft.SetSeed("0");
                using (var proposed = new SimulationSession(core, context, draft.PrepareRun().InputJson))
                {
                    string start = proposed.StateHash(0);
                    using (var job = proposed.RunToAsync(0)) job.Complete();
                    var refusal = Assert.Throws<InvalidOperationException>(() =>
                    {
                        using (var job = proposed.RunUntilEndAsync()) job.Complete();
                    });
                    StringAssert.Contains("forcing covers through day 3", refusal.Message);
                    Assert.AreEqual(0, proposed.CurrentDay);
                    Assert.AreEqual(start, proposed.StateHash(0));
                }
                Assert.AreEqual(3, committed.CurrentDay);
                Assert.AreEqual(hash, committed.StateHash(3));
            }
        }

        [Test]
        public void EditedEmbeddedWeatherGetsNewNativeHashAndCanReplay()
        {
            string bundle = TempFile();
            string editedBundle = TempFile();
            try
            {
                var draft = ScenarioModel.LoadFile(Fixture("rx958-reduced-weather"));
                using (var core = NativeCore.Load(NativePaths.ResolveDll()))
                using (var context = core.CreateContext())
                {
                    using (var initial = new SimulationSession(core, context, draft.PrepareRun().InputJson))
                    {
                        using (var job = initial.RunUntilEndAsync()) job.Complete();
                        initial.SaveBundle(bundle);
                    }
                    var old = JObject.Parse(File.ReadAllText(bundle))["run_spec"];
                    var embedded = ScenarioModel.Parse(old.ToString(Formatting.None));
                    embedded.SetScheduleText(embedded.ScheduleText());
                    Assert.IsTrue(embedded.ToJson().Contains("weather_hash"));
                    embedded.SetScheduleText(embedded.ScheduleText().Replace("2\t20\t4", "2\t23\t4"));
                    using (var changed = new SimulationSession(core, context, embedded.PrepareRun().InputJson))
                    {
                        using (var job = changed.RunUntilEndAsync()) job.Complete();
                        changed.SaveBundle(editedBundle);
                        using (var replay = SimulationSession.LoadBundle(core, context, editedBundle))
                            Assert.AreEqual(changed.StateHash(3), replay.StateHash(3));
                    }
                    var updated = JObject.Parse(File.ReadAllText(editedBundle))["run_spec"];
                    Assert.IsFalse(JToken.DeepEquals(old["environment"]["weather_hash"], updated["environment"]["weather_hash"]));
                    Assert.AreEqual("18446744073709551615", updated["seed"].ToString(Formatting.None));
                    Assert.AreEqual(23, updated["environment"]["daily_weather"][1].Value<int>("temperature"));
                }
            }
            finally { File.Delete(bundle); File.Delete(editedBundle); }
        }

        [Test]
        public void V2EditorScheduleMatchesNativeResolvedPlanAndReplay()
        {
            string template = Path.Combine(NativePaths.RepoRoot, "data", "crops", "tomato", "tomato.yaml");
            var draft = ScenarioModel.Create(template, "rx958_managed_reference", "reduced-dm", ulong.MaxValue);
            draft.SetManagementDay("45");
            var baseline = draft.PrepareRun(45);
            string saved = TempFile(), checkpoint = TempFile();
            try
            {
                using (var core = NativeCore.Load(NativePaths.ResolveDll()))
                using (var context = core.CreateContext())
                using (var previous = new SimulationSession(core, context, baseline.InputJson))
                {
                    using (var job = previous.RunToAsync(baseline.RequestedDay.Value)) job.Complete();
                    var playback = new ScenarioManagementPreview(baseline.InputJson, previous.Snapshot(20), previous.CurrentDay);
                    var top = playback.ExploratoryTopping(draft);
                    var target = playback.InspectOrgans(draft, ScenarioEventPhase.StartOfDay, ScenarioEventAction.Prune).First();
                    var prune = new ScenarioEvent("exploratory-prune", top.Day, ScenarioEventPhase.StartOfDay, ScenarioEventAction.Prune, target.Id);
                    draft.SetScheduledEvents(new[] { prune, top });
                    var editing = draft.PrepareRun(45);
                    draft.SaveFile(saved);
                    var reopened = ScenarioModel.LoadFile(saved).PrepareRun(45);
                    Assert.IsTrue(JToken.DeepEquals(JObject.Parse(editing.InputJson), JObject.Parse(reopened.InputJson)));
                    string baselineLastHash = previous.StateHash(45);

                    using (var continuous = new SimulationSession(core, context, editing.InputJson))
                    using (var staged = new SimulationSession(core, context, reopened.InputJson))
                    {
                        using (var job = continuous.RunToAsync(45)) job.Complete();
                        using (var job = staged.RunToAsync(top.Day)) job.Complete();
                        var resolved = JObject.Parse(staged.Diagnostics())["resolved_inputs"];
                        Assert.AreEqual(2, resolved.Value<int>("run_spec_version"));
                        Assert.AreEqual("18446744073709551615", resolved["biological_seed"].ToString(Formatting.None));
                        CollectionAssert.AreEqual(new[] { top.Id, prune.Id }, resolved["management_events"].Select(e => e.Value<string>("id")));
                        Assert.IsTrue(JToken.DeepEquals(resolved, JObject.Parse(continuous.Diagnostics())["resolved_inputs"]));

                        var snapshot = JObject.Parse(staged.Snapshot(top.Day));
                        var applied = snapshot["events"].Where(e => e.Value<string>("kind") == "management").ToArray();
                        CollectionAssert.AreEqual(new[] { top.Id, prune.Id }, applied.Select(e => e.Value<string>("id")));
                        Assert.AreEqual("primary_shoot", applied[0]["target"].Value<string>("kind"));
                        Assert.AreEqual(0, applied[0].Value<double>("dry_mass_g"));
                        Assert.AreEqual(target.Id, applied[1]["target"].Value<uint>("id"));
                        Assert.IsTrue(snapshot["organs"].Single(organ => organ.Value<uint>("id") == target.Id).Value<bool>("removed"));
                        Assert.AreEqual(2, ScenarioManagementPreview.AppliedEvents(snapshot["events"]).Count);

                        staged.SaveBundle(checkpoint);
                        var record = JObject.Parse(File.ReadAllText(checkpoint));
                        Assert.AreEqual("cropsim-run-3", record.Value<string>("format"));
                        CollectionAssert.AreEqual(new[] { prune.Id, top.Id }, record["run_spec"]["management"]["events"].Select(e => e.Value<string>("id")));
                        Assert.AreEqual(2, record["continuation"]["management"].Value<int>("next_event"));
                        using (var replay = SimulationSession.LoadBundle(core, context, checkpoint))
                        {
                            Assert.AreEqual(top.Day, replay.CurrentDay);
                            using (var job = replay.RunToAsync(45)) job.Complete();
                            for (int day = 0; day <= 45; day++) Assert.AreEqual(continuous.StateHash(day), replay.StateHash(day), "day " + day);
                        }
                    }
                    Assert.AreEqual(baselineLastHash, previous.StateHash(45));
                }
            }
            finally { File.Delete(saved); File.Delete(checkpoint); }
        }

        [Test]
        public void FailedAndCancelledReplacementKeepLoadedPlayback()
        {
            var host = new GameObject("Scenario editor playback test");
            var mesh = new Mesh();
            var controller = host.AddComponent<SimulationController>();
            string path = TempFile();
            using (var core = NativeCore.Load(NativePaths.ResolveDll()))
            using (var context = core.CreateContext())
            {
                try
                {
                    controller.Panel = AssetDatabase.LoadAssetAtPath<PanelSettings>("Assets/CropSim/Settings/RuntimePanel.asset");
                    controller.PlantCamera = host.AddComponent<Camera>();
                    WriteControllerField(controller, "_renderer", host.AddComponent<MeshRenderer>());
                    WriteControllerField(controller, "_mesh", mesh);
                    WriteControllerField(controller, "_core", core);
                    WriteControllerField(controller, "_context", context);
                    typeof(SimulationController).GetProperty(nameof(SimulationController.OutputDirectory)).SetValue(controller, Path.GetDirectoryName(path));
                    typeof(SimulationController).GetMethod("SetupUi", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(controller, null);

                    var draft = ScenarioModel.LoadFile(Fixture("potato-botanical-temperature"));
                    Finish(controller.RunScenario(draft.PrepareRun(3).InputJson, requestedDay: 3));
                    controller.Simulation.SaveBundle(path);
                    Finish(controller.RunScenario("{}", path, resumeBundle: false));
                    controller.ShowIndex(2);
                    controller.Timeline.Playing = true;
                    var loaded = controller.Simulation;
                    var report = controller.Report;
                    string stateHash = loaded.StateHash(2);

                    Assert.Throws<InvalidOperationException>(() => Finish(controller.RunScenario("{}")));
                    Assert.Throws<InvalidOperationException>(() => Finish(controller.RunScenario("{}", path + ".missing")));
                    Assert.Throws<InvalidOperationException>(() => Finish(controller.RunScenario(draft.PrepareRun().InputJson)));
                    AssertRestored(controller, loaded, report, stateHash);

                    var longRun = ScenarioModel.LoadFile(Fixture("tomato-fractal-mixed"));
                    longRun.SetMaximumDays("5000");
                    longRun.SetManagementDay("0");
                    var pending = controller.RunScenario(longRun.PrepareRun().InputJson);
                    try
                    {
                        Assert.IsTrue(pending.MoveNext());
                        var job = (NativeJob)ControllerField("_activeJob").GetValue(controller);
                        Assert.IsNotNull(job, "Expected the 5000-day run to remain active before cancellation.");
                        job.Cancel();
                        StringAssert.Contains("cancel", Assert.Throws<InvalidOperationException>(() => Finish(pending)).Message);
                    }
                    finally { (pending as IDisposable)?.Dispose(); }
                    AssertRestored(controller, loaded, report, stateHash);
                }
                finally
                {
                    controller.Simulation?.Dispose();
                    WriteControllerField(controller, "_mesh", null);
                    UnityEngine.Object.DestroyImmediate(host);
                    UnityEngine.Object.DestroyImmediate(mesh);
                    File.Delete(path);
                }
            }
        }

        static FieldInfo ControllerField(string name) => typeof(SimulationController).GetField(name, BindingFlags.Instance | BindingFlags.NonPublic);
        static void WriteControllerField(SimulationController controller, string name, object value) => ControllerField(name).SetValue(controller, value);

        static void Finish(IEnumerator routine)
        {
            try { while (routine.MoveNext()) System.Threading.Thread.Sleep(1); }
            finally { (routine as IDisposable)?.Dispose(); }
        }

        static void AssertRestored(SimulationController controller, SimulationSession loaded, RunReport report, string stateHash)
        {
            Assert.AreSame(loaded, controller.Simulation);
            Assert.AreSame(report, controller.Report);
            Assert.IsTrue(controller.Timeline.Playing);
            Assert.IsFalse(controller.IsBusy);
            Assert.AreEqual(2, controller.CurrentDay);
            Assert.AreEqual(stateHash, controller.Timeline.Current.StateHash);
            Assert.AreEqual(stateHash, loaded.StateHash(2));
        }

        static void AssertSubset(JToken expected, JToken actual, string path)
        {
            Assert.IsNotNull(actual, path);
            if (expected is JObject obj)
                foreach (var field in obj.Properties()) AssertSubset(field.Value, actual[field.Name], path + "/" + field.Name);
            else Assert.IsTrue(JToken.DeepEquals(expected, actual), path + " expected " + expected + " but read " + actual);
        }
    }
}
