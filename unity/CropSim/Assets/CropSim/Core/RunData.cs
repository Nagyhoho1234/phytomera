using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;

namespace CropSim.Core
{
    /// <summary>A frozen copy of scenario input and its optional caller-selected execution horizon.</summary>
    public sealed class ScenarioRunRequest
    {
        internal ScenarioRunRequest(string inputJson, int? requestedDay)
        {
            InputJson = inputJson;
            RequestedDay = requestedDay;
        }

        public string InputJson { get; }
        public int? RequestedDay { get; }
    }

    [Serializable]
    public sealed class DaySummary
    {
        public int Day;
        public string Stage = "";
        public string StateHash = "";
        public IReadOnlyList<string> AppliedManagementEvents = Array.Empty<string>();
        public Dictionary<string, double> Metrics = new Dictionary<string, double>();
        public double Get(string name) => Metrics.TryGetValue(name, out var value) ? value : 0;
        public double? Measurement(string name) => Metrics.TryGetValue(name, out double value) && !double.IsNaN(value) && !double.IsInfinity(value) ? value : (double?)null;
    }

    public sealed class RunReport
    {
        public string Crop = "", Variant = "B", Language = "en", Lifecycle = "", Provenance = "";
        public string ProvenanceSummary = "";
        public string SubmittedInput;
        public string CommittedInput;
        public string StopReason = "";
        public int? RequestedDay, EmergenceDay;
        public bool Terminal;
        public ulong Seed;
        public List<DaySummary> Days = new List<DaySummary>();
        public const string EvidenceStatement = "Simulated, literature-driven data; not observations or a validated yield forecast.";
    }

    /// <summary>Presentation only: scrubbing never changes or reruns biological state.</summary>
    public sealed class Timeline
    {
        readonly List<DaySummary> _days = new List<DaySummary>();
        int _index;
        public IReadOnlyList<DaySummary> Days => _days;
        public int Index => _index;
        public bool Playing { get; set; }
        public DaySummary Current => _days.Count == 0 ? null : _days[_index];
        public void Load(IEnumerable<DaySummary> days)
        {
            if (days == null) throw new ArgumentNullException(nameof(days));
            var incoming = days.ToList();
            for (int i = 0; i < incoming.Count; i++)
            {
                if (incoming[i] == null || incoming[i].Day < 0 || (i > 0 && incoming[i].Day <= incoming[i - 1].Day))
                    throw new ArgumentException("Days must be nonnegative and strictly increasing.", nameof(days));
            }
            _days.Clear(); _days.AddRange(incoming); _index = 0; Playing = false;
        }
        public DaySummary SeekIndex(int index)
        {
            if (_days.Count == 0) throw new InvalidOperationException("No run loaded.");
            _index = Math.Max(0, Math.Min(_days.Count - 1, index));
            return Current;
        }
        public bool Step(int increment = 1)
        {
            if (_days.Count == 0) return false;
            int previous = _index;
            SeekIndex(_index + increment);
            if (_index == _days.Count - 1) Playing = false;
            return previous != _index;
        }
    }

    public readonly struct SeriesStats
    {
        public readonly int Count;
        public readonly double Min, Max, Mean, StandardDeviation;
        public SeriesStats(IEnumerable<double> input)
        {
            if (input == null) throw new ArgumentNullException(nameof(input));
            int n = 0; double mean = 0, m2 = 0, min = double.PositiveInfinity, max = double.NegativeInfinity;
            foreach (double x in input)
            {
                if (double.IsNaN(x) || double.IsInfinity(x)) throw new ArgumentException("Series contains a nonfinite value.");
                n++; double delta = x - mean; mean += delta / n; m2 += delta * (x - mean);
                min = Math.Min(min, x); max = Math.Max(max, x);
            }
            Count = n; Mean = n == 0 ? 0 : mean; Min = n == 0 ? 0 : min; Max = n == 0 ? 0 : max;
            StandardDeviation = n > 1 ? Math.Sqrt(m2 / (n - 1)) : 0;
        }
    }

    public static class TableExport
    {
        public static string Tsv(IEnumerable<DaySummary> input)
        {
            var days = input?.ToList() ?? throw new ArgumentNullException(nameof(input));
            var keys = days.SelectMany(d => d.Metrics.Keys).Distinct().OrderBy(k => k, StringComparer.Ordinal).ToArray();
            var text = new StringBuilder("day\tstage\tstate_hash");
            foreach (string key in keys) text.Append('\t').Append(Cell(key));
            text.Append('\n');
            foreach (var day in days)
            {
                text.Append(day.Day.ToString(CultureInfo.InvariantCulture)).Append('\t').Append(Cell(day.Stage)).Append('\t').Append(Cell(day.StateHash));
                foreach (string key in keys) text.Append('\t').Append(day.Metrics.TryGetValue(key, out double value) ? value.ToString("R", CultureInfo.InvariantCulture) : "");
                text.Append('\n');
            }
            return text.ToString();
        }
        static string Cell(string value) => (value ?? "").Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ');
    }

    public static class Labels
    {
        static readonly Dictionary<string, string[]> Values = new Dictionary<string, string[]>
        {
            {"title",new[]{"Crop development simulator","Növényfejlődési szimulátor"}},
            {"run",new[]{"Run scenario","Forgatókönyv futtatása"}},
            {"play",new[]{"Play / pause","Lejátszás / szünet"}},
            {"step",new[]{"Next day","Következő nap"}},
            {"copy",new[]{"Copy table","Táblázat másolása"}},
            {"export",new[]{"Export report","Jelentés exportálása"}},
            {"record",new[]{"Record growth video","Növekedési videó készítése"}},
            {"day",new[]{"Day","Nap"}},
            {"report",new[]{"Simulation report","Szimulációs jelentés"}},
            {"crop",new[]{"Crop","Növény"}},
            {"lifecycle",new[]{"Lifecycle and stop condition","Életciklus és leállási feltétel"}},
            {"evidence",new[]{RunReport.EvidenceStatement,"Szimulált, szakirodalmi adatok; nem megfigyelések vagy validált termés-előrejelzés."}}
        };
        public static string Get(string key, string language)
        {
            if (!Values.TryGetValue(key, out var pair)) throw new KeyNotFoundException("Missing translation: " + key);
            if (language != "en" && language != "hu") throw new ArgumentException("Language must be en or hu.", nameof(language));
            return pair[language == "hu" ? 1 : 0];
        }
        public static IEnumerable<string> Keys => Values.Keys;
    }
}
