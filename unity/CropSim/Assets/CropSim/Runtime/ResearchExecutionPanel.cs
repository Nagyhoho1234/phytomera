using System;
using System.IO;
using CropSim.Core;
using CropSim.Native;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    internal sealed class ResearchExecutionPanel : Foldout
    {
        readonly VisualElement _scenarioControls = new VisualElement();
        readonly TextField _path = new TextField("Scenario JSON path") { name = "research-scenario-path" };
        readonly TextField _day = new TextField("Target DAT") { name = "research-scenario-day", value = "1" };
        readonly Button _cancel;
        readonly bool _available;

        internal ResearchExecutionPanel(Action<string, string> run, Action cancel, string runtimeDirectory)
        {
            name = "research-execution-settings";
            text = "Run a research scenario";
            value = false;
            AddToClassList("research-section");
            _available = !string.IsNullOrEmpty(runtimeDirectory)
                && File.Exists(Path.Combine(runtimeDirectory, ResearchExecutionRuntime.ExecutableName))
                && File.Exists(Path.Combine(runtimeDirectory, ResearchExecutionRuntime.LibraryName));
            Add(Note(_available
                ? "Choose a W4 whole-plant or controlled scenario JSON. Target DAT is limited to 0–"
                    + ResearchExecution.MaximumInteractiveDay + " and the supplied forcing. Fine optical depths can take longer."
                : "The verified native research runtime is unavailable in this installation."));
#if UNITY_EDITOR
            if (!_available)
                Add(Note("Set " + ResearchExecutionRuntime.EditorDirectoryVariable + " to the verified research runtime directory."));
#endif
            Add(_scenarioControls);
            _scenarioControls.Add(_path);
            var examples = new VisualElement();
            examples.AddToClassList("research-actions");
            AddExample(examples, "Use whole-plant example", "w4_plant_v1.json");
            AddExample(examples, "Use controlled example", "w4_controlled_v1.json");
            _scenarioControls.Add(examples);
            _scenarioControls.Add(_day);
            var start = new Button(() => run(_path.value, _day.value))
                { text = "Run native research scenario", name = "research-start-native" };
            start.AddToClassList("cropsim-primary");
            _scenarioControls.Add(start);
            _cancel = new Button(cancel) { text = "Cancel research run", name = "research-cancel-native" };
            Add(_cancel);
            SetBusy(false, false);
        }

        internal static string RuntimeDirectory()
        {
#if UNITY_EDITOR
            return Environment.GetEnvironmentVariable(ResearchExecutionRuntime.EditorDirectoryVariable);
#else
            return Path.Combine(NativePaths.ProjectRoot, ResearchExecutionRuntime.DirectoryName);
#endif
        }

        internal void SetBusy(bool importing, bool executing)
        {
            _scenarioControls.SetEnabled(_available && !importing && !executing);
            _cancel.style.display = executing ? DisplayStyle.Flex : DisplayStyle.None;
            _cancel.SetEnabled(executing);
        }

        internal void MarkCancelling() => _cancel.SetEnabled(false);

        void AddExample(VisualElement row, string label, string filename)
        {
#if UNITY_EDITOR
            string root = NativePaths.RepoRoot;
#else
            string root = NativePaths.ProjectRoot;
#endif
            string example = Path.Combine(root, "examples", "research", filename);
            if (File.Exists(example)) row.Add(new Button(() => _path.value = example) { text = label });
        }

        static Label Note(string message) => new Label(message)
            { enableRichText = false, style = { whiteSpace = WhiteSpace.Normal } };
    }
}
