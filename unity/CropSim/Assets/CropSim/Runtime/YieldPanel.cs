using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using CropSim.Core;
using UnityEngine;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    /// <summary>Single- or multi-series chart of one run over its days, with a marker for the shown day. Missing values break the line.</summary>
    internal sealed class SeriesChart : VisualElement
    {
        readonly List<(Func<DaySummary, double?> Value, Color Color)> _series = new List<(Func<DaySummary, double?>, Color)>();
        IReadOnlyList<DaySummary> _days;
        int _index;

        public SeriesChart() { generateVisualContent += Draw; }
        public void SetSeries(params (Func<DaySummary, double?> Value, Color Color)[] series) { _series.Clear(); _series.AddRange(series); MarkDirtyRepaint(); }
        public void Bind(IReadOnlyList<DaySummary> days, int index) { _days = days; _index = index; MarkDirtyRepaint(); }

        void Draw(MeshGenerationContext context)
        {
            if (_days == null || _days.Count < 2 || _series.Count == 0 || contentRect.width < 5 || contentRect.height < 5) return;
            var present = _series.SelectMany(s => _days.Select(s.Value)).Where(v => v.HasValue).Select(v => v.Value).ToArray();
            if (present.Length == 0) return;
            double min = Math.Min(0, present.Min()), max = present.Max();
            if (max <= min) max = min + 1;
            float w = contentRect.width - 4, h = contentRect.height - 4;
            float X(int i) => 2 + w * i / Math.Max(1, _days.Count - 1);
            float Y(double v) => 2 + h * (float)((max - v) / (max - min));
            var p = context.painter2D;
            p.lineWidth = 1; p.strokeColor = new Color(.30f, .43f, .56f);
            p.BeginPath(); p.MoveTo(new Vector2(2, Y(0))); p.LineTo(new Vector2(w + 2, Y(0))); p.Stroke();
            int marker = Math.Max(0, Math.Min(_index, _days.Count - 1));
            p.BeginPath(); p.MoveTo(new Vector2(X(marker), 2)); p.LineTo(new Vector2(X(marker), h + 2)); p.Stroke();
            foreach (var (value, color) in _series)
            {
                p.strokeColor = color; p.lineWidth = 2; p.BeginPath();
                bool previous = false;
                for (int i = 0; i < _days.Count; i++)
                {
                    var v = value(_days[i]);
                    if (!v.HasValue) { previous = false; continue; }
                    var point = new Vector2(X(i), Y(v.Value));
                    if (previous) p.LineTo(point); else { p.MoveTo(point); p.LineTo(point + new Vector2(0, .8f)); }
                    previous = true;
                }
                p.Stroke();
            }
        }
    }

    /// <summary>Yield and fruit panel for a run of the coupled yield model: cumulative harvested yield, standing fruit and LAI,
    /// with the model's provenance counts and the note that the model's leaf area differs from the displayed architecture.</summary>
    internal sealed class YieldPanel : VisualElement
    {
        static readonly Color Green = new Color(.23f, .9f, .63f), Amber = new Color(1, .77f, .36f);
        readonly SimulationController _owner;
        readonly string _language;
        readonly SeriesChart _harvest = new SeriesChart(), _standing = new SeriesChart(), _leaf = new SeriesChart();
        readonly Label _readout = new Label { name = "yield-readout" }, _provenance = new Label { name = "yield-provenance" },
            _source = new Label { name = "yield-source" }, _note = new Label { name = "yield-leaf-note" }, _chartTitle = new Label { name = "yield-chart-title" };
        readonly Button _mass = new Button { name = "yield-mass" }, _basis = new Button { name = "yield-basis" };
        bool _fresh = true, _perPlant = true;
        Label _honesty;
        YieldProvenance _parsed;
        string _parsedFrom;

        static (Func<DaySummary, double?>, Color) S(Func<DaySummary, double?> value, Color color) => (value, color);

        public YieldPanel(SimulationController owner, string language)
        {
            _owner = owner; _language = language;
            name = "yield-panel";
            style.position = Position.Absolute; style.right = 12; style.top = AppShell.TopHeight + 12; style.width = 392;
            style.backgroundColor = new Color(.035f, .055f, .09f, .94f);
            style.paddingLeft = 14; style.paddingRight = 14; style.paddingTop = 12; style.paddingBottom = 12;
            style.borderTopWidth = style.borderBottomWidth = style.borderLeftWidth = style.borderRightWidth = 1;
            style.borderTopColor = style.borderBottomColor = style.borderLeftColor = style.borderRightColor = new Color(.30f, .58f, .42f);
            string T(string en, string hu) => language == "hu" ? hu : en;
            Add(new Label(T("Yield and fruit", "Termés és gyümölcs")) { name = "yield-title", style = { fontSize = 17, unityFontStyleAndWeight = FontStyle.Bold, marginBottom = 4 } });
            _source.style.fontSize = 11; _source.style.whiteSpace = WhiteSpace.Normal; _source.style.color = new Color(.6f, .85f, .7f); Add(_source);
            var toggles = new VisualElement { style = { flexDirection = FlexDirection.Row, marginTop = 6, marginBottom = 4 } };
            foreach (var button in new[] { _mass, _basis }) { button.style.flexGrow = 1; button.style.flexBasis = 0; button.style.whiteSpace = WhiteSpace.Normal; button.style.fontSize = 11; }
            _mass.clicked += () => { _fresh = !_fresh; Refresh(); };
            _basis.clicked += () => { _perPlant = !_perPlant; Refresh(); };
            toggles.Add(_mass); toggles.Add(_basis);
            Add(toggles);
            _chartTitle.style.fontSize = 12; _chartTitle.style.unityFontStyleAndWeight = FontStyle.Bold; _chartTitle.style.whiteSpace = WhiteSpace.Normal; Add(_chartTitle);
            _harvest.style.height = 110; Add(_harvest);
            Add(new Label(T("Standing fruit on the plant (g DM per plant)", "A növényen lévő termés (g szárazanyag/növény)")) { style = { fontSize = 12, unityFontStyleAndWeight = FontStyle.Bold, marginTop = 6 } });
            _standing.style.height = 56; Add(_standing);
            Add(new Label(T("Leaf area per plant (m²): model LAI green, displayed architecture amber", "Levélfelület növényenként (m²): modell-LAI zöld, megjelenített architektúra borostyán")) { style = { fontSize = 12, unityFontStyleAndWeight = FontStyle.Bold, marginTop = 6, whiteSpace = WhiteSpace.Normal } });
            _leaf.style.height = 56; Add(_leaf);
            _readout.style.fontSize = 11; _readout.style.whiteSpace = WhiteSpace.Normal; _readout.style.marginTop = 6; Add(_readout);
            _note.style.fontSize = 11; _note.style.whiteSpace = WhiteSpace.Normal; _note.style.marginTop = 4; _note.style.color = new Color(1, .77f, .36f); Add(_note);
            _provenance.style.fontSize = 11; _provenance.style.whiteSpace = WhiteSpace.Normal; _provenance.style.marginTop = 4; Add(_provenance);
            _honesty = new Label(YieldView.Honesty(language)) { name = "yield-honesty", style = { fontSize = 11, whiteSpace = WhiteSpace.Normal, marginTop = 4, color = new Color(1, .77f, .36f) } };
            Add(_honesty);
            _standing.SetSeries(S(d => d.Measurement(YieldView.StandingFruit), Green));
            _leaf.SetSeries(S(d => d.Measurement(YieldView.LeafAreaY), Green), S(d => d.Measurement(YieldView.LeafAreaDisplay), Amber));
            style.display = DisplayStyle.None;
            schedule.Execute(Refresh).Every(150);
        }

        public bool ShowingYield => resolvedStyle.display != DisplayStyle.None;
        public bool FreshMass { get => _fresh; set { _fresh = value; Refresh(); } }
        public bool PerPlant { get => _perPlant; set { _perPlant = value; Refresh(); } }

        public void Refresh()
        {
            var report = _owner.Report;
            bool show = report != null && _owner.ActiveLesson == null && !_owner.ResearchVisible && YieldView.HasYield(report.Days);
            style.display = show ? DisplayStyle.Flex : DisplayStyle.None;
            if (!show) return;
            string T(string en, string hu) => _language == "hu" ? hu : en;
            if (!ReferenceEquals(_parsedFrom, report.Provenance)) { _parsed = YieldProvenance.Parse(report.Provenance); _parsedFrom = report.Provenance; }
            var days = report.Days;
            int index = Math.Max(0, days.FindIndex(d => d.Day == _owner.CurrentDay));
            _mass.text = _fresh ? T("Showing fresh mass. Switch to dry matter", "Friss tömeg. Váltás szárazanyagra") : T("Showing dry matter. Switch to fresh mass", "Szárazanyag. Váltás friss tömegre");
            _basis.text = _perPlant ? T("Showing per plant. Switch to per m²", "Növényenként. Váltás m²-enkéntire") : T("Showing per m². Switch to per plant", "m²-enként. Váltás növényenkénti");
            string key = YieldView.HarvestKey(_fresh, _perPlant);
            _chartTitle.text = YieldView.HarvestLabel(_fresh, _perPlant, _language) + " [" + YieldView.HarvestUnit(_fresh, _perPlant) + "]";
            _harvest.SetSeries(S(d => d.Measurement(key), Green));
            _harvest.Bind(days, index); _standing.Bind(days, index); _leaf.Bind(days, index);
            string N(double? v) => v?.ToString("0.##", CultureInfo.InvariantCulture) ?? "n/a";
            var day = days[index];
            _readout.text = T("Day ", "Nap ") + day.Day.ToString(CultureInfo.InvariantCulture)
                + " · " + T("harvested ", "leszedve ") + N(day.Measurement(key)) + " " + YieldView.HarvestUnit(_fresh, _perPlant)
                + " · " + T("standing fruit ", "termés a növényen ") + N(day.Measurement(YieldView.StandingFruit)) + " g DM"
                + " · LAI " + N(day.Measurement(YieldView.Lai))
                + (day.Measurement(YieldView.FruitCount).HasValue ? " · " + T("fruit on plant ", "termés a növényen ") + N(day.Measurement(YieldView.FruitCount)) : "");
            if (_honesty != null) _honesty.text = YieldView.Honesty(_parsed, _language);  // model attribution follows the run's yield model
            string note = YieldView.LeafAreaNote(day.Measurement(YieldView.LeafAreaY), day.Measurement(YieldView.LeafAreaDisplay), _language,
                day.Measurement(YieldView.PreEmergence) > 0.5, day.Measurement(YieldView.LeafCapRatio) is double cap && cap <= 1.0 + 1e-9);
            _note.text = note ?? ""; _note.style.display = note == null ? DisplayStyle.None : DisplayStyle.Flex;
            _provenance.text = YieldView.ProvenanceLine(_parsed, _language);
            _source.text = YieldView.Source(_parsed, _language);
        }
    }
}
