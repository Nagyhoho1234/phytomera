using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using CropSim.Core;
using CropSim.Native;
using Newtonsoft.Json.Linq;
using NUnit.Framework;
using UnityEngine.UIElements;

namespace CropSim.Tests
{
    public sealed class YieldCouplingTests
    {
        static string Data => Path.Combine(NativePaths.RepoRoot, "data");
        static string Example => Path.Combine(NativePaths.RepoRoot, "examples", "yield", "coupled_spring_greenhouse.json");

        [Test]
        public void CoupledExampleLoadsAndResolvesItsSidecarFiles()
        {
            var draft = ScenarioModel.LoadFile(Example);
            Assert.That(draft.Profile, Is.EqualTo(ScenarioModel.YieldBotanical));
            Assert.That(draft.IsCoupledYield, Is.True);
            var run = JObject.Parse(draft.PrepareRun().InputJson);
            Assert.That(File.Exists(run.Value<string>("hourly_weather_file")), Is.True, "hourly forcing resolved to an absolute path");
            Assert.That(File.Exists(run["yield"].Value<string>("params")), Is.True, "yield parameter file resolved to an absolute path");
            Assert.That(run.Value<string>("template"), Does.EndWith("tomato.yaml"));
        }

        [Test]
        public void LeavingYieldRemovesItsBlockAndEvidence()
        {
            var draft = ScenarioModel.LoadFile(Example);
            draft.SetProfile("botanical");
            Assert.That(draft.IsCoupledYield, Is.False);
            var run = JObject.Parse(draft.PrepareRun().InputJson);
            Assert.That(run["yield"], Is.Null);
            Assert.That(run["hourly_weather_file"], Is.Null);
            Assert.That(run["scenario_info"]["evidence"].Any(e => e.Value<string>("path").StartsWith("/yield")), Is.False);
            Assert.That(ScenarioModel.Parse(run.ToString()).Profile, Is.EqualTo("botanical"));
        }

        [Test]
        public void EditorProfileDropdownDropsYieldChoicesAfterLeavingYield()
        {
            var panel = new CropSim.Runtime.ScenarioEditorPanel(Data, Path.GetTempPath(), request => { });
            panel.ReplaceDraft(ScenarioModel.LoadFile(Example).PrepareRun());
            DropdownField Profiles() => panel.Query<DropdownField>().ToList().Single(field => field.label == "Model profile");
            Assert.That(Profiles().choices.Any(choice => choice.StartsWith("Y")), Is.True, "Y choices are offered while the draft is coupled");
            panel.ProfileChosen(Profiles().choices.First(choice => choice.StartsWith("B")));
            Assert.That(panel.Profile, Is.EqualTo("botanical"));
            Assert.That(Profiles().choices.Any(choice => choice.StartsWith("Y")), Is.False, "the rebuilt dropdown no longer offers Y");
            Assert.That(Profiles().value, Does.StartWith("B"));
        }

        [Test]
        public void YieldProfileCannotBeSelectedOnAPlainDraft()
        {
            var plain = ScenarioModel.Create(Path.Combine(Data, "crops", "tomato", "tomato.yaml"));
            Assert.Throws<FormatException>(() => plain.SetProfile(ScenarioModel.YieldBotanical));
        }

        [Test]
        public void ShellBuildsBothYieldScenarios()
        {
            var spring = JObject.Parse(LessonCatalog.BuildYieldScenario(ShellModel.YieldSpring, Data).InputJson);
            var cooler = JObject.Parse(LessonCatalog.BuildYieldScenario(ShellModel.YieldCooler, Data).InputJson);
            Assert.That(spring.Value<string>("hourly_weather_file"), Does.EndWith("greenhouse_spring.csv"));
            Assert.That(cooler.Value<string>("hourly_weather_file"), Does.EndWith("greenhouse_spring_cooler.csv"));
            Assert.That(File.Exists(cooler.Value<string>("hourly_weather_file")), Is.True);
        }

        [Test]
        public void YieldLessonUsesCoupledRunsAndItsOwnHonestyNote()
        {
            var lesson = LessonCatalog.ById("yield-season");
            Assert.That(lesson.IsYield, Is.True);
            Assert.That(lesson.Honesty("en"), Does.Contain("not calibrated to a cultivar"));
            Assert.That(lesson.Honesty("hu"), Does.Contain("nincs kalibrálva"));
            Assert.That(LessonCatalog.ById("temperature").Honesty("en"), Is.EqualTo(LessonCatalog.HonestyEn));
            string examples = LessonCatalog.ExamplesDirectory(Data);
            foreach (var run in new[] { lesson.A, lesson.B })
                Assert.That(ScenarioModel.Parse(LessonCatalog.Build(run, Data, examples).InputJson).IsCoupledYield, Is.True);
        }

        const string Manifest = "{\"yield_coupling\":{\"model\":\"Vanthoor 2011 tomato yield model (M02 Ch. 9)\",\"coupling\":\"architecture\",\"params_id\":\"vanthoor2011\"," +
            "\"start_day\":28,\"last_day\":147,\"n_plants_m2\":2.5,\"parameter_provenance_counts\":{\"D\":7,\"M\":74},\"forcing_meta\":{\"source\":\"synthetic [E]\"}}}";

        [Test]
        public void ProvenanceReadsCountsFromTheManifest()
        {
            var p = YieldProvenance.Parse(Manifest);
            Assert.That(p.Count("M"), Is.EqualTo(74));
            Assert.That(p.Count("D"), Is.EqualTo(7));
            Assert.That(p.Count("E"), Is.EqualTo(0));
            Assert.That(p.StartDay, Is.EqualTo(28));
            Assert.That(p.NPlantsM2, Is.EqualTo(2.5));
            Assert.That(YieldView.ProvenanceLine(p, "en"), Does.Contain("[M] 74").And.Contain("[D] 7"));
            Assert.That(YieldProvenance.Parse("{\"seed\":1}"), Is.Null, "A run without yield coupling has no yield provenance.");
            Assert.That(YieldProvenance.Parse("not json"), Is.Null);
        }

        [Test]
        public void ModelAttributionFollowsTheRunsYieldModel()
        {
            var tomato = YieldProvenance.Parse("{\"yield_coupling\":{\"model\":\"Vanthoor 2011 tomato yield model (M02 Ch. 9)\"}}");
            var potato = YieldProvenance.Parse("{\"yield_coupling\":{\"model\":\"WOFOST 7.2 (potato)\"}}");
            Assert.That(YieldView.Honesty(tomato, "en"), Does.Contain("Vanthoor"));
            Assert.That(YieldView.Honesty(potato, "en"), Does.Contain("WOFOST 7.2").And.Not.Contain("Vanthoor"));
            Assert.That(YieldView.Honesty(potato, "hu"), Does.Contain("WOFOST 7.2").And.Not.Contain("Vanthoor"));
            Assert.That(YieldView.Honesty(null, "en"), Is.EqualTo(YieldView.HonestyEn));
        }

        [Test]
        public void YieldProfilesFitTheirCropOnly()
        {
            Assert.That(ScenarioModel.YieldProfileFitsCrop(ScenarioModel.YieldPotato, "potato"), Is.True);
            Assert.That(ScenarioModel.YieldProfileFitsCrop(ScenarioModel.YieldPotato, "tomato"), Is.False);
            Assert.That(ScenarioModel.YieldProfileFitsCrop(ScenarioModel.YieldMaize, "maize"), Is.True);
            Assert.That(ScenarioModel.YieldProfileFitsCrop(ScenarioModel.YieldBotanical, "tomato"), Is.True);
            Assert.That(ScenarioModel.YieldProfileFitsCrop(ScenarioModel.YieldBotanical, "maize"), Is.False);
        }

        [Test]
        public void HarvestSelectionAndLeafAreaNote()
        {
            Assert.That(YieldView.HarvestKey(true, true), Is.EqualTo("yield_fw_har_g_plant"));
            Assert.That(YieldView.HarvestKey(true, false), Is.EqualTo("yield_fw_har_kg_m2"));
            Assert.That(YieldView.HarvestKey(false, true), Is.EqualTo("yield_dm_har_g_plant"));
            Assert.That(YieldView.HarvestKey(false, false), Is.EqualTo("yield_dm_har_g_m2"));
            Assert.That(YieldView.LeafAreaNote(1.2, 0.6006, "en"), Does.Contain("1.20").And.Contain("0.60"));
            Assert.That(YieldView.LeafAreaNote(1.2, 0.6006, "hu"), Does.Contain("levélfelület"));
            Assert.That(YieldView.LeafAreaNote(1.2, 1.19, "en"), Is.Null, "No note when the two areas agree.");
            Assert.That(YieldView.LeafAreaNote(null, 0.6, "en"), Is.Null);
        }

        [Test]
        public void EveryShellLabelHasAHungarianText()
        {
            var keys = ShellModel.Crops.Concat(ShellModel.SinglePlantScenarios).Concat(ShellModel.W4Scenarios).Concat(ShellModel.YieldScenarios)
                .Concat(new[] { "No W4 run loaded", "Run A and B to start playback", "Run a scenario to start playback", "Table copied." });
            foreach (string key in keys) Assert.That(ShellText.Text(key, "hu"), Is.Not.EqualTo(key), key);
            Assert.That(ShellText.Text("Baseline", "en"), Is.EqualTo("Baseline"));
            foreach (var profile in ShellModel.Profiles) Assert.That(ShellText.ProfileTooltip(profile, "hu"), Is.Not.EqualTo(profile.Tooltip), profile.Code);
            foreach (var lesson in LessonCatalog.All)
            {
                Assert.That(ShellText.Text(lesson.A.Label, "hu"), Is.Not.EqualTo(lesson.A.Label), lesson.Id + " A label");
                Assert.That(ShellText.Text(lesson.B.Label, "hu"), Is.Not.EqualTo(lesson.B.Label), lesson.Id + " B label");
                Assert.That(ShellText.Metric(lesson.Metric, "hu"), Is.Not.EqualTo(ComparisonModel.MetricLabel(lesson.Metric)), lesson.Id + " metric");
                Assert.That(lesson.Title("hu"), Is.Not.Empty); Assert.That(lesson.Body("hu"), Is.Not.EqualTo(lesson.Body("en")));
                Assert.That(lesson.MenuTitle("hu"), Is.Not.Empty);
            }
        }

        [Test]
        public void UnknownYieldScenarioIsRejected()
        {
            Assert.Throws<ArgumentException>(() => LessonCatalog.BuildYieldScenario("Coupled", Data));
        }

        [Test]
        public void FrameYieldBlockFeedsFlatMetrics()
        {
            var metrics = new Dictionary<string, double>();
            var block = JObject.Parse("{\"per_plant\":{\"leaf_area_m2\":1.2},\"display\":{\"leaf_area_m2\":0.6006,\"fruit_count\":18,\"ripe_count\":3,\"harvested_dm_g_cum\":12.5}}");
            YieldView.AddFrameMetrics(metrics, block);
            Assert.That(metrics[YieldView.LeafAreaY], Is.EqualTo(1.2));
            Assert.That(metrics[YieldView.LeafAreaDisplay], Is.EqualTo(0.6006));
            Assert.That(metrics[YieldView.RipeCount], Is.EqualTo(3));
            YieldView.AddFrameMetrics(metrics, null);
            var days = new List<DaySummary> { new DaySummary { Day = 0 }, new DaySummary { Day = 28, Metrics = { [YieldView.FwPerPlant] = 1 } } };
            Assert.That(YieldView.HasYield(days), Is.True);
            Assert.That(YieldView.HasYield(new List<DaySummary> { new DaySummary() }), Is.False);
        }
    }
}
