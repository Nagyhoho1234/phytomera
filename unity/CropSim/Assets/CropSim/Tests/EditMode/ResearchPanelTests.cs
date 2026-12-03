using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using CropSim.Core;
using CropSim.Native;
using CropSim.Runtime;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.TestTools;
using UnityEngine.UIElements;

namespace CropSim.Tests
{
    public sealed class ResearchPanelTests
    {
        const string PayloadSha = "9bb583b38f8d3188fb431a716bb4309f86d9148a3a0e5d393b7845b6ba7c1a86";
        const string ArchiveSha = "7d9039002eefac21ab993c94992bb8649fc6a9f6b0f3f9b061045b92568731a2";
        const string TransplantHash = "e1397ff375487a02093adc5d8d9b81e5";
        const string ClosingHash = "c825895e47a1e438757eb79e94d08d5c";

        static string Fixture => Path.Combine(NativePaths.RepoRoot, "tests", "data", "single_plant", "research", "ctrlplant-ref-d1s1-dat1.csrun.gz");

        [UnityTest]
        public IEnumerator BundledExampleOpensTheCompleteAcceptedTrajectory()
        {
            using var viewer = new ResearchPanel(() => { }, Path.GetTempPath());
            Assert.That(viewer.Q<Button>("research-load-example").style.display.value, Is.EqualTo(DisplayStyle.Flex));
            Assert.That(viewer.Q("research-welcome").style.display.value, Is.EqualTo(DisplayStyle.Flex));
            Assert.That(viewer.Q<Foldout>("research-import-settings").value, Is.False);
            Assert.That(viewer.RunFor(0), Is.Null);
            ResearchDay displayedDay = null;
            ResearchRunMetadata displayedMetadata = null;
            viewer.DisplayedDayChanged += (day, metadata) => { displayedDay = day; displayedMetadata = metadata; };

            var load = viewer.LoadExampleAsync();
            while (!load.IsCompleted) yield return null;
            Assert.That(load.GetAwaiter().GetResult(), Is.True, viewer.Status);
            var run = viewer.RunFor(0);
            Assert.That(run.Metadata.FileSha256, Is.EqualTo("c5d75d24ae15394bf9718b0a2fa11c3193ed8801d20fa63ae0a06290c5fc5c91"));
            Assert.That(run.Metadata.PayloadSha256, Is.EqualTo("b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8"));
            Assert.That(run.Metadata.CaseId, Is.EqualTo("CTRLPLANT-REF-D1S1"));
            Assert.That(run.Metadata.SubdivisionDepth, Is.EqualTo(1));
            Assert.That(run.Days.Count, Is.EqualTo(81));
            Assert.That(displayedDay, Is.SameAs(run.Days[80]));
            Assert.That(displayedMetadata, Is.SameAs(run.Metadata));
            Assert.That(viewer.Q("research-welcome").style.display.value, Is.EqualTo(DisplayStyle.None));
            Assert.That(viewer.Q<Foldout>("research-import-settings").value, Is.False);
            Assert.That(viewer.Q<Label>("research-overview").text, Does.Contain("DAT 0–80"));
            Assert.That(viewer.Q<Button>("research-next-day").enabledSelf, Is.False);

            viewer.SelectDay(0);
            Assert.That(displayedDay, Is.SameAs(run.Days[0]));
            Assert.That(viewer.Q<Button>("research-previous-day").enabledSelf, Is.False);
            Assert.That(viewer.Q<Button>("research-next-day").enabledSelf, Is.True);
        }

        [Test]
        public void MissingExampleLeavesTheLocalImportAvailable()
        {
            string absent = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N"), ResearchPanel.ExampleFilename);
            using var viewer = new ResearchPanel(() => { }, Path.GetTempPath(), absent);
            Assert.That(viewer.Q<Button>("research-load-example").style.display.value, Is.EqualTo(DisplayStyle.None));
            Assert.That(viewer.Q<Foldout>("research-import-settings").value, Is.True);
            Assert.That(viewer.Q<TextField>("research-path-A"), Is.Not.Null);
            Assert.That(viewer.RunFor(0), Is.Null);
        }

        [UnityTest]
        public IEnumerator ViewerReadsCommittedFramesAndExportsTheSelectedDat()
        {
            string output = Path.Combine(Path.GetTempPath(), "cropsim-research-test-" + Guid.NewGuid().ToString("N"));
            using var viewer = new ResearchPanel(() => { }, output);
            try
            {
                var load = viewer.ImportAsync(0, Fixture);
                while (!load.IsCompleted) yield return null;
                Assert.That(load.GetAwaiter().GetResult(), Is.True, viewer.Status);
                Assert.That(viewer.RunFor(0).Metadata.PayloadSha256, Is.EqualTo(PayloadSha));
                Assert.That(viewer.RunFor(0).Metadata.FileSha256, Is.EqualTo(ArchiveSha));
                Assert.That(viewer.Day, Is.EqualTo(1));
                Assert.That(viewer.Q<Label>("research-day-caption").text, Does.Contain("Closing"));
                Assert.That(viewer.RunFor(0).Days[viewer.Day].StateHash, Is.EqualTo(ClosingHash));
                Assert.That(viewer.Q<ListView>("research-inventory").itemsSource.Count, Is.EqualTo(9));

                viewer.SelectDay(0);
                Assert.That(viewer.Q<Label>("research-day-caption").text, Does.Contain("Transplant"));
                Assert.That(viewer.RunFor(0).Days[viewer.Day].StateHash, Is.EqualTo(TransplantHash));
                Assert.That(viewer.RunFor(0).Days[viewer.Day].Flux, Is.Null);

                viewer.TogglePlayback();
                Assert.That(viewer.IsPlaying, Is.True);
                viewer.TogglePlayback();
                Assert.That(viewer.IsPlaying, Is.False);
                viewer.PlaybackTick();
                Assert.That(viewer.Day, Is.Zero);
                viewer.TogglePlayback();
                viewer.PlaybackTick();
                Assert.That(viewer.Day, Is.EqualTo(1));
                Assert.That(viewer.IsPlaying, Is.False);
                Assert.Throws<ArgumentOutOfRangeException>(() => viewer.SelectDay(2));

                var loadB = viewer.ImportAsync(1, Fixture);
                while (!loadB.IsCompleted) yield return null;
                Assert.That(loadB.GetAwaiter().GetResult(), Is.True, viewer.Status);
                Assert.That(viewer.SelectComparison(), Is.True);
                viewer.SelectDay(0);
                string table = File.ReadAllText(viewer.Export(organRecords: false));
                Assert.That(table, Does.Contain("B_minus_A_attached_structure_mgDM"));
                Assert.That(table, Does.Contain(PayloadSha));
                string[] lines = table.Split('\n');
                int header = Array.FindIndex(lines, line => line.StartsWith("DAT\t", StringComparison.Ordinal));
                Assert.That(header, Is.GreaterThanOrEqualTo(0));
                var columns = lines[header].Split('\t');
                var values = lines[header + 1].Split('\t');
                Assert.That(values[0], Is.EqualTo("0"));
                Assert.That(values[1], Is.EqualTo(TransplantHash));
                Assert.That(values[2], Is.EqualTo(TransplantHash));
                Assert.That(values[Array.IndexOf(columns, "B_minus_A_attached_structure_mgDM")], Is.EqualTo("0"));
                Assert.That(values[Array.IndexOf(columns, "A_gross_mgCH2O")], Is.Empty);
                Assert.That(lines.Skip(header + 2).All(string.IsNullOrEmpty), Is.True);
            }
            finally
            {
                if (Directory.Exists(output)) Directory.Delete(output, recursive: true);
            }
        }

        [UnityTest]
        public IEnumerator InvalidOrCancelledReplacementPreservesCommittedRunAndSelection()
        {
            string invalid = Path.GetTempFileName();
            string output = Path.Combine(Path.GetTempPath(), "cropsim-research-mode-" + Guid.NewGuid().ToString("N"));
            var host = new GameObject("Research mode test");
            try
            {
                var controller = host.AddComponent<SimulationController>();
                controller.Panel = AssetDatabase.LoadAssetAtPath<PanelSettings>("Assets/CropSim/Settings/RuntimePanel.asset");
                const BindingFlags instance = BindingFlags.Instance | BindingFlags.NonPublic;
                var type = typeof(SimulationController);
                type.GetProperty(nameof(SimulationController.OutputDirectory)).SetValue(controller, output);
                type.GetMethod("SetupUi", instance).Invoke(controller, null);
                var root = host.GetComponent<UIDocument>().rootVisualElement;
                var legacy = root.Q<Button>("open-research").parent;
                Assert.That(legacy.style.display.value, Is.EqualTo(DisplayStyle.Flex));
                var selectMode = type.GetMethod("SetResearchVisible", instance);
                selectMode.Invoke(controller, new object[] { true });
                Assert.That(legacy.style.display.value, Is.EqualTo(DisplayStyle.None));
                var viewer = root.Q<ResearchPanel>("research-panel");
                // Research is an absolute overlay. Its containing document must follow the panel
                // after the in-flow sidebar is hidden, without setting a pixel width or height here.
                Assert.That(root.style.position.value, Is.EqualTo(Position.Absolute));
                foreach (StyleLength inset in new[] { root.style.left, root.style.top, root.style.right, root.style.bottom })
                {
                    Assert.That(inset.keyword, Is.EqualTo(StyleKeyword.Undefined));
                    Assert.That(inset.value.value, Is.Zero);
                }

                File.WriteAllText(invalid, "{\"format\":\"wrong-family\"}");
                var initial = viewer.ImportAsync(0, Fixture);
                while (!initial.IsCompleted) yield return null;
                Assert.That(initial.GetAwaiter().GetResult(), Is.True, viewer.Status);
                var run = viewer.RunFor(0);
                viewer.SelectDay(0);

                var failed = viewer.ImportAsync(0, invalid);
                while (!failed.IsCompleted) yield return null;
                Assert.That(failed.GetAwaiter().GetResult(), Is.False);
                Assert.That(viewer.Status, Does.Contain("load failed"));
                Assert.That(viewer.RunFor(0), Is.SameAs(run));
                Assert.That(viewer.Day, Is.Zero);

                var cancelled = viewer.ImportAsync(0, Fixture);
                viewer.CancelImport();
                while (!cancelled.IsCompleted) yield return null;
                Assert.That(cancelled.GetAwaiter().GetResult(), Is.False);
                Assert.That(viewer.Status, Does.Contain("cancelled"));
                Assert.That(viewer.RunFor(0), Is.SameAs(run));
                Assert.That(viewer.Day, Is.Zero);

                selectMode.Invoke(controller, new object[] { false });
                Assert.That(legacy.style.display.value, Is.EqualTo(DisplayStyle.Flex));
                Assert.That(viewer.style.display.value, Is.EqualTo(DisplayStyle.None));
                selectMode.Invoke(controller, new object[] { true });
                Assert.That(root.Q<ResearchPanel>("research-panel"), Is.SameAs(viewer));

                // A successful retry still uses the user's selected DAT.
                var retry = viewer.ImportAsync(0, Fixture);
                while (!retry.IsCompleted) yield return null;
                Assert.That(retry.GetAwaiter().GetResult(), Is.True, viewer.Status);
                Assert.That(viewer.Day, Is.Zero);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(host);
                File.Delete(invalid);
                if (Directory.Exists(output)) Directory.Delete(output, recursive: true);
            }
        }
    }
}
