using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using CropSim.Core;
using UnityEngine;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    internal sealed class ComparisonPanel : VisualElement
    {
        const string Calendar = "Calendar day", Emergence = "Days since emergence";
        readonly SimulationController _owner;
        readonly Toggle _enabled = new Toggle("Compare runs A and B");
        readonly VisualElement _controls = new VisualElement();
        readonly DropdownField _slot = new DropdownField("Selected run", new List<string> { "A", "B" }, 0);
        readonly DropdownField _alignment = new DropdownField("Align by", new List<string> { Calendar }, 0);
        readonly DropdownField _metric = new DropdownField("Aligned metric");
        readonly SliderInt _days = new SliderInt("Aligned day", 0, 0);
        readonly Label _a = Note(""), _b = Note(""), _data = Note("");
        readonly Label _axis = Note(""), _delta = Note("A green   B amber   B − A blue");
        readonly TextField _observationSeed = new TextField("Observation seed") { isDelayed = true };
        readonly Foldout _diffs = new Foldout { text = "Draft input differences", value = false };
        readonly ComparisonChart _values = new ComparisonChart(false), _deltas = new ComparisonChart(true);

        public ComparisonPanel(SimulationController owner)
        {
            _owner = owner;
            Add(_enabled);
            Add(_controls);
            _enabled.RegisterValueChangedCallback(change => _owner.SetComparisonMode(change.newValue));
            _slot.RegisterValueChangedCallback(change => _owner.SelectRun(change.newValue == "A" ? ComparisonSlot.A : ComparisonSlot.B));
            _alignment.RegisterValueChangedCallback(change => _owner.SetAlignment(change.newValue == Emergence ? ComparisonAlignment.Emergence : ComparisonAlignment.Chronological));
            _days.RegisterValueChangedCallback(change => _owner.ShowAlignedIndex(change.newValue));
            _metric.formatListItemCallback = ComparisonModel.MetricLabel;
            _metric.formatSelectedValueCallback = ComparisonModel.MetricLabel;
            _metric.RegisterValueChangedCallback(_ => ShowFrame());
            _observationSeed.RegisterValueChangedCallback(change => _owner.TryUi(() => _owner.SetObservationSeed(_owner.SelectedSlot, change.newValue)));

            // Stack label above field so long (Hungarian) labels and values are not truncated in the narrow sidebar.
            foreach (var field in new VisualElement[] { _slot, _alignment, _metric, _observationSeed }) field.style.flexDirection = FlexDirection.Column;
            _controls.Add(_slot);
            _controls.Add(Note("The selected run owns the editor, inspection and individual exports below."));
            _controls.Add(_a);
            _controls.Add(_b);
            _controls.Add(_alignment);
            _controls.Add(_days);
            var navigation = new VisualElement { style = { flexDirection = FlexDirection.Row, flexWrap = Wrap.Wrap } };
            navigation.Add(new Button(_owner.ToggleComparisonPlayback) { text = "Play / pause aligned days", style = { whiteSpace = WhiteSpace.Normal, flexShrink = 0 } });
            navigation.Add(new Button(() => _owner.ShowAlignedIndex(_owner.ComparisonIndex + 1)) { text = "Next aligned day", style = { whiteSpace = WhiteSpace.Normal, flexShrink = 0 } });
            _controls.Add(navigation);
            _controls.Add(_metric);
            _controls.Add(_axis);
            _controls.Add(_data);
            _values.style.height = 96;
            _deltas.style.height = 66;
            _controls.Add(_values);
            _controls.Add(_deltas);
            _controls.Add(_delta);

            var settings = new Foldout { text = "Comparison drafts and observation", value = false };
            var presets = new DropdownField("Exploratory contrast [D]", ScenarioPreset.Choices.Skip(1).Select(p => p.Label).Append("Ripe-fruit management").ToList(), 0);
            settings.Add(presets);
            settings.Add(Note("Apply a paired contrast from draft A. A supplies crop, model and the paired biological seed."));
            settings.Add(new Button(() => _owner.TryUi(() => _owner.ApplyContrast(presets.value))) { text = "Apply paired contrast" });
            settings.Add(new Button(() => _owner.TryUi(_owner.PairBiologicalSeeds)) { text = "Use A's biological seed in B" });
            settings.Add(new Button(() => _owner.TryUi(ShowDifferences)) { text = "Inspect draft input differences" });
            settings.Add(new Button(() => _owner.TryUi(ShowExecutedDifferences)) { text = "Inspect committed input differences" });
            settings.Add(_diffs);
            settings.Add(_observationSeed);
            settings.Add(Note("Optional uint64 for the selected run's TLS randomness. Blank uses the legacy biological-seed fallback."));
            _controls.Add(settings);

            var archive = new Foldout { text = "Paired files", value = false };
            var path = new TextField("Paired manifest path") { value = Path.Combine(_owner.OutputDirectory, "comparison", "comparison.json") };
            archive.Add(path);
            archive.Add(new Button(() => _owner.TryUi(() => _owner.SaveComparison(path.value))) { text = "Save both runs and paired manifest" });
            archive.Add(new Button(() => _owner.BeginLoadComparison(path.value)) { text = "Load paired comparison" });
            archive.Add(new Button(() => _owner.TryUi(() => _owner.ExportComparison(Path.GetDirectoryName(Path.GetFullPath(path.value))))) { text = "Export paired DOCX and aligned TSV" });
            _controls.Add(archive);
        }

        public void Refresh()
        {
            _enabled.SetValueWithoutNotify(_owner.Comparing);
            bool ready = !_owner.IsBusy && !_owner.Recording;
            _enabled.SetEnabled(ready);
            _controls.SetEnabled(ready);
            _controls.style.display = _owner.Comparing ? DisplayStyle.Flex : DisplayStyle.None;
            _slot.SetValueWithoutNotify(_owner.SelectedSlot.ToString());
            var reportA = _owner.ReportFor(ComparisonSlot.A);
            var reportB = _owner.ReportFor(ComparisonSlot.B);
            _a.text = RunLine("A", reportA);
            _b.text = RunLine("B", reportB);
            _alignment.choices = ComparisonModel.CanAlignEmergence(reportA, reportB) ? new List<string> { Calendar, Emergence } : new List<string> { Calendar };
            _alignment.SetValueWithoutNotify(_owner.Alignment == ComparisonAlignment.Emergence ? Emergence : Calendar);
            var metrics = ComparisonModel.Metrics(reportA, reportB);
            _metric.choices = metrics.Where(key => key != "biomass_g" || !metrics.Contains("fresh_biomass_g")).ToList();
            if (!_metric.choices.Contains(_metric.value)) _metric.SetValueWithoutNotify(_metric.choices.Contains("height_m") ? "height_m" : _metric.choices.FirstOrDefault());
            _observationSeed.SetValueWithoutNotify(_owner.ObservationSeedFor(_owner.SelectedSlot)?.ToString(CultureInfo.InvariantCulture) ?? "");
            _days.highValue = Math.Max(0, _owner.ComparisonFrames.Count - 1);
            ShowFrame();
        }

        public void ShowFrame()
        {
            var frames = _owner.ComparisonFrames;
            int index = _owner.ComparisonIndex;
            _days.SetValueWithoutNotify(index);
            string metric = _metric.value;
            var frame = index >= 0 && index < frames.Count ? frames[index] : null;
            _axis.text = frame == null ? "Run a draft or load a bundle to start playback."
                : ComparisonModel.AlignmentLabel(_owner.Alignment) + " · " + frame.Day.ToString(CultureInfo.InvariantCulture);
            _data.text = frame == null || string.IsNullOrEmpty(metric) ? ""
                : "A " + DayValue(frame.A, metric) + "\nB " + DayValue(frame.B, metric) + "\nB − A " + Number(frame.Delta(metric));
            _values.Bind(frames, metric, index);
            _deltas.Bind(frames, metric, index);
        }

        void ShowDifferences()
        {
            var comparison = _owner.CompareDrafts();
            ClearDifferences("Draft input differences");
            _diffs.Add(Note("A radiation " + (comparison.RadiationA ? "active" : "inactive in this profile")
                + " · B radiation " + (comparison.RadiationB ? "active" : "inactive in this profile")));
            _diffs.Add(Note("Draft requests, scenario fields and native parameters are shown. The comparison manifest retains complete inputs after a run."));
            AddDifferences(comparison.Differences);
        }

        void ShowExecutedDifferences()
        {
            var differences = _owner.CompareCommittedInputs();
            ClearDifferences("Committed native input differences");
            AddDifferences(differences);
        }

        void ClearDifferences(string title) { _diffs.Clear(); _diffs.text = title; }
        void AddDifferences(IReadOnlyList<InputDifference> differences)
        {
            if (differences.Count == 0) _diffs.Add(Note("No differences found."));
            foreach (var difference in differences)
                _diffs.Add(Note(difference.Path + "\nA " + Abbreviate(difference.A) + "\nB " + Abbreviate(difference.B)));
            _diffs.value = true;
        }

        static string RunLine(string name, RunReport report) => report == null ? name + " · No committed run"
            : name + " · " + report.Crop + " " + report.Variant + " · seed " + report.Seed.ToString(CultureInfo.InvariantCulture) + "\n" + ComparisonModel.EndLabel(report);
        static string Abbreviate(string value) => value == null ? "Unavailable" : value.Length <= 200 ? value : value.Substring(0, 197) + "…";
        static string DayValue(DaySummary summary, string metric) => summary == null ? "day unavailable" : "day " + summary.Day.ToString(CultureInfo.InvariantCulture) + " · " + Number(summary.Measurement(metric));
        static string Number(double? value) => value?.ToString("G7", CultureInfo.InvariantCulture) ?? "unavailable";
        static Label Note(string text) => new Label(text) { style = { fontSize = 11, whiteSpace = WhiteSpace.Normal, marginBottom = 3 } };
    }

    internal sealed class ComparisonChart : VisualElement
    {
        readonly bool _delta;
        IReadOnlyList<ComparisonFrame> _rows;
        string _metric;
        int _index;

        public ComparisonChart(bool delta) { _delta = delta; generateVisualContent += Draw; }
        public void Bind(IReadOnlyList<ComparisonFrame> rows, string metric, int index)
        {
            _rows = rows; _metric = metric; _index = index;
            MarkDirtyRepaint();
        }

        void Draw(MeshGenerationContext context)
        {
            if (_rows == null || _rows.Count == 0 || string.IsNullOrEmpty(_metric) || contentRect.width < 5 || contentRect.height < 5) return;
            var values = _delta ? _rows.Select(row => row.Delta(_metric)) : _rows.SelectMany(row => new[] { row.A?.Measurement(_metric), row.B?.Measurement(_metric) });
            var present = values.Where(value => value.HasValue).Select(value => value.Value).ToArray();
            if (present.Length == 0) return;
            double min = Math.Min(0, present.Min()), max = Math.Max(0, present.Max());
            if (max == min) max = min + 1;
            float w = contentRect.width - 4, h = contentRect.height - 4;
            float X(int index) => 2 + w * index / Math.Max(1, _rows.Count - 1);
            float Y(double value) => 2 + h * (float)((max - value) / (max - min));
            var painter = context.painter2D;
            painter.lineWidth = 1;
            painter.strokeColor = new Color(.30f, .43f, .56f);
            painter.BeginPath(); painter.MoveTo(new Vector2(2, Y(0))); painter.LineTo(new Vector2(w + 2, Y(0))); painter.Stroke();
            painter.BeginPath(); painter.MoveTo(new Vector2(X(_index), 2)); painter.LineTo(new Vector2(X(_index), h + 2)); painter.Stroke();

            void Curve(Func<ComparisonFrame, double?> select, Color color)
            {
                painter.strokeColor = color;
                painter.lineWidth = 2;
                painter.BeginPath();
                bool previous = false;
                for (int i = 0; i < _rows.Count; i++)
                {
                    var value = select(_rows[i]);
                    if (!value.HasValue) { previous = false; continue; }
                    var point = new Vector2(X(i), Y(value.Value));
                    if (previous) painter.LineTo(point);
                    else { painter.MoveTo(point); painter.LineTo(point + new Vector2(0, .8f)); }
                    previous = true;
                }
                painter.Stroke();
            }
            if (_delta) Curve(row => row.Delta(_metric), new Color(.47f, .74f, 1));
            else
            {
                Curve(row => row.A?.Measurement(_metric), new Color(.23f, .9f, .63f));
                Curve(row => row.B?.Measurement(_metric), new Color(1, .77f, .36f));
            }
        }
    }
}
