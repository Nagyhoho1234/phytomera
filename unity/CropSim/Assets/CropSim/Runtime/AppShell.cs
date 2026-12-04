using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using CropSim.Core;
using UnityEngine;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    /// <summary>Playback state of whichever backend is active (single-plant timeline, aligned pair, or W4 research run).</summary>
    internal readonly struct ShellPlayback
    {
        public readonly bool Available, Playing;
        public readonly int Index, Max;
        public readonly string Caption;
        public ShellPlayback(bool available, bool playing, int index, int max, string caption)
        { Available = available; Playing = playing; Index = index; Max = max; Caption = caption; }
    }

    /// <summary>
    /// The single application shell: top bar (Crop, Model profile, Scenario, Lessons) and a shared playback bar.
    /// It only presents state owned by the controller and polls it, so the legacy sidebar and the W4 research panel
    /// stay fully functional beneath it.
    /// </summary>
    internal sealed class AppShell
    {
        public const float TopHeight = 50, BottomHeight = 54, SidebarWidth = 372;
        static readonly Color Bar = new Color(.05f, .09f, .08f, .97f);
        static readonly Color Active = new Color(.30f, .58f, .42f), Idle = new Color(.125f, .21f, .18f);
        readonly SimulationController _owner;
        readonly string _language;
        readonly VisualElement _top = new VisualElement { name = "shell-bar" };
        readonly VisualElement _bottom = new VisualElement { name = "shell-playback" };
        readonly Dictionary<string, Button> _profileButtons = new Dictionary<string, Button>();
        Picker _crop, _scenario, _lessons;
        readonly Button _run = new Button { name = "shell-run" };
        readonly Button _play = new Button { name = "shell-play" };
        readonly Button _next = new Button { name = "shell-next" };
        readonly SliderInt _slider = new SliderInt(0, 0) { name = "shell-day", showInputField = false };
        readonly Label _caption = new Label { name = "shell-caption" };
        string _scenarioMode;
        bool _syncing;

        public AppShell(SimulationController owner, string language)
        {
            _owner = owner; _language = language;
            BuildTop();
            BuildBottom();
        }

        string T(string en, string hu) => _language == "hu" ? hu : en;

        public VisualElement Top => _top;
        public VisualElement Bottom => _bottom;

        void BuildTop()
        {
            _top.style.position = Position.Absolute; _top.style.left = 0; _top.style.right = 0; _top.style.top = 0; _top.style.height = TopHeight;
            _top.style.flexDirection = FlexDirection.Row; _top.style.alignItems = Align.Center; _top.style.backgroundColor = Bar;
            _top.style.paddingLeft = 12; _top.style.paddingRight = 12;
            _top.style.borderBottomWidth = 1; _top.style.borderBottomColor = new Color(.22f, .36f, .30f);
            var title = new Label("CropSim") { style = { fontSize = 18, unityFontStyleAndWeight = FontStyle.Bold, marginRight = 14 } };
            _top.Add(title);

            _crop = new Picker(T("Crop", "Növény"), ShellModel.Crops, 130) { name = "shell-crop" };
            _crop.Display = crop => ShellText.Crop(crop, _language);
            _crop.SetChoices(ShellModel.Crops);
            _crop.Changed += value => { if (!_syncing) _owner.TryUi(() => _owner.SelectCrop(value)); };
            _top.Add(_crop);

            var model = new VisualElement { name = "shell-profile", style = { flexDirection = FlexDirection.Row, alignItems = Align.Center, marginLeft = 12, marginRight = 12 } };
            model.Add(new Label(T("Model profile", "Modellprofil")) { style = { marginRight = 6 } });
            foreach (var profile in ShellModel.Profiles)
            {
                var button = new Button { name = "shell-profile-" + profile.Code, text = _language == "hu" ? profile.LabelHu : profile.Label, tooltip = ShellText.ProfileTooltip(profile, _language) };
                button.style.marginLeft = 2; button.style.marginRight = 2;
                if (!profile.Enabled) { button.SetEnabled(false); button.tooltip = ShellText.ProfileTooltip(profile, _language); button.userData = "reserved"; }
                string code = profile.Code;
                button.clicked += () => _owner.TryUi(() => _owner.SelectProfile(code));
                _profileButtons[code] = button;
                model.Add(button);
            }
            _top.Add(model);

            _scenario = new Picker(T("Scenario", "Forgatókönyv"), ShellModel.SinglePlantScenarios, 170) { name = "shell-scenario" };
            _scenario.Display = label => ShellText.Scenario(label, _language);
            _scenario.SetChoices(ShellModel.SinglePlantScenarios);
            _scenario.Changed += value => { if (!_syncing) _owner.TryUi(() => _owner.SelectScenario(value)); };
            _top.Add(_scenario);
            _run.text = T("Run", "Futtatás");
            _run.clicked += () => _owner.TryUi(_owner.RunSelectedScenario);
            _run.AddToClassList("cropsim-primary");
            _run.style.marginLeft = 6;
            _top.Add(_run);

            var spacer = new VisualElement { style = { flexGrow = 1 } };
            _top.Add(spacer);
            _lessons = new Picker(T("Lessons", "Leckék"), LessonCatalog.All.Select(l => l.MenuTitle(_language)).ToList(), 0, menuRight: true, showValue: false)
            {
                name = "shell-lessons",
                tooltip = T("Guided lessons: two preset scenarios, an explanation and a fixed camera path", "Vezetett leckék: két előre beállított forgatókönyv, magyarázat és rögzített kamerapálya")
            };
            _lessons.Changed += value =>
            {
                if (_syncing) return;
                int index = LessonCatalog.All.ToList().FindIndex(l => l.MenuTitle(_language) == value);
                if (index >= 0) _owner.StartLesson(LessonCatalog.All[index].Id);
            };
            _top.Add(_lessons);
            _top.schedule.Execute(Refresh).Every(120);
        }

        void BuildBottom()
        {
            _bottom.style.position = Position.Absolute; _bottom.style.bottom = 0; _bottom.style.right = 0; _bottom.style.left = 0; _bottom.style.height = BottomHeight;
            _bottom.style.flexDirection = FlexDirection.Row; _bottom.style.alignItems = Align.Center; _bottom.style.backgroundColor = Bar;
            _bottom.style.paddingLeft = 12; _bottom.style.paddingRight = 12;
            _bottom.style.borderTopWidth = 1; _bottom.style.borderTopColor = new Color(.22f, .36f, .30f);
            _play.text = T("Play / pause", "Lejátszás / szünet");
            _play.clicked += () => _owner.TryUi(_owner.ShellTogglePlay);
            _next.text = T("Next day", "Következő nap");
            _next.clicked += () => _owner.TryUi(_owner.ShellStep);
            _slider.style.flexGrow = 1; _slider.style.marginLeft = 12; _slider.style.marginRight = 12;
            _slider.RegisterValueChangedCallback(e => { if (!_syncing) _owner.TryUi(() => _owner.ShellSeek(e.newValue)); });
            _caption.style.minWidth = 230; _caption.style.whiteSpace = WhiteSpace.Normal; _caption.style.fontSize = 12;
            _bottom.Add(_play); _bottom.Add(_next); _bottom.Add(_slider); _bottom.Add(_caption);
            _bottom.Add(new Button(() => _owner.TryUi(_owner.ShellCopyTable)) { name = "shell-copy", text = T("Copy table", "Táblázat másolása") });
            _bottom.Add(new Button(() => _owner.TryUi(_owner.ShellExport)) { name = "shell-export", text = T("Export", "Exportálás") });
        }

        /// <summary>Pulls controller state into the controls; never raises edits back.</summary>
        public void Refresh()
        {
            _syncing = true;
            try
            {
                string profile = _owner.ActiveProfile;
                bool research = profile == ShellModel.W4;
                foreach (var pair in _profileButtons)
                {
                    bool selected = pair.Key == profile;
                    pair.Value.style.backgroundColor = selected ? Active : Idle;
                    pair.Value.style.unityFontStyleAndWeight = selected ? FontStyle.Bold : FontStyle.Normal;
                }
                _crop.SetValueWithoutNotify(research ? "tomato" : _owner.CurrentCrop);
                _crop.SetEnabled(!research && !_owner.IsBusy);
                _crop.Tooltip = research ? T("The W4 research profile is a tomato (Twiggy Red) model.", "A W4 kutatási profil paradicsom (Twiggy Red) modell.") : "";
                string mode = research ? "w4" : profile == ShellModel.Yield ? "yield" : "sp";
                if (mode != _scenarioMode)
                {
                    _scenarioMode = mode;
                    _scenario.SetChoices(research ? ShellModel.W4Scenarios : mode == "yield" ? ShellModel.YieldScenarios : ShellModel.SinglePlantScenarios);
                }
                _run.text = research ? T("Open / run", "Megnyitás / futtatás") : T("Run", "Futtatás");
                _run.SetEnabled(!_owner.IsBusy);
                var state = _owner.ShellPlaybackState();
                _slider.SetEnabled(state.Available);
                _play.SetEnabled(state.Available);
                _next.SetEnabled(state.Available && state.Index < state.Max);
                _slider.highValue = Math.Max(0, state.Max);
                _slider.SetValueWithoutNotify(Math.Max(0, Math.Min(state.Index, state.Max)));
                _play.text = state.Playing ? T("Pause", "Szünet") : T("Play", "Lejátszás");
                _caption.text = UiText.Translate(state.Caption, _language);
            }
            finally { _syncing = false; }
        }

        public string ScenarioChoice => _scenario.Value;
        public void SetScenarioValue(string label) => _scenario.SetValueWithoutNotify(label);
        public string ScenarioMode => _scenarioMode;
    }

    /// <summary>Explanation panel for a guided lesson, with the key metric chart (A green, B amber, B minus A blue).</summary>
    internal sealed class LessonPanel : VisualElement
    {
        readonly SimulationController _owner;
        readonly Lesson _lesson;
        readonly string _language;
        readonly ComparisonChart _values = new ComparisonChart(false), _deltas = new ComparisonChart(true);
        readonly Label _readout = new Label { name = "lesson-readout" };
        readonly Label _yieldProvenance = new Label { name = "lesson-yield-provenance" }, _yieldNote = new Label { name = "lesson-yield-note" };
        string _metric;

        public LessonPanel(SimulationController owner, Lesson lesson, string language, string metric)
        {
            _owner = owner; _lesson = lesson; _language = language; _metric = metric;
            name = "lesson-panel";
            style.position = Position.Absolute; style.right = 12; style.top = AppShell.TopHeight + 12; style.width = 392;
            style.backgroundColor = new Color(.035f, .055f, .09f, .94f);
            style.paddingLeft = 14; style.paddingRight = 14; style.paddingTop = 12; style.paddingBottom = 12;
            style.borderTopWidth = style.borderBottomWidth = style.borderLeftWidth = style.borderRightWidth = 1;
            style.borderTopColor = style.borderBottomColor = style.borderLeftColor = style.borderRightColor = new Color(.30f, .58f, .42f);
            string T(string en, string hu) => language == "hu" ? hu : en;
            var header = new VisualElement { style = { flexDirection = FlexDirection.Row, alignItems = Align.Center } };
            header.Add(new Label(T("Lesson", "Lecke")) { style = { fontSize = 11, color = new Color(.6f, .85f, .7f), flexGrow = 1 } });
            header.Add(new Button(owner.EndLesson) { name = "lesson-close", text = T("Close lesson", "Lecke bezárása") });
            Add(header);
            Add(new Label(lesson.Title(language)) { name = "lesson-title", style = { fontSize = 17, unityFontStyleAndWeight = FontStyle.Bold, whiteSpace = WhiteSpace.Normal, marginBottom = 6 } });
            Add(new Label(lesson.Body(language)) { name = "lesson-body", style = { whiteSpace = WhiteSpace.Normal, fontSize = 12, marginBottom = 6 } });
            Add(new Label(T("A: ", "A: ") + ShellText.Text(lesson.A.Label, language) + "\n" + T("B: ", "B: ") + ShellText.Text(lesson.B.Label, language))
                { name = "lesson-runs", style = { whiteSpace = WhiteSpace.Normal, fontSize = 12, marginBottom = 4 } });
            Add(new Label(lesson.Honesty(language)) { name = "lesson-honesty", style = { whiteSpace = WhiteSpace.Normal, fontSize = 11, color = new Color(1, .77f, .36f), marginBottom = 6 } });
            Add(new Label(T("Key metric: ", "Kulcsmutató: ") + ShellText.Metric(metric, language)) { name = "lesson-metric", style = { fontSize = 12, unityFontStyleAndWeight = FontStyle.Bold, whiteSpace = WhiteSpace.Normal } });
            _values.style.height = 96; _deltas.style.height = 60;
            Add(_values); Add(_deltas);
            Add(new Label(T("A green   B amber   B − A blue", "A zöld   B borostyán   B − A kék")) { style = { fontSize = 11 } });
            _readout.style.fontSize = 11; _readout.style.whiteSpace = WhiteSpace.Normal;
            Add(_readout);
            if (lesson.IsYield)
            {
                _yieldProvenance.style.fontSize = 11; _yieldProvenance.style.whiteSpace = WhiteSpace.Normal; _yieldProvenance.style.marginTop = 4; Add(_yieldProvenance);
                _yieldNote.style.fontSize = 11; _yieldNote.style.whiteSpace = WhiteSpace.Normal; _yieldNote.style.marginTop = 4; _yieldNote.style.color = new Color(1, .77f, .36f); Add(_yieldNote);
            }
            var free = new Toggle(T("Free camera (release the fixed path)", "Szabad kamera (a rögzített pálya feloldása)")) { name = "lesson-free-camera", value = owner.FreeCamera };
            free.RegisterValueChangedCallback(e => owner.FreeCamera = e.newValue);
            Add(free);
            var record = new Button(() => owner.TryUi(owner.RecordLessonVideo)) { name = "lesson-record", text = T("Record lesson video", "Lecke videó rögzítése") };
            record.tooltip = T("Off-screen recording of both plants along the lesson camera path to lesson_<id>.mp4 in the output folder", "Mindkét növény kép nélküli (off-screen) rögzítése a lecke kamerapályáján a kimeneti mappába: lesson_<id>.mp4");
            record.style.marginTop = 4;
            Add(record);
            // The text is long: keep the header fixed and scroll the rest between the two bars.
            style.bottom = AppShell.BottomHeight + 12;
            var scroll = new ScrollView(ScrollViewMode.Vertical) { name = "lesson-scroll", style = { flexGrow = 1 } };
            foreach (var child in Children().Skip(1).ToList()) scroll.Add(child);
            Add(scroll);
            schedule.Execute(Refresh).Every(150);
        }

        public string Metric => _metric;

        public void Refresh()
        {
            var frames = _owner.ComparisonFrames;
            int index = _owner.ComparisonIndex;
            _values.Bind(frames, _metric, index);
            _deltas.Bind(frames, _metric, index);
            var frame = index >= 0 && index < frames.Count ? frames[index] : null;
            string Number(double? v) => v?.ToString("G5", CultureInfo.InvariantCulture) ?? "n/a";
            if (_lesson.IsYield)
            {
                var report = _owner.Report;
                _yieldProvenance.text = report == null ? "" : YieldView.ProvenanceLine(YieldProvenance.Parse(report.Provenance), _language);
                var shown = frame?.A;
                _yieldNote.text = YieldView.LeafAreaNote(shown?.Measurement(YieldView.LeafAreaY), shown?.Measurement(YieldView.LeafAreaDisplay), _language,
                    shown?.Measurement(YieldView.PreEmergence) > 0.5, shown?.Measurement(YieldView.LeafCapRatio) is double cap && cap <= 1.0 + 1e-9) ?? "";
            }
            _readout.text = frame == null ? "" : (_language == "hu" ? "nap " : "day ") + frame.Day.ToString(CultureInfo.InvariantCulture)
                + " · A " + Number(frame.A?.Measurement(_metric)) + " · B " + Number(frame.B?.Measurement(_metric)) + " · B − A " + Number(frame.Delta(_metric));
        }
    }

    /// <summary>A button that opens a small list of choices. Used instead of DropdownField so it renders the same on every surface.</summary>
    internal sealed class Picker : VisualElement
    {
        readonly Button _button = new Button();
        readonly VisualElement _menu = new VisualElement();
        readonly string _label;
        readonly bool _showValue, _menuRight;
        IReadOnlyList<string> _choices;
        string _value;
        public event Action<string> Changed;
        /// <summary>Text shown for a choice; the choice itself (the value) stays the identifier the code uses.</summary>
        public Func<string, string> Display { get; set; } = choice => choice;

        public Picker(string label, IReadOnlyList<string> choices, float width, bool menuRight = false, bool showValue = true, bool inline = false)
        {
            _label = label; _showValue = showValue; _menuRight = menuRight;
            style.marginRight = 8;
            _button.style.minWidth = width; _button.style.unityTextAlign = TextAnchor.MiddleLeft; _button.style.marginLeft = 0; _button.style.marginRight = 0;
            _button.clicked += () => SetMenu(_menu.style.display.value == DisplayStyle.None);
            Add(_button);
            if (!inline)
            {
                _menu.style.position = Position.Absolute; _menu.style.top = 34;
                if (menuRight) _menu.style.right = 0; else _menu.style.left = 0;
            }
            _menu.style.minWidth = width + 20; _menu.style.backgroundColor = new Color(.06f, .11f, .09f, .99f); _menu.style.display = DisplayStyle.None;
            _menu.style.borderTopWidth = _menu.style.borderBottomWidth = _menu.style.borderLeftWidth = _menu.style.borderRightWidth = 1;
            _menu.style.borderTopColor = _menu.style.borderBottomColor = _menu.style.borderLeftColor = _menu.style.borderRightColor = new Color(.32f, .45f, .40f);
            _menu.RegisterCallback<PointerLeaveEvent>(_ => SetMenu(false));
            Add(_menu);
            SetChoices(choices);
        }

        public string Tooltip { get => _button.tooltip; set => _button.tooltip = value; }
        public string Value => _value;
        public IReadOnlyList<string> Choices => _choices;
        public new void SetEnabled(bool enabled) => _button.SetEnabled(enabled);

        public void SetChoices(IReadOnlyList<string> choices)
        {
            _choices = choices;
            _menu.Clear();
            foreach (string choice in choices)
            {
                string captured = choice;
                var item = new Button(() => { SetValueWithoutNotify(captured); SetMenu(false); Changed?.Invoke(captured); }) { text = Display(choice), name = "pick-" + choice };
                item.style.unityTextAlign = TextAnchor.MiddleLeft; item.style.marginLeft = 0; item.style.marginRight = 0; item.style.marginTop = 1; item.style.marginBottom = 0;
                _menu.Add(item);
            }
            SetValueWithoutNotify(choices.Count > 0 && (_value == null || !choices.Contains(_value)) ? choices[0] : _value);
        }

        public void SetValueWithoutNotify(string value)
        {
            _value = value;
            _button.text = _showValue ? _label + ": " + (value == null ? "" : Display(value)) + "  ▾" : _label + "  ▾";
        }

        void SetMenu(bool open) => _menu.style.display = open ? DisplayStyle.Flex : DisplayStyle.None;
    }}
