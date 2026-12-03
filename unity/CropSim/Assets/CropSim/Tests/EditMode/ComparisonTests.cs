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
using UnityEngine.Rendering;
using UnityEngine.UIElements;

namespace CropSim.Tests
{
    public class ComparisonTests
    {
        [Test]
        public void AlignedPlaybackAndInspectorReadIndependentNativeFrames()
        {
            using (var app = new ApplicationCase())
            {
                app.LoadTwo();
                var controller = app.Controller;
                var a = controller.ReportFor(ComparisonSlot.A);
                var b = controller.ReportFor(ComparisonSlot.B);
                Assert.AreEqual(65, a.Days.Last().Day);
                Assert.AreEqual(42, b.Days.Last().Day);
                Assert.IsTrue(a.Terminal);
                Assert.IsFalse(b.Terminal);
                StringAssert.Contains("management termination", ComparisonModel.EndLabel(a));
                StringAssert.Contains("partial run requested", ComparisonModel.EndLabel(b));
                Assert.AreNotEqual(a.EmergenceDay, b.EmergenceDay);
                Assert.AreEqual(ulong.MaxValue, a.Seed);
                Assert.AreEqual(a.Seed, b.Seed);

                var inspector = app.Field<OrganInspectorPanel>("_inspector");
                controller.ShowAlignedIndex(20);
                var sessionA = controller.Simulation;
                var graph = JObject.Parse(sessionA.Snapshot(20));
                uint id = graph["organs"].First(row => row.Value<string>("type") == "leaf").Value<uint>("id");
                Assert.IsTrue(inspector.Select(id));
                var colors = app.Field<Mesh>("_mesh").colors32;
                var raw = app.Field<MeshCopy>("_copyA").Vertices;
                Assert.Greater(colors.Length, 0);
                for (int i = 0; i < raw.Length; i++)
                {
                    uint rgba = raw[i].rgba;
                    var expected = raw[i].organ_id == id ? new Color32(255, 215, 72, 255)
                        : new Color32((byte)rgba, (byte)(rgba >> 8), (byte)(rgba >> 16), (byte)(rgba >> 24));
                    Assert.AreEqual(expected, colors[i]);
                }
                controller.ShowAlignedIndex(0);
                Assert.AreEqual(id, inspector.SelectedId);
                Assert.IsNull(inspector.HighlightId);
                controller.ShowAlignedIndex(20);
                Assert.AreEqual(id, inspector.HighlightId);
                controller.SelectRun(ComparisonSlot.B);
                var sessionB = controller.Simulation;
                Assert.AreNotSame(sessionA, sessionB);
                Assert.IsNull(inspector.SelectedId);
                controller.ShowAlignedIndex(65);
                Assert.AreEqual(-1, controller.CurrentDay);
                Assert.IsFalse(app.Field<MeshRenderer>("_peerRenderer").enabled);
                Assert.IsNull(controller.ComparisonFrames[65].B);

                controller.SetAlignment(ComparisonAlignment.Emergence);
                controller.ShowAlignedIndex(IndexOf(controller, frame => frame.Day == 0));
                Assert.AreEqual(b.EmergenceDay, controller.CurrentDay);
                Assert.AreEqual(a.EmergenceDay, controller.ComparisonFrames[controller.ComparisonIndex].A.Day);
                Assert.AreEqual(a.Days.Last().StateHash, sessionA.StateHash(65));
                Assert.AreEqual(b.Days.Last().StateHash, sessionB.StateHash(42));
                Assert.AreEqual(65, sessionA.CurrentDay);
                Assert.AreEqual(42, sessionB.CurrentDay);
            }
        }

        [Test]
        public void DraftDiffsCancellationAndPortablePairKeepNativeOwnership()
        {
            using (var app = new ApplicationCase())
            {
                var controller = app.Controller;
                controller.SetComparisonMode(true);
                app.Editor(ComparisonSlot.A).ReplaceDraft(app.Request("Baseline", 65));
                controller.ApplyContrast("Lower PAR");
                var preview = controller.CompareDrafts();
                Assert.IsTrue(preview.RadiationA && preview.RadiationB);
                Assert.IsTrue(preview.Differences.Any(row => row.Path.EndsWith("/par_mj_m2_day", StringComparison.Ordinal)));
                var draftB = ScenarioModel.Parse(app.Editor(ComparisonSlot.B).SnapshotDraft().InputJson);
                draftB.SetSeed("0");
                app.Editor(ComparisonSlot.B).ReplaceDraft(draftB.PrepareRun(12));
                controller.PairBiologicalSeeds();
                var paired = app.Editor(ComparisonSlot.B).SnapshotDraft();
                Assert.AreEqual(12, paired.RequestedDay);
                Assert.AreEqual(ulong.MaxValue, ScenarioModel.Parse(paired.InputJson).Seed);

                app.LoadTwo();
                var a = controller.ReportFor(ComparisonSlot.A);
                var b = controller.ReportFor(ComparisonSlot.B);
                controller.SelectRun(ComparisonSlot.B);
                var session = controller.Simulation;
                Assert.Throws<InvalidOperationException>(() => Finish(controller.RunInSlot(ComparisonSlot.B, "{}")));
                var longDraft = ScenarioModel.Parse(app.Request("Warmer", null).InputJson);
                longDraft.SetManagementDay("0");
                longDraft.SetMaximumDays("5000");
                var pending = controller.RunInSlot(ComparisonSlot.B, longDraft.PrepareRun().InputJson);
                try
                {
                    Assert.IsTrue(pending.MoveNext());
                    Assert.NotNull(app.Field<NativeJob>("_activeJob"));
                    controller.CancelRun(ComparisonSlot.A);
                    controller.CancelRun(ComparisonSlot.B);
                    StringAssert.Contains("cancel", Assert.Catch<Exception>(() => Finish(pending)).Message);
                }
                finally { (pending as IDisposable)?.Dispose(); }
                Assert.AreSame(session, controller.Simulation);
                Assert.AreSame(a, controller.ReportFor(ComparisonSlot.A));
                Assert.AreSame(b, controller.ReportFor(ComparisonSlot.B));

                string readbackPath = Path.Combine(app.Output, "readback.csim.json");
                session.SaveBundle(readbackPath);
                var readback = controller.RunInSlot(ComparisonSlot.B, "{}", readbackPath, resumeBundle: false);
                try
                {
                    Assert.IsTrue(readback.MoveNext());
                    Assert.IsNull(app.Field<NativeJob>("_activeJob"));
                    controller.CancelRun(ComparisonSlot.A);
                    Assert.IsFalse(app.Field<bool>("_cancelRequested"));
                    controller.CancelRun(ComparisonSlot.B);
                    Assert.Throws<OperationCanceledException>(() => Finish(readback));
                }
                finally { (readback as IDisposable)?.Dispose(); }
                Assert.AreSame(session, controller.Simulation);
                Assert.AreSame(a, controller.ReportFor(ComparisonSlot.A));
                Assert.AreSame(b, controller.ReportFor(ComparisonSlot.B));

                controller.SetAlignment(ComparisonAlignment.Emergence);
                controller.SetObservationSeed(ComparisonSlot.A, "0");
                controller.SetObservationSeed(ComparisonSlot.B, "18446744073709551615");
                string path = Path.Combine(app.Output, "pair", "comparison.json");
                controller.SaveComparison(path);
                controller.ExportComparison(Path.GetDirectoryName(path));
                int priorIndex = controller.ComparisonIndex;
                var pairLoad = controller.LoadComparison(path);
                try
                {
                    Assert.IsTrue(pairLoad.MoveNext());
                    Assert.IsNull(app.Field<NativeJob>("_activeJob"));
                    controller.CancelRun(ComparisonSlot.A);
                    Assert.IsFalse(app.Field<bool>("_cancelRequested"));
                    controller.CancelRun(ComparisonSlot.B);
                    Assert.Throws<OperationCanceledException>(() => Finish(pairLoad));
                }
                finally { (pairLoad as IDisposable)?.Dispose(); }
                Assert.AreEqual(priorIndex, controller.ComparisonIndex);
                Assert.AreSame(session, controller.Simulation);
                Assert.AreSame(a, controller.ReportFor(ComparisonSlot.A));
                Assert.AreSame(b, controller.ReportFor(ComparisonSlot.B));
                string before = File.ReadAllText(Path.Combine(Path.GetDirectoryName(path), "comparison.tsv"));
                var original = JObject.Parse(File.ReadAllText(path));
                var originalDiff = Diff(a, b);
                Assert.IsTrue(originalDiff.Any(row => row == "/prescribed_forcing_levels/par_mj_m2_day 6.0 3"));
                string moved = Path.Combine(app.Output, "moved", "comparison.json");
                Directory.CreateDirectory(Path.GetDirectoryName(moved));
                foreach (string slot in new[] { "A", "B" })
                {
                    string bundle = original["runs"][slot].Value<string>("bundle");
                    string destination = Path.Combine(Path.GetDirectoryName(moved), bundle);
                    Directory.CreateDirectory(Path.GetDirectoryName(destination));
                    File.Copy(Path.Combine(Path.GetDirectoryName(path), bundle), destination);
                }
                var corrupt = (JObject)original.DeepClone();
                corrupt["runs"]["B"]["last_state_hash"] = "bad";
                File.WriteAllText(moved, corrupt.ToString());
                Assert.Throws<FormatException>(() => Finish(controller.LoadComparison(moved)));
                Assert.AreSame(a, controller.ReportFor(ComparisonSlot.A));
                Assert.AreSame(b, controller.ReportFor(ComparisonSlot.B));
                original["runs"]["B"]["submitted_input"]["seed"] = 43;
                original["runs"]["B"]["submitted_input"]["environment"]["par_mj_m2_day"] = 1;
                File.WriteAllText(moved, original.ToString());
                Finish(controller.LoadComparison(moved));
                Assert.AreEqual(ComparisonAlignment.Emergence, controller.Alignment);
                Assert.AreEqual(ulong.MaxValue, controller.ObservationSeedFor(ComparisonSlot.B));
                Assert.AreEqual(ulong.MaxValue, controller.ReportFor(ComparisonSlot.B).Seed);
                CollectionAssert.AreEqual(originalDiff, Diff(controller.ReportFor(ComparisonSlot.A), controller.ReportFor(ComparisonSlot.B)));
                controller.ExportComparison(Path.GetDirectoryName(moved));
                Assert.AreEqual(before, File.ReadAllText(Path.Combine(Path.GetDirectoryName(moved), "comparison.tsv")));
                Assert.IsTrue(File.Exists(Path.Combine(Path.GetDirectoryName(moved), "comparison.docx")));
            }
        }

        [Test]
        public void SelectedRunExportsAndScanUseTheExplicitNativeObservationSeed()
        {
            using (var app = new ApplicationCase())
            {
                app.LoadTwo();
                var controller = app.Controller;
                controller.Export();
                controller.SelectRun(ComparisonSlot.B);
                controller.Export();
                controller.SetObservationSeed(ComparisonSlot.B, "0");
                int day = controller.Report.Days.OrderByDescending(row => row.Get("leaf_area_m2")).First().Day;
                controller.ShowAlignedIndex(IndexOf(controller, frame => frame.B?.Day == day));
                Finish((IEnumerator)typeof(SimulationController).GetMethod("ScanCurrent", BindingFlags.Instance | BindingFlags.NonPublic)
                    .Invoke(controller, new object[] { false }));
                var scan = JObject.Parse(File.ReadAllText(Path.Combine(app.Output, "B", "scan_day_" + day + ".json")));
                Assert.AreEqual("0", scan["effective_observation_seed"].ToString(Formatting.None));
                Assert.AreEqual("18446744073709551615", scan["biological_seed"].ToString(Formatting.None));
                Assert.AreEqual("explicit", scan.Value<string>("observation_seed_source"));
                Assert.AreEqual(controller.Simulation.StateHash(day), scan.Value<string>("state_hash"));
                Assert.Greater(scan.Value<int>("plant_returns"), 0);
                Assert.IsTrue(File.Exists(Path.Combine(app.Output, "A", "report_en.docx")));
                Assert.IsTrue(File.Exists(Path.Combine(app.Output, "B", "metrics.tsv")));
            }
        }

        [Test]
        public void CommittedWeatherDifferencesSurviveSourceChangesAndPairReload()
        {
            using (var app = new ApplicationCase())
            {
                var controller = app.Controller;
                controller.SetComparisonMode(true);
                string csv = Path.Combine(app.Output, "weather.csv");
                var draft = ScenarioModel.Parse(app.Request("Baseline", 22).InputJson);
                draft.SetForcing(ScenarioForcing.CsvWeather);
                draft.SetWeatherFile(csv);
                void WriteWeather(int temperature) => File.WriteAllText(csv, "day,temperature_degC\n"
                    + string.Join("\n", Enumerable.Range(1, 25).Select(day => day + "," + temperature)) + "\n");
                WriteWeather(24);
                Finish(controller.RunInSlot(ComparisonSlot.A, draft.PrepareRun(22).InputJson, requestedDay: 22));
                WriteWeather(16);
                Finish(controller.RunInSlot(ComparisonSlot.B, draft.PrepareRun(22).InputJson, requestedDay: 22));
                var before = Diff(controller.ReportFor(ComparisonSlot.A), controller.ReportFor(ComparisonSlot.B));
                Assert.IsTrue(before.Any(row => row.StartsWith("/resolved_inputs/forcing/weather_hash", StringComparison.Ordinal)));
                File.WriteAllText(csv, "weather changed after both runs");
                string path = Path.Combine(app.Output, "comparison.json");
                controller.SaveComparison(path);
                Finish(controller.LoadComparison(path));
                CollectionAssert.AreEqual(before, Diff(controller.ReportFor(ComparisonSlot.A), controller.ReportFor(ComparisonSlot.B)));
                Assert.AreEqual(24, controller.ReportFor(ComparisonSlot.A).Days.Last().Measurement("temperature_degC"));
                Assert.AreEqual(16, controller.ReportFor(ComparisonSlot.B).Days.Last().Measurement("temperature_degC"));
            }
        }

        [Test]
        public void LegacyEnvironmentAndEqualCoverageScheduleDifferencesSurviveReload()
        {
            using (var app = new ApplicationCase())
            {
                var controller = app.Controller;
                controller.SetComparisonMode(true);
                string path = Path.Combine(app.Output, "legacy-environment.json");
                File.WriteAllText(path, "{\"temperature\":20,\"daily_temperature\":[20,21,22]}");
                var legacy = new JObject { ["template"] = Path.Combine(NativePaths.RepoRoot, "data", "crops", "tomato", "tomato.yaml"),
                    ["variant"] = "B", ["seed"] = 42, ["environment"] = path };
                Finish(controller.RunInSlot(ComparisonSlot.A, legacy.ToString(Formatting.None), requestedDay: 3));
                legacy["environment"] = JObject.Parse("{\"temperature\":20,\"daily_temperature\":[20,22,21]}");
                Finish(controller.RunInSlot(ComparisonSlot.B, legacy.ToString(Formatting.None), requestedDay: 3));
                var before = Diff(controller.ReportFor(ComparisonSlot.A), controller.ReportFor(ComparisonSlot.B));
                Assert.IsTrue(before.Contains("/prescribed_forcing_levels/daily_temperature/1 21 22"));
                Assert.IsTrue(before.Contains("/prescribed_forcing_levels/daily_temperature/2 22 21"));
                File.WriteAllText(path, "the external file is no longer a usable environment");
                string pair = Path.Combine(app.Output, "comparison.json");
                controller.SaveComparison(pair);
                Finish(controller.LoadComparison(pair));
                CollectionAssert.AreEqual(before, Diff(controller.ReportFor(ComparisonSlot.A), controller.ReportFor(ComparisonSlot.B)));
                Assert.AreEqual(22, controller.ReportFor(ComparisonSlot.A).Days.Last().Measurement("temperature_degC"));
                Assert.AreEqual(21, controller.ReportFor(ComparisonSlot.B).Days.Last().Measurement("temperature_degC"));
            }
        }

        static int IndexOf(SimulationController controller, Func<ComparisonFrame, bool> predicate) =>
            controller.ComparisonFrames.Select((frame, index) => (frame, index)).First(row => predicate(row.frame)).index;

        static string[] Diff(RunReport a, RunReport b) => ComparisonModel.ExecutedDifferences(a, b)
            .Select(row => row.Path + " " + row.A + " " + row.B).ToArray();

        static void Finish(IEnumerator routine)
        {
            try { while (routine.MoveNext()) System.Threading.Thread.Sleep(1); }
            finally { (routine as IDisposable)?.Dispose(); }
        }

        sealed class ApplicationCase : IDisposable
        {
            readonly GameObject _host = new GameObject("Comparison test controller");
            readonly GameObject _camera = new GameObject("Comparison test camera");
            public readonly string Output = Path.Combine(NativePaths.RepoRoot, "out", "test-results", "comparison-unity", Guid.NewGuid().ToString("N"));
            public SimulationController Controller { get; }
            const BindingFlags Instance = BindingFlags.Instance | BindingFlags.NonPublic;

            public ApplicationCase()
            {
                Directory.CreateDirectory(Output);
                Controller = _host.AddComponent<SimulationController>();
                Controller.Panel = AssetDatabase.LoadAssetAtPath<PanelSettings>("Assets/CropSim/Settings/RuntimePanel.asset");
                Controller.PlantCamera = _camera.AddComponent<Camera>();
                var plant = new GameObject("Native display A");
                var mesh = new Mesh { indexFormat = IndexFormat.UInt32 };
                var filter = plant.AddComponent<MeshFilter>();
                filter.sharedMesh = mesh;
                Set("_filter", filter);
                Set("_mesh", mesh);
                Set("_renderer", plant.AddComponent<MeshRenderer>());
                var core = NativeCore.Load(NativePaths.ResolveDll());
                Set("_core", core);
                Set("_context", core.CreateContext());
                typeof(SimulationController).GetProperty(nameof(SimulationController.OutputDirectory)).SetValue(Controller, Output);
                typeof(SimulationController).GetMethod("SetupUi", Instance).Invoke(Controller, null);
            }

            public ScenarioRunRequest Request(string preset, int? day)
            {
                string template = Path.Combine(NativePaths.RepoRoot, "data", "crops", "tomato", "tomato.yaml");
                var model = ScenarioModel.Create(template, "rx958_managed_reference", "reduced-dm", ulong.MaxValue);
                model.SetManagementDay("65");
                ScenarioPreset.Choices.Single(choice => choice.Label == preset).Apply(model);
                return model.PrepareRun(day);
            }

            public void LoadTwo()
            {
                Controller.SetComparisonMode(true);
                var a = Request("Warmer", null);
                var b = Request("Cooler", 42);
                var cooler = ScenarioModel.Parse(b.InputJson);
                cooler.SetNumber(ScenarioModel.Par, "3");
                b = cooler.PrepareRun(b.RequestedDay);
                Finish(Controller.RunInSlot(ComparisonSlot.A, a.InputJson, requestedDay: a.RequestedDay));
                Finish(Controller.RunInSlot(ComparisonSlot.B, b.InputJson, requestedDay: b.RequestedDay));
            }

            public ScenarioEditorPanel Editor(ComparisonSlot slot) => (ScenarioEditorPanel)typeof(SimulationController).GetMethod("EditorFor", Instance).Invoke(Controller, new object[] { slot });
            public T Field<T>(string field) => (T)typeof(SimulationController).GetField(field, Instance).GetValue(Controller);
            void Set(string field, object value) => typeof(SimulationController).GetField(field, Instance).SetValue(Controller, value);

            public void Dispose()
            {
                UnityEngine.Object.DestroyImmediate(_host);
                UnityEngine.Object.DestroyImmediate(_camera);
            }
        }
    }
}
