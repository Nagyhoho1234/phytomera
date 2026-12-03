using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using CropSim.Core;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    internal sealed class ResearchContinuationPanel : Foldout
    {
        const long MiB = 1024 * 1024;
        readonly VisualElement _controls = new VisualElement();
        readonly DropdownField _source = new DropdownField("Checkpoint", new List<string> { "Run A", "Run B" }, 0)
            { name = "research-checkpoint-slot" };
        readonly TextField _target = new TextField("Target DAT") { name = "research-checkpoint-day" };
        readonly Label _summary = Note("", "research-checkpoint-summary");
        readonly Label _admission = Note("", "research-checkpoint-admission");
        readonly Button _start;
        readonly Button _cancel;
        readonly string _outputDirectory;
        readonly bool _available;
        ResearchRun _checkpoint;
        IReadOnlyList<ResearchRun> _runs;
        bool _busy;
        string _launchIssue;

        internal ResearchContinuationPanel(Action<int, string> run, Action cancel, string runtimeDirectory,
            string outputDirectory)
        {
            _outputDirectory = outputDirectory;
            _available = !string.IsNullOrEmpty(runtimeDirectory)
                && File.Exists(Path.Combine(runtimeDirectory, ResearchExecutionRuntime.ExecutableName))
                && File.Exists(Path.Combine(runtimeDirectory, ResearchExecutionRuntime.LibraryName));
            name = "research-continuation-settings";
            text = "Continue a checkpoint";
            value = false;
            AddToClassList("research-section");
            Add(Note("Replay the embedded scenario from transplant and extend its committed record through a later DAT.", null));
            Add(_controls);
            _controls.Add(_source);
            _controls.Add(_summary);
            _controls.Add(_target);
            _controls.Add(_admission);
            _start = new Button(() => run(_source.index, _target.value))
                { text = "Continue checkpoint", name = "research-continue-native" };
            _start.AddToClassList("cropsim-primary");
            _controls.Add(_start);
            _cancel = new Button(cancel) { text = "Cancel continuation", name = "research-cancel-continuation" };
            Add(_cancel);
            _source.RegisterValueChangedCallback(_ => SelectSource());
            _target.RegisterValueChangedCallback(_ => ValidateTarget());
            SelectSource();
            SetBusy(false, false);
        }

        internal void Refresh(IReadOnlyList<ResearchRun> runs)
        {
            _runs = runs;
            if (runs[_source.index] == null && runs[1 - _source.index] != null)
                _source.SetValueWithoutNotify(_source.choices[1 - _source.index]);
            SelectSource();
        }

        void SelectSource()
        {
            var checkpoint = _runs?[_source.index];
            string issue = ResearchExecution.ContinuationIssue(checkpoint);
            _launchIssue = issue;
            if (checkpoint == null)
                _summary.text = "Select a slot with an imported checkpoint.";
            else
            {
                var metadata = checkpoint.Metadata;
                long? free = ResearchExecution.AvailableStagingBytes(_outputDirectory);
                long reserved = ResearchExecution.ContinuationScratchBytes(checkpoint);
                _summary.text = $"Source DAT {metadata.CommittedDay} · Forcing horizon {metadata.ForcingHorizon} · Optical depth {metadata.SubdivisionDepth}"
                    + $"\nSource SHA-256 {metadata.FileSha256}"
                    + $"\nCheckpoint limits {ResearchExecution.MaximumCheckpointStoredGzipBytes / MiB} MiB stored gzip, "
                    + $"{ResearchExecution.MaximumCheckpointDecodedBytes / MiB} MiB decoded or raw, through optical depth {ResearchExecution.MaximumCheckpointDepth}."
                    + $"\nStaging space {(free.HasValue ? (free.Value / MiB).ToString("N0", CultureInfo.InvariantCulture) + " MiB free" : "free space unavailable")}. "
                    + $"Requires {((reserved + MiB - 1) / MiB).ToString("N0", CultureInfo.InvariantCulture)} MiB including the raw result allowance.";
                if (_launchIssue == null && free.HasValue && free.Value < reserved)
                    _launchIssue = "There is insufficient free space for this checkpoint job.";
            }
            if (!ReferenceEquals(_checkpoint, checkpoint) && checkpoint != null && issue == null)
                _target.SetValueWithoutNotify((checkpoint.Metadata.CommittedDay + 1).ToString(CultureInfo.InvariantCulture));
            _checkpoint = checkpoint;
            ValidateTarget();
        }

        void ValidateTarget()
        {
            string issue = !_available ? "The verified native research runtime is unavailable in this installation." : _launchIssue;
            if (issue == null)
            {
                int minimum = _checkpoint.Metadata.CommittedDay + 1;
                int maximum = ResearchExecution.MaximumContinuationDay(_checkpoint);
                string range = $"Eligible target DAT {minimum}–{maximum}.";
                if (!int.TryParse(_target.value?.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out int target)
                    || target < minimum || target > maximum)
                    issue = "Enter a valid continuation target. " + range;
                _admission.text = issue ?? range;
            }
            else _admission.text = issue;
            _start.SetEnabled(!_busy && issue == null);
        }

        internal void SetBusy(bool busy, bool continuing)
        {
            _busy = busy;
            _controls.SetEnabled(!busy);
            _cancel.style.display = continuing ? DisplayStyle.Flex : DisplayStyle.None;
            _cancel.SetEnabled(continuing);
            ValidateTarget();
        }

        internal void MarkCancelling() => _cancel.SetEnabled(false);

        static Label Note(string text, string name) => new Label(text)
            { name = name, enableRichText = false, style = { whiteSpace = WhiteSpace.Normal } };
    }
}
