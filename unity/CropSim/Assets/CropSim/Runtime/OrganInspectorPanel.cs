using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using CropSim.Core;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    /// <summary>Read-only day inspection. The host supplies the run identity, frame and optional diagnostics.</summary>
    public sealed class OrganInspectorPanel : VisualElement
    {
        const string AllTypes = "All types";
        readonly OrganInspectionModel _model = new OrganInspectionModel();
        readonly Action<uint?> _onSelectionChanged;
        readonly Label _run = Note("Load a stored run to inspect its organs.", "organ-run");
        readonly Label _matchCount = Note("", "organ-match-count");
        readonly Label _selection = Note("Select an organ to inspect its stored traits.", "organ-selection");
        readonly Foldout _inspector = new Foldout { text = "Organ inspector", value = false };
        readonly TextField _search = new TextField("Find ID or type") { name = "organ-search" };
        readonly DropdownField _types = new DropdownField { name = "organ-types" };
        readonly ListView _list = new ListView { name = "organ-list", fixedItemHeight = 24, selectionType = SelectionType.Single };
        readonly VisualElement _values = new VisualElement { name = "organ-values" };
        readonly VisualElement _links = new VisualElement { name = "organ-links" };
        readonly Foldout _evidence = new Foldout { text = "Run parameter evidence", value = false, name = "organ-evidence" };
        readonly Foldout _events = new Foldout { text = "Stored day events", value = false, name = "organ-events" };
        readonly Button _showAll;
        readonly Button _clearSelection;
        readonly List<InspectedOrgan> _visible = new List<InspectedOrgan>();
        uint? _childrenOf;
        bool _refreshingList;

        public OrganInspectorPanel(Action<uint?> onSelectionChanged = null)
        {
            _onSelectionChanged = onSelectionChanged;
            name = "organ-inspector";
            Add(_inspector);
            _inspector.Add(_run);
            _inspector.Add(_search);
            _inspector.Add(_types);
            _inspector.Add(_matchCount);
            _inspector.Add(_list);
            _showAll = new Button(() => { _childrenOf = null; RefreshList(); }) { text = "Show all organs" };
            _inspector.Add(_showAll);
            _inspector.Add(_selection);
            _clearSelection = new Button(() => Select(null)) { text = "Clear selection" };
            _inspector.Add(_clearSelection);
            _inspector.Add(_links);
            _inspector.Add(_values);
            _inspector.Add(_evidence);
            _inspector.Add(_events);

            _list.style.height = 144;
            _list.style.marginBottom = 4;
            _list.makeItem = () => new Label { style = { paddingLeft = 4, paddingTop = 3 } };
            _list.bindItem = (item, index) => ((Label)item).text = Summary(_visible[index]);
            _list.itemsSource = _visible;
            _list.selectionChanged += items =>
            {
                if (_refreshingList) return;
                var selected = items.OfType<InspectedOrgan>().FirstOrDefault();
                if (selected != null) Select(selected.Id);
            };
            _search.RegisterValueChangedCallback(_ => RefreshList());
            _types.RegisterValueChangedCallback(_ => RefreshList());
            ClearRun();
        }

        public uint? SelectedId => _model.SelectedId;
        public uint? HighlightId => _model.HighlightId;

        public void Load(string runKey, JObject snapshot, JObject provenance = null, string runLabel = null)
        {
            bool newRun = !string.Equals(runKey, _model.RunKey, StringComparison.Ordinal);
            _model.Load(runKey, snapshot, provenance, runLabel);
            _run.text = $"{_model.RunLabel ?? "Stored run"} · day {_model.Day.Value.ToString(CultureInfo.InvariantCulture)}";
            if (!string.IsNullOrEmpty(_model.Stage)) _run.text += " · " + Humanize(_model.Stage);
            if (newRun) ResetFilters();
            RefreshTypes();
            RefreshList();
            RefreshDetails();
            RefreshEvents();
        }

        public void ClearRun()
        {
            _model.Clear();
            _run.text = "Load a stored run to inspect its organs.";
            ResetFilters();
            RefreshTypes();
            RefreshList();
            RefreshDetails();
            RefreshEvents();
        }

        public bool Select(uint? organId)
        {
            var previous = SelectedId;
            if (!_model.Select(organId)) return false;
            if (previous != SelectedId)
            {
                ReflectListSelection();
                RefreshDetails();
                _onSelectionChanged?.Invoke(SelectedId);
            }
            return true;
        }

        void ResetFilters()
        {
            _childrenOf = null;
            _search.SetValueWithoutNotify("");
            _types.SetValueWithoutNotify(AllTypes);
        }

        void RefreshTypes()
        {
            string current = _types.value ?? AllTypes;
            var choices = new List<string> { AllTypes };
            choices.AddRange(_model.Organs.Select(organ => organ.Type).Where(type => !string.IsNullOrEmpty(type))
                .Distinct(StringComparer.Ordinal).OrderBy(type => type, StringComparer.Ordinal));
            if (!choices.Contains(current)) choices.Add(current);
            _types.choices = choices;
            _types.SetValueWithoutNotify(current);
        }

        void RefreshList()
        {
            string filter = _types.value == AllTypes ? null : _types.value;
            _refreshingList = true;
            try
            {
                _list.SetSelectionWithoutNotify(Array.Empty<int>());
                _visible.Clear();
                _visible.AddRange(_model.Search(_search.value, filter, _childrenOf));
                _list.RefreshItems();
                ReflectListSelection();
            }
            finally { _refreshingList = false; }
            var count = _visible.Count.ToString(CultureInfo.InvariantCulture);
            _matchCount.text = _childrenOf.HasValue ? $"{count} children of {Id(_childrenOf.Value)}" : $"{count} matching organs";
            _showAll.style.display = _childrenOf.HasValue ? DisplayStyle.Flex : DisplayStyle.None;
            _search.SetEnabled(_model.Day.HasValue);
            _types.SetEnabled(_model.Day.HasValue);
        }

        void ReflectListSelection()
        {
            int index = _visible.FindIndex(organ => organ.Id == SelectedId);
            _list.SetSelectionWithoutNotify(index < 0 ? Array.Empty<int>() : new[] { index });
        }

        void RefreshDetails()
        {
            _links.Clear();
            _values.Clear();
            _evidence.Clear();
            _clearSelection.style.display = SelectedId.HasValue ? DisplayStyle.Flex : DisplayStyle.None;
            var organ = _model.Selected;
            _evidence.style.display = organ == null ? DisplayStyle.None : DisplayStyle.Flex;
            if (organ == null)
            {
                _selection.text = _model.SelectionState switch
                {
                    OrganSelectionState.NotBornYet => $"{Id(SelectedId.Value)} is not born yet · birth day {_model.KnownBirthDay.Value.ToString(CultureInfo.InvariantCulture)}",
                    OrganSelectionState.Absent => $"{Id(SelectedId.Value)} is unavailable in this stored day.",
                    _ => "Select an organ to inspect its stored traits."
                };
                return;
            }

            _selection.text = Summary(organ);
            _links.Add(Note(organ.MeshClass.HasValue
                ? "Mesh/TLS class " + organ.MeshClass.Value.ToString(CultureInfo.InvariantCulture) : "Mesh/TLS class unknown"));
            var parent = organ.ParentId.HasValue ? _model.Find(organ.ParentId.Value) : null;
            if (parent != null)
                _links.Add(new Button(() => { ResetFilters(); RefreshList(); Select(parent.Id); }) { text = "Parent " + Summary(parent), name = "organ-parent" });
            else
                _links.Add(Note(organ.ParentId == 0 ? "No botanical parent in the stored graph" : "Parent unknown"));
            var children = _model.Children(organ.Id);
            if (children.Count > 0)
                _links.Add(new Button(() => { ResetFilters(); _childrenOf = organ.Id; RefreshList(); })
                    { text = "Show children (" + children.Count.ToString(CultureInfo.InvariantCulture) + ")", name = "organ-children" });

            string origin = organ.Presence == OrganPresence.Removed || organ.Presence == OrganPresence.Harvested
                || organ.Presence == OrganPresence.RemovedAndHarvested ? "Stored organ history" : "Stored simulation traits";
            _values.Add(Note(origin, "organ-trait-origin"));
            _values.Add(Note("Birth day " + (organ.BirthDay?.ToString(CultureInfo.InvariantCulture) ?? "unknown")));
            _values.Add(Note("Developmental age " + Quantity(organ.DevelopmentAge, "reference days at 20 °C")));
            if (_model.IsSenescentDisplay(organ)) _values.Add(Note("Senescent tint [D] · still attached"));
            if (organ.IsFoliage)
            {
                _values.Add(Note("Lamina area " + Quantity(organ.LeafAreaM2, "m²")));
                _values.Add(Note("Expansion " + Percentage(organ.Growth)));
            }
            _values.Add(Note("Fresh mass " + Quantity(organ.FreshMassG, "g fresh"), "organ-fresh-mass"));
            _values.Add(Note("Dry mass " + Quantity(organ.DryMassGdm, "gDM"), "organ-dry-mass"));
            if (organ.HasMaturity) _values.Add(Note("Maturity " + Percentage(organ.Maturity)));
            _values.Add(Note("Start " + Coordinates(organ.Start) + " · end " + Coordinates(organ.End)));
            _values.Add(Note("Stored radius " + Quantity(organ.RadiusM, "m") + " · "
                + (organ.IsFoliage ? "potential width " : "stored width ") + Quantity(organ.WidthM, "m")));
            _values.Add(Note("Synthetic scan estimates use sampled returns."));
            if (_model.Crop == "tomato" && (organ.Type == "leaf" || organ.Type == "flower" || organ.Type == "fruit"))
                _values.Add(Note("Rendered shape details [D] share this organ ID."));

            var evidence = _model.Evidence(organ).ToArray();
            if (evidence.Length == 0) _evidence.Add(Note("Parameter evidence unavailable for this organ."));
            foreach (var record in evidence)
            {
                string confidence = record.Confidence switch { "M" => "Mapped [M]", "L" => "Located [L]", "E" => "Estimate [E]", "D" => "Design [D]", _ => "Unknown [?]" };
                string text = confidence + " · " + Humanize(record.Key);
                if (record.References.Count > 0) text += " · " + string.Join(", ", record.References);
                else if (record.Confidence == "M") text += " · citation unavailable";
                if (!string.IsNullOrWhiteSpace(record.Note)) text += "\n" + record.Note;
                _evidence.Add(Note(text));
            }
        }

        void RefreshEvents()
        {
            _events.Clear();
            _events.style.display = _model.Day.HasValue ? DisplayStyle.Flex : DisplayStyle.None;
            string stop = string.IsNullOrEmpty(_model.StopReason) ? "No stop reason recorded" : "Stop reason · " + Humanize(_model.StopReason);
            _events.Add(Note(stop, "organ-stop"));
            if (_model.Events.Count == 0) _events.Add(Note("No events recorded for this day."));
            foreach (var entry in _model.Events)
            {
                string text = entry.Kind == "management" ? "Management · " + Humanize(entry.Action) : Humanize(entry.Kind);
                if (entry.Id != null) text += " · " + entry.Id;
                if (entry.Phase != null) text += " · " + Humanize(entry.Phase);
                if (entry.TargetOrganId.HasValue) text += " · " + Id(entry.TargetOrganId.Value);
                else if (entry.TargetKind != null) text += " · " + Humanize(entry.TargetKind);
                if (entry.AffectedOrganIds.Count > 0)
                {
                    string ids = string.Join(", ", entry.AffectedOrganIds.Take(6).Select(Id));
                    string remaining = entry.AffectedOrganIds.Count > 6
                        ? " and " + (entry.AffectedOrganIds.Count - 6).ToString(CultureInfo.InvariantCulture) + " more" : "";
                    text += "\nAffected " + ids + remaining;
                }
                if (entry.FreshMassG.HasValue || entry.DryMassGdm.HasValue)
                    text += "\n" + Quantity(entry.FreshMassG, "g fresh") + " · " + Quantity(entry.DryMassGdm, "gDM");
                _events.Add(Note(text));
            }
        }

        static Label Note(string text, string name = null) => new Label(text)
        {
            name = name ?? "", style = { fontSize = 11, whiteSpace = WhiteSpace.Normal, marginBottom = 2 }
        };
        static string Summary(InspectedOrgan organ) => Id(organ.Id) + " · " + Humanize(organ.Type) + " · " + PresenceText(organ.Presence);
        static string Id(uint id) => "#" + id.ToString(CultureInfo.InvariantCulture);
        static string Humanize(string text) => (text ?? "unknown").Replace('_', ' ');
        static string PresenceText(OrganPresence presence) => presence switch
        {
            OrganPresence.Attached => "Attached", OrganPresence.Removed => "Removed", OrganPresence.Harvested => "Harvested",
            OrganPresence.RemovedAndHarvested => "Removed and harvested", _ => "Status unknown"
        };
        static string Decimal(double value) => value.ToString("G7", CultureInfo.InvariantCulture);
        static string Quantity(double? value, string unit) => value.HasValue ? Decimal(value.Value) + " " + unit : "unknown";
        static string Percentage(double? value) => value.HasValue ? Decimal(value.Value * 100) + "%" : "unknown";
        static string Coordinates(OrganPosition? value) => value.HasValue
            ? $"({Decimal(value.Value.X)}, {Decimal(value.Value.Y)}, {Decimal(value.Value.Z)}) m" : "unknown";
    }
}
