using System;
using System.Collections.Generic;
using System.IO;
using CropSim.Core;
using CropSim.Native;
using UnityEngine;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    internal sealed class ResearchExecutionPanel : Foldout
    {
        readonly TextField _path = new TextField("Scenario JSON path") { name = "research-scenario-path" };
        readonly TextField _day = new TextField("Target DAT") { name = "research-scenario-day", value = "1" };
        readonly Label _filePreflight = Note("");
        readonly Button _cancel;
        readonly Button _start;
        readonly ResearchDraftEditor _editor;
        readonly bool _available;
        readonly string _output;
        ResearchScenarioDraft _fileScenario;

        internal ResearchExecutionPanel(Action<string, string> run, Action cancel, string runtimeDirectory,
            string outputDirectory = null, Func<IReadOnlyList<ResearchRun>> committedRuns = null,
            Action<string, string, string> runSnapshot = null)
        {
            name = "research-execution-settings";
            text = "Run a research scenario";
            value = false;
            AddToClassList("research-section");
            _output = outputDirectory ?? Path.Combine(Application.persistentDataPath, "research");
            _available = !string.IsNullOrEmpty(runtimeDirectory)
                && File.Exists(Path.Combine(runtimeDirectory, ResearchExecutionRuntime.ExecutableName))
                && File.Exists(Path.Combine(runtimeDirectory, ResearchExecutionRuntime.LibraryName));
            if (!_available)
                Add(Note("The verified native research runtime is unavailable. You can still open, edit and save drafts."));
#if UNITY_EDITOR
            if (!_available)
                Add(Note("Set " + ResearchExecutionRuntime.EditorDirectoryVariable + " to the verified research runtime directory."));
#endif
            Add(_path);
            var examples = new VisualElement();
            examples.AddToClassList("research-actions");
            AddExample(examples, "Use whole-plant example", "w4_plant_v1.json");
            AddExample(examples, "Use controlled example", "w4_controlled_v1.json");
            Add(examples);
            Add(_day);
            _day.tooltip = "Days after transplant. DAT 0 is the initialized transplant.";
            _filePreflight.name = "research-file-preflight";
            Add(_filePreflight);
            _path.isDelayed = true;
            _path.RegisterValueChangedCallback(_ => RefreshFilePreflight(reread: true));
            _day.RegisterValueChangedCallback(_ => RefreshFilePreflight());
            RefreshFilePreflight();
            _start = new Button(() =>
            {
                RefreshFilePreflight(reread: true);
                if (!_editor.TryStartProtectedPath(_path.value)) run(_path.value, _day.value);
            })
                { text = "Run native research scenario", name = "research-start-native" };
            Add(_start);
            _cancel = new Button(cancel) { text = "Cancel research run", name = "research-cancel-native" };
            Add(_cancel);
            string examplesDirectory = ExamplesDirectory();
            string catalog = Path.Combine(Application.streamingAssetsPath, "research", ResearchControlledCatalog.DirectoryName);
            if (!File.Exists(Path.Combine(catalog, ResearchControlledCatalog.ManifestName)))
                catalog = Path.Combine(examplesDirectory, ResearchControlledCatalog.DirectoryName);
            _editor = new ResearchDraftEditor(_path, _day,
                Path.Combine(examplesDirectory, "w4_plant_v1.json"), catalog, _output, committedRuns, runSnapshot);
            Add(_editor);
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
            bool idle = !importing && !executing;
            _start.SetEnabled(_available && idle);
            _path.SetEnabled(idle);
            _day.SetEnabled(idle);
            _editor.SetRunAvailable(_available && idle);
            _cancel.style.display = executing ? DisplayStyle.Flex : DisplayStyle.None;
            _cancel.SetEnabled(executing);
        }

        internal void MarkCancelling() => _cancel.SetEnabled(false);

        internal void RefreshCommittedRuns() => _editor.RefreshCommittedRuns();

        void RefreshFilePreflight(bool reread = false)
        {
            if (reread)
            {
                _fileScenario = null;
                try
                {
                    if (!string.IsNullOrWhiteSpace(_path.value))
                        _fileScenario = ResearchScenarioDraft.Open(NormalizeScenarioPath(_path.value));
                }
                catch (Exception error) when (error is IOException || error is InvalidDataException
                    || error is ArgumentException || error is UnauthorizedAccessException || error is FormatException)
                {
                    // This preview is optional. The uninspected file still goes through native validation.
                }
            }
            _filePreflight.text = ResearchDraftEditor.Preflight(_fileScenario, _day.value, _output);
        }

        internal static string NormalizeScenarioPath(string enteredPath) => Path.GetFullPath(enteredPath.Trim().Trim('"'));

        void AddExample(VisualElement row, string label, string filename)
        {
            string example = Path.Combine(ExamplesDirectory(), filename);
            if (File.Exists(example)) row.Add(new Button(() => _path.value = example) { text = label });
        }

        internal static string ExamplesDirectory()
        {
#if UNITY_EDITOR
            string root = NativePaths.RepoRoot;
#else
            string root = NativePaths.ProjectRoot;
#endif
            return Path.Combine(root, "examples", "research");
        }

        static Label Note(string message) => new Label(message)
            { enableRichText = false, style = { whiteSpace = WhiteSpace.Normal } };
    }
}
