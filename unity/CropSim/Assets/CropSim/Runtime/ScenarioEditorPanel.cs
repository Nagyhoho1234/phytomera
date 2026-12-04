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
    /// <summary>Edits only the draft and hands the controller a serialized execution request.</summary>
    public sealed class ScenarioEditorPanel : VisualElement
    {
        const string TemplateDefault = "Use template or named set";
        static readonly string[] CropIds = { "tomato", "maize", "potato" };
        static readonly string[] ProfileIds = { "botanical", "fractal-anchored", "reduced-dm" };
        static readonly string[] ProfileLabels = { "B · Botanical", "F · Fractal anchored", "S · Reduced dry matter" };
        static readonly string[] YieldProfileIds = { ScenarioModel.YieldBotanical, ScenarioModel.YieldFractal, ScenarioModel.YieldPotato, ScenarioModel.YieldMaize };
        static readonly string[] YieldProfileLabels = { "Y · Vanthoor yield on botanical architecture", "Y · Vanthoor yield on fractal architecture",
            "Y · WOFOST potato on botanical architecture", "Y · WOFOST maize on botanical architecture" };
        static readonly string[] ForcingLabels = { "Constant", "Daily weather rows", "Daily temperatures", "Weather CSV path", "Synthetic season" };
        readonly VisualElement _form = new VisualElement();
        readonly Label _message = Note("");
        readonly Foldout _editor = new Foldout { text = "Scenario draft", value = true };
        readonly Dictionary<string, string> _invalidText = new Dictionary<string, string>();
        readonly Dictionary<string, string> _errors = new Dictionary<string, string>();
        readonly Dictionary<string, bool> _open = new Dictionary<string, bool>();
        readonly string _dataDirectory;
        readonly Button _run;
        readonly Action<ScenarioRunRequest> _runCallback;
        readonly ScenarioEventsPanel _events;
        ScenarioModel _draft;
        Label _forcingSummary, _modelSummary;
        Foldout _evidence;
        DropdownField _cropField;
        TextField _idField;
        string _language = "en";
        string _filePath, _scheduleText;
        int? _requestedDay;
        int _presetIndex;

        public ScenarioEditorPanel(string dataDirectory, string outputDirectory, Action<ScenarioRunRequest> run, Func<ScenarioManagementPreview> preview = null)
        {
            _dataDirectory = dataDirectory;
            _filePath = Path.Combine(outputDirectory, "scenario.json");
            _draft = ScenarioModel.Create(Path.Combine(_dataDirectory, "crops", "tomato", "tomato.yaml"));
            _events = new ScenarioEventsPanel(() => _draft, () =>
            {
                if (_scheduleText != null || _errors.Count != 0) throw new FormatException("Validate the pending draft inputs before using playback targets.");
                return preview?.Invoke();
            }, RefreshDetails);
            _runCallback = run;
            _run = new Button(() => Attempt(() => run(SnapshotDraft())));
            Add(_editor);
            _editor.Add(_form);
            Add(_run);
            Add(_message);
            BuildForm();
        }

        public void SetLanguage(string language)
        {
            _language = language;
            _run.text = Labels.Get("run", _language);
            _cropField.label = Labels.Get("crop", _language);
        }
        public void SetCanRun(bool canRun) => _run.SetEnabled(canRun);

        // Entry points for the application shell (top-level Crop, Model profile and Scenario pickers).
        public string Crop => _draft.Crop;
        public string Profile => _draft.Profile;
        public void SelectCrop(string crop)
        {
            if (_draft.Crop == crop) return;
            _events.RequireApplied();
            _draft.SetCrop(_dataDirectory, crop);
            Forget("truss");
            BuildForm();
        }
        public void SelectProfile(string profileId)
        {
            if (_draft.Profile == profileId) return;
            _draft.SetProfile(profileId);
            BuildForm();
        }
        public void ApplyPreset(string label)
        {
            _presetIndex = Math.Max(0, Array.FindIndex(ScenarioPreset.Choices.ToArray(), preset => preset.Label == label));
            ScenarioPreset.Choices[_presetIndex].Apply(_draft);
            ForgetForcing();
            foreach (string key in new[] { "temperature", ScenarioModel.Par, ScenarioModel.Water, ScenarioModel.Nitrogen }) Forget(key);
            BuildForm();
            _message.text = "Scenario \"" + label + "\" applied to the draft.";
        }
        public void RunNow() => Attempt(() => _runCallback(SnapshotDraft()));

        public ScenarioRunRequest SnapshotDraft()
        {
            if (_errors.Count != 0) throw new FormatException(_errors.Values.First());
            _events.RequireApplied();
            CommitSchedule();
            return _draft.PrepareRun(_requestedDay);
        }

        public void ReplaceDraft(ScenarioRunRequest request)
        {
            if (request == null) throw new ArgumentNullException(nameof(request));
            InstallDraft(ScenarioModel.Parse(request.InputJson), request.RequestedDay);
        }

        void InstallDraft(ScenarioModel draft, int? requestedDay)
        {
            _draft = draft;
            _invalidText.Clear();
            _errors.Clear();
            _scheduleText = null;
            _requestedDay = requestedDay;
            _events.Reset();
            BuildForm();
        }

        /// <summary>Applies a profile picked in the editor. Leaving (or entering) the coupled yield profile changes the offered profiles and fields, so the form is rebuilt.</summary>
        internal void ProfileChosen(string label)
        {
            bool coupled = _draft.IsCoupledYield;
            var (ids, labels) = OfferedProfiles();
            _draft.SetProfile(ids[Array.IndexOf(labels, label)]);
            if (coupled != _draft.IsCoupledYield) BuildForm();
        }

        /// <summary>The architecture profiles plus the yield profiles that fit the draft: the Vanthoor ones for a coupled tomato draft, the matching WOFOST one for a potato or maize draft that already carries a field-crop yield block.</summary>
        (string[] Ids, string[] Labels) OfferedProfiles()
        {
            var ids = ProfileIds.ToList(); var labels = ProfileLabels.ToList();
            if (_draft.IsCoupledYield)
                for (int i = 0; i < YieldProfileIds.Length; i++)
                    if (ScenarioModel.YieldProfileFitsCrop(YieldProfileIds[i], _draft.Crop)) { ids.Add(YieldProfileIds[i]); labels.Add(YieldProfileLabels[i]); }
            return (ids.ToArray(), labels.ToArray());
        }

        void BuildForm()
        {
            _form.Clear();
            var cropIds = CropIds.ToList();
            if (_draft.Crop == null) cropIds.Add("Custom template");
            _cropField = Choice(_form, Labels.Get("crop", _language), cropIds, _draft.Crop ?? "Custom template", selected =>
            {
                _events.RequireApplied();
                _draft.SetCrop(_dataDirectory, selected);
                Forget("truss");
                BuildForm();
            });
            if (_draft.Crop == null) _form.Add(Note(_draft.Template));
            BuildParamset();
            var (profileIds, profileLabels) = OfferedProfiles();
            Choice(_form, "Model profile", profileLabels, profileLabels[Math.Max(0, Array.IndexOf(profileIds, _draft.Profile))], ProfileChosen);
            Field(_form, "Seed (uint64)", "seed", _draft.Seed.ToString(CultureInfo.InvariantCulture), _draft.SetSeed);
            _modelSummary = Note("");
            _form.Add(_modelSummary);

            var presets = Section("Exploratory presets [D]");
            var presetNames = ScenarioPreset.Choices.Select(preset => preset.Label).ToArray();
            var presetValues = Note(PresetValues(_presetIndex));
            Choice(presets, "Forcing preset", presetNames, presetNames[_presetIndex], selected =>
            {
                _presetIndex = Array.IndexOf(presetNames, selected);
                presetValues.text = PresetValues(_presetIndex);
            });
            presets.Add(presetValues);
            presets.Add(new Button(() => Attempt(() =>
            {
                ScenarioPreset.Choices[_presetIndex].Apply(_draft);
                ForgetForcing();
                foreach (string key in new[] { "temperature", ScenarioModel.Par, ScenarioModel.Water, ScenarioModel.Nitrogen }) Forget(key);
                BuildForm();
                _message.text = "Exploratory forcing applied to the draft.";
            }, requireValidFields: false)) { text = "Apply preset to forcing" });
            presets.Add(Note("Applying a preset replaces the temperature, PAR, water and nitrogen inputs and any daily schedule. [D] levels are exploratory design choices."));

            BuildForcing(Section("Prescribed environment"));
            BuildEndpoints(Section("Endpoints and requested day"));
            _events.Refresh();
            Section("Scheduled management").Add(_events);
            if (_draft.Crop == "tomato" || _draft.Crop == "potato") BuildCropOptions(Section("Crop options"));
            BuildFiles(Section("Scenario file and evidence"));
            RefreshDetails();
        }

        static string PresetValues(int index)
        {
            var preset = ScenarioPreset.Choices[index];
            return FormattableString.Invariant($"[D] {preset.TemperatureC} °C · PAR {preset.ParMjM2Day} MJ/m²/day · water {preset.Water} · nitrogen {preset.Nitrogen}");
        }

        void BuildParamset()
        {
            const string defaultChoice = "Template default";
            var sets = new List<string> { defaultChoice };
            if (_draft.Crop != null)
            {
                string directory = Path.Combine(_dataDirectory, "crops", _draft.Crop, "paramsets");
                if (Directory.Exists(directory)) sets.AddRange(Directory.GetFiles(directory, "*.yaml").Select(Path.GetFileNameWithoutExtension).OrderBy(name => name, StringComparer.Ordinal));
            }
            string current = _draft.Paramset.Length == 0 ? defaultChoice : _draft.Paramset;
            if (!sets.Contains(current)) sets.Add(current);
            Choice(_form, "Parameter set", sets, current, selected => _draft.SetParamset(selected == defaultChoice ? "" : selected));
        }

        void BuildForcing(VisualElement parent)
        {
            Choice(parent, "Forcing type", ForcingLabels, ForcingLabels[(int)_draft.Forcing], selected =>
            {
                _draft.SetForcing((ScenarioForcing)Array.IndexOf(ForcingLabels, selected));
                ForgetForcing();
                BuildForm();
            });
            parent.Add(Note("Switching forcing type replaces the previous schedule. Day 0 initializes the crop propagule. Daily rows start on day 1 and never repeat."));
            _forcingSummary = Note("");
            parent.Add(_forcingSummary);

            switch (_draft.Forcing)
            {
                case ScenarioForcing.DailyWeather: BuildSchedule(parent, true); break;
                case ScenarioForcing.DailyTemperature: BuildSchedule(parent, false); break;
                case ScenarioForcing.CsvWeather:
                    Field(parent, "Weather CSV path", "csv", _draft.WeatherFile, _draft.SetWeatherFile);
                    parent.Add(Note("Use an absolute CSV path, or a path from the application's working directory. Required columns are day and temperature_degC. Optional columns are date, radiation_mj_m2_day, par_mj_m2_day, water_stress and nitrogen_stress."));
                    break;
                case ScenarioForcing.Seasonal:
                    Number(parent, "Amplitude (°C)", "amplitude", "8");
                    Number(parent, "Phase day (0–365)", "peak_day", "90");
                    parent.Add(Note("Temperature follows a 365-day sine cycle. Phase day is its warm-going mean crossing."));
                    break;
            }
            Number(parent, _draft.Forcing == ScenarioForcing.Constant ? "Mean temperature (°C)" : "Initial / fallback temperature (°C)", "temperature", "20");
            Number(parent, "PAR (MJ/m²/day)", ScenarioModel.Par, "");
            Number(parent, "Global light (MJ/m²/day)", ScenarioModel.GlobalRadiation, "15");
            Number(parent, "Ground area (m²/plant)", "ground_area_m2", "0.4");
            Number(parent, "Water multiplier (0–1)", ScenarioModel.Water, "1");
            Number(parent, "Nitrogen multiplier (0–1)", ScenarioModel.Nitrogen, "1");
            parent.Add(Note("Blank values use native defaults or the static fallback for missing row values. PAR takes precedence over global light. The model uses the smaller of the two prescribed resource multipliers."));
        }

        void BuildSchedule(VisualElement parent, bool weather)
        {
            parent.Add(Note(weather
                ? "Paste tab-separated rows without a header. Columns are day, mean °C, PAR, global light, water, nitrogen and date label. Day and temperature are required. Leave optional cells blank."
                : "Enter one daily mean temperature (°C) per line. Light, water and nitrogen use the static values below."));
            if (weather && _draft.WeatherFile.Length != 0) parent.Add(Note("Embedded rows take precedence over the CSV path retained in this file."));
            var scroll = new ScrollView();
            scroll.style.maxHeight = 176;
            var input = new TextField { multiline = true, value = _scheduleText ?? _draft.ScheduleText() };
            input.style.minHeight = 84;
            input.RegisterValueChangedCallback(change => { _scheduleText = change.newValue; _message.text = "Daily rows have a pending edit."; });
            scroll.Add(input);
            parent.Add(scroll);
            parent.Add(new Button(() => Attempt(() => { CommitSchedule(); _message.text = "Daily schedule is ready."; })) { text = "Validate daily rows" });
        }

        void BuildEndpoints(VisualElement parent)
        {
            Field(parent, "Management stop day", "termination", DayText(_draft.ManagementDay), _draft.SetManagementDay);
            Field(parent, "First harvest day", "harvest", DayText(_draft.FirstHarvestDay), _draft.SetFirstHarvestDay);
            parent.Add(Note("Calendar days follow the crop's sowing or planting origin. Blank inherits crop settings. A zero disables that configured day. First harvest timing and physiological maturity are distinct from management termination."));
            Field(parent, "Safety limit (days)", "safety", DayText(_draft.MaximumDays), _draft.SetMaximumDays);
            parent.Add(Note("The safety limit is a numerical guard. Blank uses the native default. The crop and parameter set provide the lifecycle endpoint and origin."));
            Field(parent, "Run through day", "request", DayText(_requestedDay), text => _requestedDay = ScenarioModel.ReadRequestedDay(text));
            parent.Add(Note("Optional playback horizon for this run. Zero shows initialization. Blank requests the native endpoint. Native preflight checks schedule coverage through the request or an earlier hard bound."));
        }

        void BuildCropOptions(VisualElement parent)
        {
            if (_draft.Crop == "tomato")
            {
                CropChoice(parent, "Growth habit", "growth_habit", "indeterminate", "determinate");
                CropChoice(parent, "Harvest ripe fruit", "harvest", "remove_ripe", "keep_ripe");
                CropChoice(parent, "Side shoot removal", "side_shoot_removal", "true", "false");
                CropChoice(parent, "Age-based leaf removal", "leaf_removal", "true", "false");
                CropChoice(parent, "Topping", "topping", "true", "false");
                Field(parent, "Truss limit (1–40)", "truss", _draft.CropOption("truss_limit"), text => _draft.SetCropOption("truss_limit", text.Trim()));
            }
            else
            {
                CropChoice(parent, "Propagule", "propagule", "seed_tuber", "true_seed");
                CropChoice(parent, "Maturity class", "maturity_class", "mid", "early_determinate", "late_indeterminate");
            }
            parent.Add(Note("Leaving an option at its inherited value uses crop and parameter-set settings. Changing crop resets the named set and crop options."));
        }

        void CropChoice(VisualElement parent, string label, string key, params string[] choices)
        {
            var values = new[] { TemplateDefault }.Concat(choices).ToArray();
            string selected = _draft.CropOption(key);
            Choice(parent, label, values, selected.Length == 0 ? TemplateDefault : selected, value => _draft.SetCropOption(key, value == TemplateDefault ? "" : value));
        }

        void BuildFiles(VisualElement parent)
        {
            _idField = Field(parent, "Scenario ID", "id", _draft.Id, value => _draft.SetIdentity(value.Trim(), _draft.Label));
            Field(parent, "Scenario label", "label", _draft.Label, value => _draft.SetIdentity(string.IsNullOrEmpty(_draft.Id) ? "custom-scenario" : _draft.Id, value));
            var path = new TextField("Scenario JSON path") { value = _filePath };
            path.RegisterValueChangedCallback(change => _filePath = change.newValue);
            parent.Add(path);
            parent.Add(new Button(() => Attempt(() =>
            {
                var loaded = ScenarioModel.LoadFile(RequirePath());
                InstallDraft(loaded, null);
                _message.text = "Scenario loaded into the draft.";
            }, requireValidFields: false)) { text = "Load scenario JSON" });
            parent.Add(new Button(() => Attempt(() =>
            {
                _events.RequireApplied();
                CommitSchedule();
                _draft.SaveFile(RequirePath());
                _message.text = "Scenario draft saved.";
            })) { text = "Save scenario JSON" });
            parent.Add(Note("[M] mapped evidence · [E] estimate · [D] design choice · [?] unknown. Edits record new [D] input evidence and keep unaffected source records."));
            _evidence = new Foldout { text = "Input evidence", value = _open.TryGetValue("Input evidence", out bool visible) && visible };
            _evidence.RegisterValueChangedCallback(change => _open["Input evidence"] = change.newValue);
            parent.Add(_evidence);
        }

        string RequirePath() => string.IsNullOrWhiteSpace(_filePath) ? throw new FormatException("Enter a path for the scenario JSON.") : _filePath;
        static string DayText(int? day) => day?.ToString(CultureInfo.InvariantCulture) ?? "";

        void CommitSchedule()
        {
            if (_scheduleText == null) return;
            _draft.SetScheduleText(_scheduleText);
            _scheduleText = null;
        }

        void ForgetForcing()
        {
            _scheduleText = null;
            foreach (string key in new[] { "amplitude", "peak_day", "csv" }) Forget(key);
        }

        void Forget(string key)
        {
            _errors.Remove(key);
            _invalidText.Remove(key);
        }

        void Attempt(Action action, bool requireValidFields = true)
        {
            _message.text = "";
            try
            {
                if (requireValidFields && _errors.Count != 0) throw new FormatException(_errors.Values.First());
                action();
                RefreshDetails();
            }
            catch (Exception error) { _message.text = error.Message; }
        }

        void RefreshDetails()
        {
            _modelSummary.text = (_draft.UsesRadiation ? "Radiation drives the reduced dry-matter budget." : "Radiation is inactive for the current model selections.");
            if (_draft.GroupSelections.Length != 0) _modelSummary.text += " Group choices: " + _draft.GroupSelections + ".";
            if (_draft.AdditionalInputs.Length != 0) _modelSummary.text += " Imported inputs: " + _draft.AdditionalInputs + ".";
            _forcingSummary.text = _draft.ScheduleDays is int days ? "Coverage through day " + days + "." : "";
            if (!_errors.ContainsKey("id")) _idField.SetValueWithoutNotify(_draft.Id);
            _evidence.Clear();
            foreach (string entry in _draft.Evidence) _evidence.Add(Note(entry));
        }

        Foldout Section(string title)
        {
            var section = new Foldout { text = title, value = _open.TryGetValue(title, out bool visible) && visible };
            section.RegisterValueChangedCallback(change => _open[title] = change.newValue);
            _form.Add(section);
            return section;
        }

        void Number(VisualElement parent, string label, string key, string fallback)
        {
            var field = Field(parent, label, key, _draft.NumberText(key), value => _draft.SetNumber(key, value));
            if (fallback.Length != 0) field.tooltip = "Native fallback: " + fallback;
        }

        TextField Field(VisualElement parent, string label, string key, string current, Action<string> change)
        {
            var field = new TextField(label) { value = _invalidText.TryGetValue(key, out string invalid) ? invalid : current, isDelayed = true };
            field.RegisterValueChangedCallback(e =>
            {
                Attempt(() =>
                {
                    Forget(key);
                    try { change(e.newValue); }
                    catch (FormatException error)
                    {
                        _invalidText[key] = e.newValue;
                        _errors[key] = label + ". " + error.Message;
                        throw new FormatException(_errors[key], error);
                    }
                    if (_errors.Count != 0) _message.text = _errors.Values.First();
                }, requireValidFields: false);
            });
            parent.Add(field);
            return field;
        }

        DropdownField Choice(VisualElement parent, string label, IReadOnlyList<string> values, string current, Action<string> change)
        {
            var choices = values.ToList();
            var field = new DropdownField(label, choices, choices.IndexOf(current));
            field.RegisterValueChangedCallback(e =>
            {
                Attempt(() =>
                {
                    try { change(e.newValue); }
                    catch { field.SetValueWithoutNotify(e.previousValue); throw; }
                    if (_errors.Count != 0) _message.text = _errors.Values.First();
                }, requireValidFields: false);
            });
            parent.Add(field);
            return field;
        }

        static Label Note(string text) => new Label(text) { style = { whiteSpace = WhiteSpace.Normal, fontSize = 11, marginBottom = 4 } };
    }
}
