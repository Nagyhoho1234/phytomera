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
    internal sealed partial class ResearchDraftEditor : VisualElement
    {
        static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;
        static readonly string[] EventKinds = { "prune_leaf", "thin_fruit", "harvest_ripe_fruit" };
        const string NativeDepth = "Native default (1)";
        const string NoCandidate = "Choose an eligible organ";
        const string NoSavedDrafts = "No saved drafts";
        readonly TextField _path;
        readonly TextField _target;
        readonly string _templatePath;
        readonly string _catalogDirectory;
        readonly string _outputDirectory;
        readonly string _draftsDirectory;
        readonly Func<IReadOnlyList<ResearchRun>> _committedRuns;
        readonly Action<string, string, string> _run;
        readonly Label _status = Note("research-draft-status");
        readonly Label _identity = Note("research-draft-identity");
        readonly Label _saved = Note("research-draft-saved");
        readonly Label _preflight = Note("research-draft-preflight");
        readonly Label _prefix = Note("research-draft-prefix");
        readonly Label _initialFeedback = Feedback("research-draft-initial-error");
        readonly Label _forcingFeedback = Feedback("research-draft-forcing-error");
        readonly Label _managementFeedback = Feedback("research-draft-management-error");
        readonly Label _saveFeedback = Feedback("research-draft-save-error");
        readonly VisualElement _form = new VisualElement();
        readonly VisualElement _initial = new VisualElement();
        readonly VisualElement _forcing = new VisualElement();
        readonly VisualElement _intervalRows = new VisualElement();
        readonly VisualElement _events = new VisualElement();
        readonly VisualElement _eventRows = new VisualElement();
        readonly Foldout _preview = Section("Affected forcing rows", "research-draft-forcing-preview");
        readonly Foldout _provenance = Section("Input provenance for the selected DAT", "research-draft-provenance");
        readonly DropdownField _dat = Choice("Edit or inspect DAT", "research-draft-dat", new[] { "1" });
        readonly TextField _first = Field("Apply from DAT", "research-draft-first-dat", "1");
        readonly TextField _last = Field("Apply through DAT", "research-draft-last-dat", "1");
        readonly TextField _name = Field("Draft name", "research-draft-name");
        readonly DropdownField _savedDrafts = Choice("Saved drafts", "research-draft-saved-list", new[] { NoSavedDrafts });
        readonly DropdownField _case = Choice("Case", "research-controlled-case", Array.Empty<string>());
        readonly DropdownField _depth = Choice("Optical depth", "research-controlled-depth", new[] { "1", "4", "5" });
        readonly List<IntervalRow> _intervals = new List<IntervalRow>();
        readonly List<EventRow> _eventItems = new List<EventRow>();
        readonly Button _save;
        readonly Button _start;
        readonly Button _discard;
        readonly Button _reopen;
        ResearchScenarioDraft _draft;
        ResearchSavedDraft _snapshot;
        ResearchControlledCatalog _catalog;
        Func<ResearchScenarioDraft> _reload;
        ResearchDay _priorClose;
        bool _initialDirty;
        bool _forcingDirty;
        bool _eventsDirty;
        bool _needsSave;
        bool _canRun;
        TextField _temperature;
        Toggle _applyTemperature;
        Toggle _applyLight;

        internal ResearchDraftEditor(TextField path, TextField target, string templatePath, string catalogDirectory,
            string outputDirectory, Func<IReadOnlyList<ResearchRun>> committedRuns, Action<string, string, string> run)
        {
            name = "research-draft-editor";
            AddToClassList("research-draft-editor");
            var sheet = Resources.Load<StyleSheet>("ResearchDraftEditor");
            if (sheet != null) styleSheets.Add(sheet);
            _path = path;
            _target = target;
            _templatePath = templatePath;
            _catalogDirectory = catalogDirectory;
            _outputDirectory = outputDirectory;
            _draftsDirectory = Path.Combine(outputDirectory, "research-drafts");
            _committedRuns = committedRuns;
            _run = run;

            var actions = Actions();
            actions.Add(Button("New whole-plant draft", "research-draft-new",
                () => Navigate(() => ResearchScenarioDraft.NewWholePlant(_templatePath), true)));
            actions.Add(Button("Open scenario JSON", "research-draft-open", () =>
            {
                string source = _path.value;
                Navigate(() => ResearchScenarioDraft.Open(ResearchExecutionPanel.NormalizeScenarioPath(source)));
            }));
            Add(actions);
            Add(BuildCatalog());
            var savedFiles = Section("Reopen a saved draft", "research-draft-reopen-settings");
            savedFiles.Add(_savedDrafts);
            _reopen = Button("Reopen selected draft", "research-draft-reopen", () =>
            {
                string source = Path.Combine(_draftsDirectory, _savedDrafts.value, "scenario.json");
                Navigate(() => ResearchScenarioDraft.Open(source));
            });
            _reopen.SetEnabled(false);
            savedFiles.Add(_reopen);
            savedFiles.RegisterValueChangedCallback(change =>
            {
                if (change.target == savedFiles && change.newValue) Try(RefreshSavedDrafts);
            });
            Add(savedFiles);

            _status.AddToClassList("research-status");
            SetStatus("");
            Add(_status);
            _identity.AddToClassList("research-draft-heading");
            _form.Add(_identity);
            _form.Add(_saved);
            _form.Add(_dat);
            _form.Add(_initial);
            _form.Add(_forcing);
            _form.Add(_events);
            _form.Add(_provenance);
            _provenance.RegisterValueChangedCallback(change =>
            {
                if (change.target == _provenance && change.newValue) RenderProvenance();
            });
            _form.Add(_name);
            _form.Add(_preflight);
            _form.Add(_saveFeedback);
            var saveActions = Actions();
            _save = Button("Save as new draft", "research-draft-save", Save);
            _discard = Button("Discard unsaved edits", "research-draft-discard", Discard);
            _start = Button("Run saved snapshot", "research-draft-run", Start);
            _start.AddToClassList("cropsim-primary");
            saveActions.Add(_save);
            saveActions.Add(_discard);
            saveActions.Add(_start);
            _form.Add(saveActions);
            _form.style.display = DisplayStyle.None;
            Add(_form);
            _dat.RegisterValueChangedCallback(change =>
            {
                if (_forcingDirty || _eventsDirty)
                {
                    _dat.SetValueWithoutNotify(change.previousValue);
                    SetStatus("Apply the current DAT edits or discard them before selecting another DAT.", true);
                    return;
                }
                RenderDay(resetRange: true);
                RenderProvenance();
            });
            _target.RegisterValueChangedCallback(_ => RefreshPreflight());
            _first.RegisterValueChangedCallback(_ => { RenderPreview(); RefreshCommittedRuns(); });
            _last.RegisterValueChangedCallback(_ => RenderPreview());
            _preview.RegisterValueChangedCallback(change =>
            {
                if (change.target == _preview && change.newValue) RenderPreview();
            });
        }

        Foldout BuildCatalog()
        {
            var catalog = Section("Controlled case", "research-controlled-settings");
            catalog.Add(Note(text: "Research controlled mechanism comparison. The preset’s forcing and selectors are fixed."));
            catalog.Add(_case);
            catalog.Add(_depth);
            var open = Button("Open selected case", "research-controlled-open", () =>
            {
                string selected = _case.value;
                int depth = int.Parse(_depth.value, Invariant);
                Navigate(() => _catalog.OpenPreset(selected, depth));
            });
            open.SetEnabled(false);
            catalog.Add(open);
            var transfer = Section("Transfer selected inputs to a whole-plant draft", "research-controlled-transfer");
            transfer.Add(Note(text: "The whole-plant draft uses its own native demand and source rules."));
            var depthTransfer = new Toggle("Optical depth") { name = "research-controlled-transfer-depth" };
            var temperature = new Toggle("Daily temperature") { name = "research-controlled-transfer-temperature" };
            var light = new Toggle("Direct light intervals and beams") { name = "research-controlled-transfer-light" };
            var management = new Toggle("Scheduled opening events") { name = "research-controlled-transfer-events" };
            foreach (var toggle in new[] { depthTransfer, temperature, light, management }) transfer.Add(toggle);
            var create = Button("Create whole-plant draft", "research-controlled-create-draft", () =>
            {
                string selected = _case.value;
                int depth = int.Parse(_depth.value, Invariant);
                bool copyDepth = depthTransfer.value, copyTemperature = temperature.value,
                    copyLight = light.value, copyEvents = management.value;
                if (!(copyDepth || copyTemperature || copyLight || copyEvents))
                {
                    SetStatus("Choose which controlled inputs to transfer.", true);
                    return;
                }
                Navigate(() => _catalog.CreateWholePlantDraft(_templatePath, selected, depth,
                    copyDepth, copyTemperature, copyLight, copyEvents), true);
            });
            transfer.Add(create);
            create.SetEnabled(false);
            catalog.Add(transfer);
            bool LoadCatalog()
            {
                if (_catalog != null) return true;
                return Try(() =>
                {
                    _catalog = ResearchControlledCatalog.Open(_catalogDirectory);
                    _case.choices = _catalog.Entries.Select(entry => entry.CaseId).Distinct().ToList();
                    _case.SetValueWithoutNotify(_case.choices[0]);
                    open.SetEnabled(true);
                    create.SetEnabled(true);
                });
            }
            catalog.RegisterValueChangedCallback(change =>
            {
                if (change.target == catalog && change.newValue) LoadCatalog();
            });
            return catalog;
        }

        void Navigate(Func<ResearchScenarioDraft> open, bool requiresSave = false)
        {
            if (_needsSave || HasPendingEdits)
            {
                SetStatus("Save or discard unsaved edits before opening another scenario.", true);
                return;
            }
            Try(() =>
            {
                ShowDraft(open(), requiresSave);
                _reload = open;
            });
        }

        void ShowDraft(ResearchScenarioDraft draft, bool requiresSave)
        {
            _draft = draft;
            _snapshot = draft.Saved;
            _needsSave = requiresSave;
            _initialDirty = _forcingDirty = _eventsDirty = false;
            _name.SetValueWithoutNotify(_snapshot?.Name ?? "");
            if (!requiresSave) _path.value = _snapshot?.ScenarioPath ?? draft.SourcePath;
            _identity.text = (draft.IsControlled
                ? "Research controlled mechanism comparison · " + draft.CaseId
                : "Research whole-plant structural inventory") + "\n" + draft.ProfileId + " v" + draft.ProfileVersion
                + " · " + draft.ParameterSet + "\n" + draft.LightMode + " · " + draft.Horizon + " forcing DATs"
                + (draft.IsControlled ? "\nDemand " + draft.DemandRule + " · Source " + draft.SourceRule : "")
                + "\nSource SHA-256 " + draft.SourceSha256;
            _dat.choices = Enumerable.Range(1, draft.Horizon).Select(day => day.ToString(Invariant)).ToList();
            _dat.SetValueWithoutNotify(draft.Horizon > 0 ? "1" : "");
            _dat.style.display = draft.Horizon > 0 ? DisplayStyle.Flex : DisplayStyle.None;
            _form.style.display = DisplayStyle.Flex;
            _name.style.display = draft.IsReadOnly ? DisplayStyle.None : DisplayStyle.Flex;
            foreach (var feedback in new[] { _initialFeedback, _forcingFeedback, _managementFeedback, _saveFeedback })
                SetFeedback(feedback, "");
            RenderInitial();
            RenderDay(resetRange: true);
            RenderProvenance();
            RefreshDraftActions();
            RefreshPreflight();
            SetStatus(draft.IsReadOnly ? "Scenario opened for inspection. Run uses the original scenario JSON."
                : requiresSave ? "Whole-plant draft created. Save a snapshot before running." : "Scenario opened.");
        }

        void RenderInitial()
        {
            _initial.Clear();
            var section = Section("Transplant and optics", "research-draft-initial-settings");
            _initial.Add(section);
            ResearchDraftInitial values = _draft.ReadInitial();
            var reserve = Field("Reserve (mg CH₂O per plant)", "research-draft-reserve", NumberText(values.ReserveCh2OMg));
            var depthChoices = new List<string> { NativeDepth, "1", "4", "5" };
            string selectedDepth = values.SubdivisionDepth?.ToString(Invariant) ?? NativeDepth;
            if (!depthChoices.Contains(selectedDepth)) depthChoices.Insert(0, selectedDepth);
            var depth = Choice("Optical subdivision depth", "research-draft-depth", depthChoices);
            depth.SetValueWithoutNotify(selectedDepth);
            var absorptance = Field("PAR absorptance (fraction)", "research-draft-absorptance", NumberText(values.ParAbsorptance));
            var rates = new TextField[5];
            section.Add(Note(text: "Blank reserve, growth rates and absorptance use native defaults of 0 mg CH₂O, five zeros and 1, respectively."));
            section.Add(reserve);
            for (int i = 0; i < rates.Length; i++)
            {
                rates[i] = Field("Growth rate " + (i + 1) + " (day⁻¹)", "research-draft-growth-" + i,
                    NumberText(values.RelativeGrowthRatesPerDay?[i]));
                section.Add(rates[i]);
            }
            section.Add(depth);
            section.Add(Note(text: "Depth 1 for exploration · 4 for finer inspection · 5 as a refinement candidate."));
            section.Add(absorptance);
            if (_draft.IsReadOnly)
            {
                foreach (var input in rates.Append(reserve).Append(absorptance)) input.isReadOnly = true;
                depth.SetEnabled(false);
                return;
            }
            void Dirty()
            {
                _initialDirty = true;
                RefreshCommittedRuns();
                RefreshDraftActions();
            }
            foreach (var input in rates.Append(reserve).Append(absorptance))
                input.RegisterValueChangedCallback(_ => Dirty());
            depth.RegisterValueChangedCallback(_ => Dirty());
            section.Add(_initialFeedback);
            section.Add(Button("Apply transplant and optics", "research-draft-apply-initial", () => Try(() =>
            {
                double? ReadOptional(TextField input, string pointer, double maximum = double.PositiveInfinity) =>
                    string.IsNullOrWhiteSpace(input.value) ? (double?)null : ReadNumber(input, pointer, 0, maximum);
                bool defaults = rates.All(input => string.IsNullOrWhiteSpace(input.value));
                var rateValues = defaults ? null : rates.Select((input, i) =>
                    ReadNumber(input, "/initial/relative_growth_rates_per_day/" + i, 0)).ToArray();
                _draft.SetInitial(new ResearchDraftInitial(ReadOptional(reserve, "/initial/reserve_ch2o_mg"), rateValues,
                    depth.value == NativeDepth ? (int?)null : int.Parse(depth.value, Invariant),
                    ReadOptional(absorptance, "/initial/par_absorptance", 1)));
                _initialDirty = false;
                Applied("Transplant and optics applied.");
            }, _initialFeedback)));
        }

        int SelectedDat => int.Parse(_dat.value, Invariant);
        bool HasPendingEdits => _initialDirty || _forcingDirty || _eventsDirty;

        void RenderDay(bool resetRange)
        {
            _forcing.Clear();
            _events.Clear();
            _intervalRows.Clear();
            _eventRows.Clear();
            _intervals.Clear();
            _eventItems.Clear();
            _preview.Clear();
            SetFeedback(_forcingFeedback, "");
            SetFeedback(_managementFeedback, "");
            if (_draft.Horizon == 0) return;
            var day = _draft.ReadDay(SelectedDat);
            if (resetRange)
            {
                _first.SetValueWithoutNotify(_dat.value);
                _last.SetValueWithoutNotify(_dat.value);
            }
            _temperature = Field("Daily mean temperature (°C)", "research-draft-temperature", NumberText(day.MeanTemperatureC));
            _temperature.isReadOnly = _draft.IsReadOnly;
            var forcing = Section("Daily forcing", "research-draft-forcing-settings", true);
            _forcing.Add(forcing);
            forcing.Add(_temperature);
            forcing.Add(Note(text: "Intervals use hours from 0 to 24. Gaps are dark. Beams in one interval act simultaneously."));
            if (_draft.LightMode == "prescribed-absorbed")
                forcing.Add(Note(text: "The original scenario supplies absorbed PAR on native patches."));
            forcing.Add(_intervalRows);
            if (!_draft.IsReadOnly)
            {
                forcing.Add(Button("Add interval", "research-draft-add-interval", () =>
                {
                    _intervals.Add(new IntervalRow(this, null));
                    RenderIntervals();
                    LightEdited();
                }));
                _applyTemperature = new Toggle("Apply the displayed temperature") { name = "research-draft-apply-temperature" };
                _applyLight = new Toggle("Apply the displayed light intervals") { name = "research-draft-apply-light" };
                forcing.Add(_first);
                forcing.Add(_last);
                forcing.Add(_applyTemperature);
                forcing.Add(_applyLight);
                _temperature.RegisterValueChangedCallback(_ => { _applyTemperature.SetValueWithoutNotify(true); ForcingEdited(); });
                _applyTemperature.RegisterValueChangedCallback(_ => ForcingEdited());
                _applyLight.RegisterValueChangedCallback(_ => ForcingEdited());
                forcing.Add(_preview);
                forcing.Add(_forcingFeedback);
                forcing.Add(Button("Apply forcing to DAT range", "research-draft-apply-forcing", ApplyForcing));
            }
            foreach (var interval in day.Intervals) _intervals.Add(new IntervalRow(this, interval));
            RenderIntervals();
            RenderEvents(day);
            RefreshCommittedRuns();
            RenderPreview();
        }

        void RenderIntervals()
        {
            _intervalRows.Clear();
            for (int i = 0; i < _intervals.Count; i++)
            {
                var row = _intervals[i];
                row.Bind(i);
                _intervalRows.Add(row);
            }
        }

        void LightEdited()
        {
            _applyLight.SetValueWithoutNotify(true);
            ForcingEdited();
        }

        void ForcingEdited()
        {
            _forcingDirty = true;
            RefreshDraftActions();
            RefreshCommittedRuns();
            RenderPreview();
        }

        (int first, int last) ReadRange()
        {
            int first = ReadInt(_first, "First DAT", 1, _draft.Horizon);
            return (first, ReadInt(_last, "Last DAT", first, _draft.Horizon));
        }

        void ApplyForcing() => Try(() =>
        {
            var (first, last) = ReadRange();
            if (!_applyTemperature.value && !_applyLight.value)
                throw new ArgumentException("Choose temperature, light intervals, or both for the DAT range.");
            var (temperature, intervals) = ReadForcing(first, last);
            _draft.ApplyForcing(first, last, temperature, intervals);
            _forcingDirty = false;
            _applyTemperature.SetValueWithoutNotify(false);
            _applyLight.SetValueWithoutNotify(false);
            // A range can exclude the DAT used as the editing template. Keep that day’s display truthful.
            var current = _draft.ReadDay(SelectedDat);
            _temperature.SetValueWithoutNotify(NumberText(current.MeanTemperatureC));
            _intervals.Clear();
            foreach (var interval in current.Intervals) _intervals.Add(new IntervalRow(this, interval));
            RenderIntervals();
            RenderPreview();
            Applied("Forcing applied to " + DatRange(first, last) + ".");
        }, _forcingFeedback);

        (double? temperature, ResearchDraftInterval[] intervals) ReadForcing(int first, int last)
        {
            string scope = DatRange(first, last);
            double? temperature = _applyTemperature.value ? ReadNumber(_temperature, scope + " mean_temperature_c") : (double?)null;
            var intervals = _applyLight.value
                ? _intervals.Select((row, i) => row.Read(scope, i)).ToArray() : null;
            if (intervals != null)
                for (int i = 0; i < intervals.Length; i++)
                    if (intervals[i].EndHour <= intervals[i].StartHour || (i > 0 && intervals[i].StartHour < intervals[i - 1].EndHour))
                        throw new ArgumentException(scope + " interval " + (i + 1) + " must have positive duration and follow the preceding interval.");
            return (temperature, intervals);
        }

        void RenderPreview()
        {
            if (!_preview.value || _draft == null || _draft.IsReadOnly || _draft.Horizon == 0) return;
            _preview.Clear();
            try
            {
                var (first, last) = ReadRange();
                var (temperature, intervals) = ReadForcing(first, last);
                _preview.Add(Note(text: temperature.HasValue || intervals != null ? "Values to apply" : "Current stored forcing"));
                for (int day = first; day <= last; day++)
                {
                    var stored = _draft.ReadDay(day);
                    var light = intervals ?? stored.Intervals;
                    string hours = light.Count == 0 ? "dark" : string.Join("\n", light.Select(interval =>
                        NumberText(interval.StartHour) + "–" + NumberText(interval.EndHour) + " h · "
                        + string.Join("; ", interval.Beams.Select(beam => "(" + NumberText(beam.X) + ", "
                            + NumberText(beam.Y) + ", " + NumberText(beam.Z) + ") at " + NumberText(beam.NormalPar)
                            + " µmol photons m⁻² s⁻¹"))));
                    _preview.Add(Note(text: "DAT " + day + " · " + NumberText(temperature ?? stored.MeanTemperatureC)
                        + " °C\n" + hours));
                }
            }
            catch (ArgumentException error) { _preview.Add(Note(text: error.Message)); }
        }

        void RenderEvents(ResearchDraftDay day)
        {
            var section = Section("Ordered opening management", "research-draft-event-settings");
            section.Add(_prefix);
            section.Add(_eventRows);
            if (!_draft.IsReadOnly)
            {
                section.Add(Button("Add opening event", "research-draft-add-event", () =>
                {
                    _eventItems.Add(new EventRow(this, null));
                    EventEdited();
                    BindEventRows();
                }));
                section.Add(_managementFeedback);
                section.Add(Button("Apply ordered events", "research-draft-apply-events", () => Try(() =>
                {
                    _draft.SetEvents(SelectedDat, _eventItems.Select((row, i) => row.Read(SelectedDat, i)).ToArray());
                    _eventsDirty = false;
                    PopulateEventRows(_draft.ReadDay(SelectedDat));
                    Applied("Opening event order applied to DAT " + SelectedDat + ".");
                }, _managementFeedback)));
            }
            PopulateEventRows(day);
            _events.Add(section);
        }

        void PopulateEventRows(ResearchDraftDay day)
        {
            _eventItems.Clear();
            foreach (var item in day.Events) _eventItems.Add(new EventRow(this, item));
            BindEventRows();
        }

        void BindEventRows()
        {
            _eventRows.Clear();
            for (int i = 0; i < _eventItems.Count; i++)
            {
                _eventItems[i].Bind(i, _eventItems.Count);
                _eventRows.Add(_eventItems[i]);
            }
            if (_eventItems.Count == 0) _eventRows.Add(Note(text: "No opening management events."));
            UpdateEligibility();
        }

        void EventEdited()
        {
            _eventsDirty = true;
            RefreshDraftActions();
            UpdateEligibility();
        }

        void MoveEvent(EventRow row, int direction)
        {
            int index = _eventItems.IndexOf(row);
            int destination = index + direction;
            if (destination < 0 || destination >= _eventItems.Count) return;
            _eventItems.RemoveAt(index);
            _eventItems.Insert(destination, row);
            EventEdited();
            BindEventRows();
        }

        internal void RefreshCommittedRuns()
        {
            _priorClose = null;
            if (_draft == null || _draft.Horizon == 0) return;
            int day = SelectedDat;
            string preceding = day == 1 ? "DAT 0 transplant" : "DAT " + (day - 1) + " close";
            bool forcingMayChangePrefix = _forcingDirty && (!int.TryParse(_first.value, NumberStyles.None, Invariant, out int first) || first < day);
            var runs = _committedRuns?.Invoke();
            if (!_initialDirty && !forcingMayChangePrefix && runs != null)
                for (int slot = 0; slot < runs.Count; slot++)
                {
                    var run = runs[slot];
                    if (run == null || !_draft.MatchesCommittedPrefix(run, day)) continue;
                    _priorClose = run.Days[day - 1];
                    _prefix.text = "DAT " + day + " opening · matching " + preceding + " from Run "
                        + (slot == 0 ? "A" : "B") + "\nBundle SHA-256 " + run.Metadata.FileSha256;
                    break;
                }
            if (_priorClose == null)
                _prefix.text = "DAT " + day + " opening · eligibility pending. A matching committed "
                    + preceding + " is required for candidates.";
            UpdateEligibility();
        }

        void UpdateEligibility()
        {
            var earlier = new HashSet<long>();
            foreach (var row in _eventItems)
            {
                row.ShowEligibility(_priorClose, earlier);
                if (long.TryParse(row.Id.value.Trim(), NumberStyles.None, Invariant, out long id) && id > 0) earlier.Add(id);
            }
        }

        void RenderProvenance()
        {
            if (!_provenance.value || _draft == null) return;
            _provenance.Clear();
            void Record(string pointer)
            {
                var record = _draft.ProvenanceAt(pointer);
                if (record == null) return;
                _provenance.Add(Note(text: pointer + "\n[" + record.Confidence.Trim('[', ']') + "] " + record.Origin
                    + " · " + record.Units + "\n" + record.Description));
            }
            Record("/parameter_set");
            if (_draft.IsControlled)
                foreach (string field in new[] { "case_id", "demand_rule", "source_rule" }) Record("/" + field);
            foreach (string field in new[] { "reserve_ch2o_mg", "relative_growth_rates_per_day", "light_mode", "subdivision_depth", "par_absorptance" })
                Record("/initial/" + field);
            for (int i = 0; i < 5; i++) Record("/initial/relative_growth_rates_per_day/" + i);
            if (_draft.Horizon == 0) return;
            var day = _draft.ReadDay(SelectedDat);
            string dayPointer = "/days/" + (day.Day - 1);
            Record(dayPointer + "/mean_temperature_c");
            for (int i = 0; i < day.Intervals.Count; i++)
            {
                string interval = dayPointer + "/intervals/" + i;
                Record(interval + "/start_hour");
                Record(interval + "/end_hour");
                for (int beam = 0; beam < day.Intervals[i].Beams.Count; beam++)
                {
                    string pointer = interval + "/beams/" + beam;
                    Record(pointer + "/normal_par_umol_photons_m2_s");
                    for (int coordinate = 0; coordinate < 3; coordinate++) Record(pointer + "/toward_light/" + coordinate);
                }
            }
            for (int i = 0; i < day.Events.Count; i++)
            {
                Record(dayPointer + "/events/" + i + "/kind");
                Record(dayPointer + "/events/" + i + "/organ_id");
            }
        }

        void Applied(string message)
        {
            _needsSave = true;
            RefreshDraftActions();
            RefreshPreflight();
            RefreshCommittedRuns();
            RenderProvenance();
            SetStatus(message);
        }

        void Discard() => Try(() =>
        {
            if (_snapshot == null && _reload == null) return;
            var draft = _snapshot == null ? _reload() : ResearchScenarioDraft.Open(_snapshot.ScenarioPath);
            ShowDraft(draft, false);
            SetStatus("Unsaved edits discarded.");
        });

        void Save() => Try(() =>
        {
            if (HasPendingEdits) throw new ArgumentException("Apply the pending edits before saving the draft.");
            _snapshot = _draft.SaveAs(_draftsDirectory, _name.value);
            _needsSave = false;
            _path.value = _snapshot.ScenarioPath;
            RefreshDraftActions();
            RefreshPreflight();
            SetStatus("Saved " + _snapshot.Name + ".");
        }, _saveFeedback);

        void RefreshSavedDrafts()
        {
            var choices = Directory.Exists(_draftsDirectory)
                ? Directory.EnumerateDirectories(_draftsDirectory)
                    .Where(directory => File.Exists(Path.Combine(directory, "lineage.json"))
                        && File.Exists(Path.Combine(directory, "scenario.json")))
                    .Select(Path.GetFileName).OrderBy(directory => directory, StringComparer.OrdinalIgnoreCase).ToList()
                : new List<string>();
            bool any = choices.Count > 0;
            if (!any) choices.Add(NoSavedDrafts);
            string previous = _savedDrafts.value;
            _savedDrafts.choices = choices;
            _savedDrafts.SetValueWithoutNotify(choices.Contains(previous) ? previous : choices[0]);
            _reopen.SetEnabled(any);
        }

        internal void SetRunAvailable(bool available)
        {
            _canRun = available && _run != null;
            RefreshDraftActions();
            RefreshPreflight();
        }

        void RefreshDraftActions()
        {
            if (_draft == null) return;
            _save.style.display = _draft.IsReadOnly ? DisplayStyle.None : DisplayStyle.Flex;
            _discard.style.display = _needsSave || HasPendingEdits ? DisplayStyle.Flex : DisplayStyle.None;
            _start.text = _draft.IsReadOnly ? "Run selected scenario" : "Run saved snapshot";
            _start.SetEnabled(_canRun && !HasPendingEdits && !_needsSave && (_draft.IsReadOnly || _snapshot != null));
            _saved.text = _snapshot == null
                ? _draft.IsReadOnly ? "Original scenario JSON · " + _draft.SourcePath : "Save a named draft to obtain a runnable snapshot."
                : (_needsSave || HasPendingEdits ? "Prior snapshot · " : "Saved snapshot · ") + _snapshot.ScenarioPath
                    + "\nDraft SHA-256 " + _snapshot.Sha256;
        }

        void RefreshPreflight()
        {
            if (_draft == null) return;
            _preflight.text = Preflight(_draft, _target.value, _outputDirectory);
        }

        internal static string Preflight(ResearchScenarioDraft draft, string target, string outputDirectory)
        {
            string depth = draft == null ? "unknown until scenario review" : draft.SubdivisionDepth.ToString(Invariant);
            return "Requested DAT " + target + " (0–" + (draft?.MaxTargetDay ?? ResearchExecution.MaximumInteractiveDay)
                + " available) · depth " + depth + "\nDAT 0 is the transplant. The "
                + ResearchExecution.MaximumInteractiveDay + "-DAT interactive limit governs workload.\n"
                + DiskSpace(outputDirectory) + "\nResult import limits are 3 GiB raw or decoded and 512 MiB stored gzip."
                + WorkloadReference(draft, target);
        }

        static string DiskSpace(string outputDirectory)
        {
            try
            {
                var drive = new DriveInfo(Path.GetPathRoot(Path.GetFullPath(outputDirectory)));
                return "Staging disk free · " + (drive.AvailableFreeSpace / (1024d * 1024 * 1024)).ToString("F1", Invariant) + " GiB";
            }
            catch (Exception error) when (error is IOException || error is UnauthorizedAccessException || error is ArgumentException)
            {
                return "Staging disk free · unavailable";
            }
        }

        static string WorkloadReference(ResearchScenarioDraft draft, string target)
        {
            if (draft == null || !draft.IsControlled || draft.SubdivisionDepth != 4 || target.Trim() != "80") return "";
            return "\nApproximate reference for a prior controlled depth-4 DAT-80 result: 380 MiB raw. "
                + "Observed player import used about 440 MiB peak working set and took about 14 seconds.";
        }

        void Start() => Try(() =>
        {
            if (!_canRun) throw new InvalidOperationException("The verified snapshot launcher is unavailable.");
            if (_needsSave || HasPendingEdits)
                throw new ArgumentException("Apply and save the draft edits before running a snapshot.");
            ReadInt(_target, "Target DAT", 0, _draft.MaxTargetDay);
            string path = _snapshot?.ScenarioPath ?? _draft.SourcePath;
            string digest = _snapshot?.Sha256 ?? _draft.SourceSha256;
            RefreshPreflight();
            _run(path, _target.value, digest);
        }, _saveFeedback);

        internal bool TryStartProtectedPath(string enteredPath)
        {
            if (string.IsNullOrWhiteSpace(enteredPath)) return false;
            string path;
            try { path = ResearchExecutionPanel.NormalizeScenarioPath(enteredPath); }
            catch (Exception error) when (error is ArgumentException || error is NotSupportedException || error is IOException)
            {
                return false;
            }
            string selected = _snapshot?.ScenarioPath ?? (_draft?.IsReadOnly == true ? _draft.SourcePath : null);
            if (selected != null && string.Equals(path, selected, StringComparison.OrdinalIgnoreCase))
            {
                Start();
                return true;
            }
            string directory = Path.GetDirectoryName(path);
            if (directory == null || !string.Equals(Path.GetDirectoryName(directory), Path.GetFullPath(_draftsDirectory),
                StringComparison.OrdinalIgnoreCase) || !string.Equals(Path.GetFileName(path), "scenario.json",
                StringComparison.OrdinalIgnoreCase)) return false;
            Try(() =>
            {
                if (!_canRun) throw new InvalidOperationException("The verified snapshot launcher is unavailable.");
                var input = ResearchScenarioDraft.Open(path);
                if (input.Saved == null) throw new InvalidDataException("This draft’s saved snapshot identity is unavailable.");
                ReadInt(_target, "Target DAT", 0, input.MaxTargetDay);
                _run(input.Saved.ScenarioPath, _target.value, input.Saved.Sha256);
            });
            return true;
        }

        bool Try(Action action, Label feedback = null)
        {
            try
            {
                action();
                if (feedback != null) SetFeedback(feedback, "");
                return true;
            }
            catch (Exception error) when (error is ArgumentException || error is IOException || error is InvalidDataException
                || error is UnauthorizedAccessException || error is FormatException || error is InvalidOperationException)
            {
                SetStatus(error.Message, true);
                if (feedback != null) SetFeedback(feedback, error.Message);
                return false;
            }
        }

        void SetStatus(string message, bool error = false)
        {
            _status.text = message;
            _status.EnableInClassList("research-status-error", error);
            _status.style.display = string.IsNullOrEmpty(message) ? DisplayStyle.None : DisplayStyle.Flex;
        }

        static string NumberText(double? number) => number?.ToString("R", Invariant) ?? "";
        static string DatRange(int first, int last) => first == last ? "DAT " + first : "DAT " + first + "–" + last;

        static double ReadNumber(TextField input, string location, double min = double.NegativeInfinity,
            double max = double.PositiveInfinity)
        {
            if (double.TryParse(input.value, NumberStyles.Float, Invariant, out double value)
                && !double.IsInfinity(value) && !double.IsNaN(value) && value >= min && value <= max)
                return value;
            throw new ArgumentException(location + " requires a finite number"
                + (double.IsNegativeInfinity(min) ? "" : " ≥ " + NumberText(min))
                + (double.IsPositiveInfinity(max) ? "" : " and ≤ " + NumberText(max)) + ".");
        }

        static int ReadInt(TextField input, string location, int minimum, int maximum)
        {
            if (int.TryParse(input.value.Trim(), NumberStyles.None, Invariant, out int value)
                && value >= minimum && value <= maximum) return value;
            throw new ArgumentException(location + " requires a whole number from " + minimum + " through " + maximum + ".");
        }

        static long ReadOrganId(TextField input, string location)
        {
            if (uint.TryParse(input.value.Trim(), NumberStyles.None, Invariant, out uint id) && id > 0)
                return id;
            throw new ArgumentException(location + " requires a positive stable organ ID (up to " + uint.MaxValue + ").");
        }

        static TextField Field(string label, string name, string value = "")
        {
            var field = new TextField(label) { name = name, value = value };
            field.AddToClassList("research-draft-field");
            return field;
        }

        static DropdownField Choice(string label, string name, IEnumerable<string> values)
        {
            var field = new DropdownField(label) { name = name, choices = values.ToList() };
            if (field.choices.Count > 0) field.SetValueWithoutNotify(field.choices[0]);
            field.AddToClassList("research-draft-field");
            return field;
        }

        static Button Button(string text, string name, Action action) => new Button(action) { name = name, text = text };
        static Label Note(string name = null, string text = "") => new Label(text)
            { name = name, enableRichText = false, style = { whiteSpace = WhiteSpace.Normal } };

        static Label Feedback(string name)
        {
            var label = Note(name);
            label.AddToClassList("research-status");
            label.AddToClassList("research-status-error");
            SetFeedback(label, "");
            return label;
        }

        static void SetFeedback(Label label, string message)
        {
            label.text = message;
            label.style.display = string.IsNullOrEmpty(message) ? DisplayStyle.None : DisplayStyle.Flex;
        }

        static Foldout Section(string text, string name, bool value = false)
        {
            var foldout = new Foldout { name = name, text = text, value = value };
            foldout.AddToClassList("research-section");
            return foldout;
        }

        static VisualElement Actions()
        {
            var actions = new VisualElement();
            actions.AddToClassList("research-actions");
            actions.style.flexDirection = FlexDirection.Row;
            return actions;
        }
    }
}
