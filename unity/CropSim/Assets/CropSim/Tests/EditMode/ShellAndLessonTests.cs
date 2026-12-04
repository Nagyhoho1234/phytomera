using System;
using System.IO;
using System.Linq;
using System.Reflection;
using CropSim.Core;
using CropSim.Native;
using CropSim.Runtime;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;

namespace CropSim.Tests
{
    public sealed class ShellAndLessonTests
    {
        static string Data => Path.Combine(NativePaths.RepoRoot, "data");
        static string Examples => Path.Combine(NativePaths.RepoRoot, "examples", "single-plant");

        static int Sentences(string text) => System.Text.RegularExpressions.Regex.Split(text, @"(?<!\d)[.?!]\s+").Count(part => part.Length > 0); // Hungarian ordinals such as "45. nap" do not end a sentence

        [Test]
        public void ProfilesIncludeResearchAndReserveYieldWithTooltip()
        {
            var codes = ShellModel.Profiles.Select(p => p.Code).ToArray();
            Assert.That(codes, Is.EqualTo(new[] { "F", "B", "S", "W4", "Y" }));
            var y = ShellModel.ByCode("Y");
            Assert.That(y.Enabled, Is.True);
            Assert.That(y.NativeProfileId, Is.EqualTo("yield-vanthoor-botanical"));
            Assert.That(ShellModel.CodeForNative("yield-vanthoor-fractal"), Is.EqualTo("Y"));
            Assert.That(ShellModel.ByCode("W4").Research, Is.True);
            Assert.That(ShellModel.CodeForNative("reduced-dm"), Is.EqualTo("S"));
            Assert.That(ShellModel.CodeForNative("fractal-anchored"), Is.EqualTo("F"));
            Assert.That(ShellModel.CodeForNative("botanical"), Is.EqualTo("B"));
        }

        [Test]
        public void CatalogHasSixToEightHonestBilingualLessons()
        {
            Assert.That(LessonCatalog.All.Count, Is.InRange(6, 9));
            Assert.That(LessonCatalog.All.Select(l => l.Id).Distinct().Count(), Is.EqualTo(LessonCatalog.All.Count));
            foreach (var lesson in LessonCatalog.All)
            {
                Assert.That(Sentences(lesson.BodyEn), Is.InRange(3, 5), lesson.Id + " EN");
                Assert.That(Sentences(lesson.BodyHu), Is.InRange(3, 5), lesson.Id + " HU");
                Assert.That(lesson.BodyStatesLimit("en"), Is.True, lesson.Id);
                Assert.That(lesson.BodyStatesLimit("hu"), Is.True, lesson.Id);
                Assert.That(lesson.Camera.Evaluate(0).Azimuth, Is.Not.EqualTo(lesson.Camera.Evaluate(1).Azimuth), lesson.Id);
            }
        }

        [Test]
        public void EveryLessonRunResolvesToANativeRequest()
        {
            foreach (var lesson in LessonCatalog.All)
                foreach (var run in new[] { lesson.A, lesson.B })
                {
                    var request = LessonCatalog.Build(run, Data, Examples);
                    Assert.That(request.InputJson, Does.Contain("\"template\""), lesson.Id);
                }
            var maize = ScenarioModel.Parse(LessonCatalog.Build(LessonCatalog.ById("tomato-maize").B, Data, Examples).InputJson);
            Assert.That(maize.Crop, Is.EqualTo("maize"));
            var keep = ScenarioModel.Parse(LessonCatalog.Build(LessonCatalog.ById("ripe-fruit").B, Data, Examples).InputJson);
            Assert.That(keep.CropOption("harvest"), Is.EqualTo("keep_ripe"));
            Assert.Throws<ArgumentException>(() => LessonCatalog.ById("missing"));
        }

        [Test]
        public void CameraPathInterpolatesBetweenKeys()
        {
            var path = new CameraPath(new CameraKey(0, 0, 10, 3), new CameraKey(1, 90, 30, 2));
            Assert.That(path.Evaluate(0).Azimuth, Is.EqualTo(0).Within(1e-4));
            Assert.That(path.Evaluate(1).Distance, Is.EqualTo(2).Within(1e-4));
            Assert.That(path.Evaluate(.5f).Azimuth, Is.EqualTo(45).Within(1e-3));
            Assert.That(path.Evaluate(-5).Azimuth, Is.EqualTo(0).Within(1e-4));
        }

        [Test]
        public void ShellOffersPickersLessonsAndReservedYieldSlot()
        {
            string output = Path.Combine(Path.GetTempPath(), "cropsim-shell-" + Guid.NewGuid().ToString("N"));
            var host = new GameObject("Shell test");
            try
            {
                var controller = host.AddComponent<SimulationController>();
                controller.Panel = AssetDatabase.LoadAssetAtPath<PanelSettings>("Assets/CropSim/Settings/RuntimePanel.asset");
                const BindingFlags instance = BindingFlags.Instance | BindingFlags.NonPublic;
                var type = typeof(SimulationController);
                type.GetProperty(nameof(SimulationController.OutputDirectory)).SetValue(controller, output);
                type.GetMethod("SetupUi", instance).Invoke(controller, null);
                var root = host.GetComponent<UIDocument>().rootVisualElement;
                Assert.That(root.Q("shell-bar"), Is.Not.Null);
                Assert.That(root.Q("shell-playback"), Is.Not.Null);
                Assert.That(root.Q<Picker>("shell-crop"), Is.Not.Null);
                Assert.That(root.Q<Picker>("shell-scenario"), Is.Not.Null);
                var lessons = root.Q<Picker>("shell-lessons");
                Assert.That(lessons.Choices.Count, Is.EqualTo(LessonCatalog.All.Count));
                foreach (string code in new[] { "F", "B", "S", "W4", "Y" }) Assert.That(root.Q<Button>("shell-profile-" + code).enabledSelf, Is.True, code);
                Assert.That(root.Q("expert-section"), Is.Not.Null, "Expert section holds the advanced controls.");

                // Selecting F/B/S edits the draft; W4 opens the research panel inside the same shell; Y is inert.
                controller.SelectProfile("F");
                Assert.That(controller.ActiveProfile, Is.EqualTo("F"));
                controller.SelectProfile("S");
                Assert.That(controller.ActiveProfile, Is.EqualTo("S"));
                controller.SelectCrop("maize");
                Assert.That(controller.CurrentCrop, Is.EqualTo("maize"));
                controller.SelectProfile("Y");
                Assert.That(controller.ActiveProfile, Is.EqualTo("Y"));
                Assert.That(controller.CurrentCrop, Is.EqualTo("tomato"), "Y is tomato only.");
                controller.SelectCrop("maize");
                Assert.That(controller.ActiveProfile, Is.EqualTo("B"), "Another crop leaves the coupled yield profile.");
                controller.SelectProfile("W4");
                Assert.That(controller.ActiveProfile, Is.EqualTo("W4"));
                var research = root.Q<ResearchPanel>("research-panel");
                Assert.That(research, Is.Not.Null);
                Assert.That(root.Q("shell-bar").parent, Is.SameAs(root), "The shell bar stays above the research panel.");
                controller.SelectProfile("B");
                Assert.That(controller.ActiveProfile, Is.EqualTo("B"));
                Assert.That(research.style.display.value, Is.EqualTo(DisplayStyle.None));
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(host);
                if (Directory.Exists(output)) Directory.Delete(output, recursive: true);
            }
        }
    }
}
