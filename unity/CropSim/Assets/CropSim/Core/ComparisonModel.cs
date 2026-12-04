using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    public enum ComparisonSlot { A, B }
    public enum ComparisonAlignment { Chronological, Emergence }

    public sealed class ComparisonFrame
    {
        internal ComparisonFrame(int day, DaySummary a, DaySummary b) { Day = day; A = a; B = b; }
        public int Day { get; }
        public DaySummary A { get; }
        public DaySummary B { get; }
        public DaySummary For(ComparisonSlot slot) => slot == ComparisonSlot.A ? A : B;
        public double? Delta(string metric)
        {
            double? result = B?.Measurement(metric) - A?.Measurement(metric);
            return result.HasValue && !double.IsInfinity(result.Value) ? result : null;
        }
    }

    public sealed class InputDifference
    {
        internal InputDifference(string path, JToken a, JToken b)
        {
            Path = path;
            A = a?.ToString(Formatting.None);
            B = b?.ToString(Formatting.None);
        }
        public string Path { get; }
        public string A { get; }
        public string B { get; }
    }

    public static class ComparisonModel
    {
        static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;

        public static bool CanAlignEmergence(RunReport a, RunReport b) => a?.EmergenceDay != null && b?.EmergenceDay != null;
        public static string AlignmentLabel(ComparisonAlignment alignment) => alignment == ComparisonAlignment.Emergence ? "Days since emergence" : "Calendar day from initialization";

        public static IReadOnlyList<ComparisonFrame> Align(RunReport a, RunReport b, ComparisonAlignment alignment)
        {
            bool emergence = alignment == ComparisonAlignment.Emergence;
            if (emergence && !CanAlignEmergence(a, b)) throw new InvalidOperationException("Emergence alignment requires a committed emergence day in both runs.");
            var left = Index(a, emergence);
            var right = Index(b, emergence);
            var occupied = left.Keys.Concat(right.Keys).ToArray();
            if (occupied.Length == 0) return Array.Empty<ComparisonFrame>();
            int first = occupied.Min(), last = occupied.Max();
            return Enumerable.Range(first, last - first + 1).Select(day =>
            {
                left.TryGetValue(day, out var frameA);
                right.TryGetValue(day, out var frameB);
                return new ComparisonFrame(day, frameA, frameB);
            }).ToArray();
        }

        static Dictionary<int, DaySummary> Index(RunReport report, bool emergence)
        {
            int origin = emergence ? report.EmergenceDay.Value : 0;
            return report?.Days.ToDictionary(day => day.Day - origin) ?? new Dictionary<int, DaySummary>();
        }

        public static IReadOnlyList<string> Metrics(RunReport a, RunReport b) =>
            (a?.Days ?? Enumerable.Empty<DaySummary>()).Concat(b?.Days ?? Enumerable.Empty<DaySummary>())
                .SelectMany(day => day.Metrics.Keys).Distinct(StringComparer.Ordinal).OrderBy(key => key, StringComparer.Ordinal).ToArray();

        public static string MetricLabel(string metric)
        {
            if (string.IsNullOrEmpty(metric)) return "";
            switch (metric)
            {
                case "height_m": return "Height (m)";
                case "leaf_area_m2": return "Leaf area (m²)";
                case "biomass_g": case "fresh_biomass_g": return "Fresh biomass (g)";
                case "dry_biomass_g": return "Dry biomass (gDM)";
                case "carbon_g": return "Cumulative assimilated dry matter (gDM, legacy S alias)";
                case "harvest_g": return "Fresh harvest (g)";
                case "harvest_dry_g": return "Dry harvest (gDM)";
                case "nonstructural_reserve_dry_g": return "Non-structural reserve (gDM)";
                case "total_dry_matter_g": return "Dry matter incl. reserve (gDM)";
                case "temperature_degC": return "Temperature (°C)";
                case "yield_fw_har_g_plant": return "Cumulative harvested yield (g fresh mass per plant)";
                case "yield_fw_har_kg_m2": return "Cumulative harvested yield (kg fresh mass per m²)";
                case "yield_dm_har_g_plant": return "Cumulative harvested yield (g dry matter per plant)";
                case "yield_dm_har_g_m2": return "Cumulative harvested yield (g dry matter per m²)";
                case "yield_standing_fruit_dm_g_plant": return "Standing fruit (g dry matter per plant)";
                case "yield_lai": return "Leaf area index of the yield model (m² m⁻²)";
                case "yield_leaf_area_y_m2_plant": return "Leaf area, yield model (m² per plant)";
                case "yield_leaf_area_unplaced_m2_plant": return "Leaf area, unplaced (m² per plant)";
                case "yield_leaf_area_display_m2_plant": return "Leaf area, displayed architecture (m² per plant)";
                case "yield_fruit_count": return "Fruit on the plant";
                case "yield_display_harvest_dm_g_cum": case "yield_display_harvest_dm_g_plant": return "Harvest of the displayed fruit (g dry matter per plant)";
                case "leaf_count": return "Leaf count";
                case "organ_count": return "Organ count";
            }
            if (metric.EndsWith("_dry_g", StringComparison.Ordinal)) return metric.Substring(0, metric.Length - 6).Replace('_', ' ') + " dry matter (gDM)";
            if (metric.EndsWith("_degC_day", StringComparison.Ordinal)) return metric.Substring(0, metric.Length - 9).Replace('_', ' ') + " (°C·day)";
            return metric.Replace('_', ' ');
        }

        public static string EndLabel(RunReport report)
        {
            if (report == null) return "No committed run";
            string reason = report.Terminal ? (string.IsNullOrEmpty(report.StopReason) ? "native endpoint" : report.StopReason.Replace('_', ' ')) : report.RequestedDay.HasValue
                ? "partial run requested through day " + report.RequestedDay.Value.ToString(Invariant) : "stored partial run";
            return "Day " + report.Days.Last().Day.ToString(Invariant) + " · " + reason;
        }

        public static IReadOnlyList<InputDifference> Differences(JToken a, JToken b)
        {
            var differences = new List<InputDifference>();
            Compare(a, b, "", differences);
            return differences;
        }

        public static IReadOnlyList<InputDifference> ExecutedDifferences(RunReport a, RunReport b)
        {
            if (a == null || b == null) throw new ArgumentException("Both runs need committed native provenance.");
            var sourceA = ParseObject(a.Provenance);
            var sourceB = ParseObject(b.Provenance);
            bool hasResolved = sourceA["resolved_inputs"] is JObject && sourceB["resolved_inputs"] is JObject;
            JObject Comparable(RunReport report, JObject source)
            {
                var fields = new JObject { ["used_parameters"] = source["used_parameters"] };
                if (hasResolved) fields["resolved_inputs"] = source["resolved_inputs"];
                else foreach (string key in new[] { "seed", "variant", "variants", "template_hash", "clock_metadata" }) fields[key] = source[key];
                var input = report.CommittedInput == null ? null : ParseObject(report.CommittedInput);
                fields["prescribed_forcing_levels"] = input?["environment"] as JObject ?? new JObject();
                return fields;
            }
            return Differences(Comparable(a, sourceA), Comparable(b, sourceB));
        }

        static void Compare(JToken a, JToken b, string path, List<InputDifference> differences)
        {
            if (JToken.DeepEquals(a, b)) return;
            if (a is JObject left && b is JObject right)
            {
                var keys = left.Properties().Select(item => item.Name).Union(right.Properties().Select(item => item.Name), StringComparer.Ordinal);
                foreach (string key in keys.OrderBy(value => value, StringComparer.Ordinal))
                    Compare(left[key], right[key], path + "/" + key.Replace("~", "~0").Replace("/", "~1"), differences);
                return;
            }
            if (path == "/prescribed_forcing_levels/daily_temperature" || path == "/prescribed_forcing_levels/daily_weather")
            {
                var rowsA = a as JArray;
                var rowsB = b as JArray;
                int countA = rowsA?.Count ?? 0, countB = rowsB?.Count ?? 0;
                for (int i = 0; i < Math.Max(countA, countB); i++)
                    Compare(i < countA ? rowsA[i] : null, i < countB ? rowsB[i] : null, path + "/" + i.ToString(Invariant), differences);
                return;
            }
            differences.Add(new InputDifference(path.Length > 0 ? path : "/", a, b));
        }

        public static string AlignedTsv(RunReport a, RunReport b, ComparisonAlignment alignment)
        {
            var metrics = Metrics(a, b);
            var text = new StringBuilder("aligned_day\tA_availability\tA_day\tA_stage\tA_state_hash\tB_availability\tB_day\tB_stage\tB_state_hash");
            foreach (string metric in metrics)
            {
                string heading = Cell(metric + " " + MetricLabel(metric));
                text.Append('\t').Append(heading).Append(" A\t").Append(heading).Append(" B\t").Append(heading).Append(" B-A");
            }
            text.Append('\n');
            foreach (var frame in Align(a, b, alignment))
            {
                text.Append(frame.Day.ToString(Invariant));
                AppendFrame(text, frame.A);
                AppendFrame(text, frame.B);
                foreach (string metric in metrics)
                    text.Append('\t').Append(Number(frame.A?.Measurement(metric))).Append('\t').Append(Number(frame.B?.Measurement(metric))).Append('\t').Append(Number(frame.Delta(metric)));
                text.Append('\n');
            }
            return text.ToString();
        }

        static void AppendFrame(StringBuilder text, DaySummary frame)
        {
            if (frame == null) text.Append("\tunavailable\t\t\t");
            else text.Append("\tavailable\t").Append(frame.Day.ToString(Invariant)).Append('\t').Append(Cell(frame.Stage)).Append('\t').Append(Cell(frame.StateHash));
        }
        static string Number(double? value) => value.HasValue ? value.Value.ToString("R", Invariant) : "";
        static string Cell(string value) => (value ?? "").Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ');

        internal static JObject ParseObject(string text)
        {
            using (var json = new JsonTextReader(new StringReader(text)) { DateParseHandling = DateParseHandling.None })
                return JObject.Load(json, new JsonLoadSettings { DuplicatePropertyNameHandling = DuplicatePropertyNameHandling.Error });
        }
    }

    /// <summary>A portable pair of native bundles and their identities. Engine-free and read-only when opened.</summary>
    public sealed class ComparisonManifest
    {
        public const string Format = "cropsim-comparison-1";
        readonly JObject _record;
        readonly string _directory;

        ComparisonManifest(string path, JObject record)
        {
            _directory = Path.GetDirectoryName(Path.GetFullPath(path));
            _record = record;
            if (_record.Value<string>("format") != Format) throw new FormatException("Unsupported comparison manifest format.");
            switch (_record.Value<string>("alignment"))
            {
                case "chronological": Alignment = ComparisonAlignment.Chronological; break;
                case "emergence": Alignment = ComparisonAlignment.Emergence; break;
                default: throw new FormatException("Unsupported comparison alignment.");
            }
            foreach (var slot in new[] { ComparisonSlot.A, ComparisonSlot.B })
            {
                var item = Run(slot);
                ReadDay(item, "requested_day", optional: true);
                ReadDay(item, "emergence_day", optional: true);
                ReadDay(item, "last_day", optional: false);
                if (item["terminal"]?.Type != JTokenType.Boolean || item["stop_reason"]?.Type != JTokenType.String)
                    throw new FormatException("Expected boolean terminal and text stop_reason for run " + slot + ".");
                ReadSeed(item["biological_seed"], false);
                ObservationSeed(slot);
            }
        }

        public ComparisonAlignment Alignment { get; }
        public ulong? ObservationSeed(ComparisonSlot slot) => ReadSeed(Run(slot)["observation_seed"], true);
        public int? RequestedDay(ComparisonSlot slot) => ReadDay(Run(slot), "requested_day", optional: true);
        public string SubmittedInput(ComparisonSlot slot) => (Run(slot)["submitted_input"] as JObject)?.ToString(Formatting.None);
        public string NativeInput(ComparisonSlot slot) => (Run(slot)["native_input"] as JObject)?.ToString(Formatting.None);

        public static ComparisonManifest Load(string path) => new ComparisonManifest(path, ComparisonModel.ParseObject(File.ReadAllText(path)));

        public static void Save(string path, ComparisonAlignment alignment,
            string bundleA, RunReport a, ulong? observationA, string bundleB, RunReport b, ulong? observationB)
        {
            path = Path.GetFullPath(path);
            string directory = Path.GetDirectoryName(path);
            if (alignment == ComparisonAlignment.Emergence && !ComparisonModel.CanAlignEmergence(a, b))
                throw new FormatException("Both runs need a recorded emergence day.");
            var record = new JObject
            {
                ["format"] = Format,
                ["alignment"] = alignment == ComparisonAlignment.Emergence ? "emergence" : "chronological",
                ["runs"] = new JObject
                {
                    ["A"] = Describe(directory, bundleA, a, observationA),
                    ["B"] = Describe(directory, bundleB, b, observationB)
                }
            };
            string temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                File.WriteAllText(temporary, record.ToString(Formatting.Indented));
                if (File.Exists(path)) File.Replace(temporary, path, null);
                else File.Move(temporary, path);
            }
            finally { if (File.Exists(temporary)) File.Delete(temporary); }
        }

        static JObject Describe(string directory, string bundle, RunReport report, ulong? observationSeed)
        {
            if (report == null || report.Days.Count == 0) throw new ArgumentException("Both committed runs are required.");
            string relative = Path.GetRelativePath(directory, Path.GetFullPath(bundle)).Replace('\\', '/');
            string verifiedPath = ResolveBundle(directory, relative);
            var source = ComparisonModel.ParseObject(report.Provenance);
            return new JObject
            {
                ["bundle"] = relative,
                ["bundle_sha256"] = Hash(verifiedPath),
                ["native_input"] = ReadBundleInput(verifiedPath),
                ["submitted_input"] = report.SubmittedInput == null ? null : ComparisonModel.ParseObject(report.SubmittedInput),
                ["resolved_inputs"] = source["resolved_inputs"]?.DeepClone(),
                ["template_hash"] = source["template_hash"]?.DeepClone(),
                ["crop"] = report.Crop,
                ["variant"] = report.Variant,
                ["biological_seed"] = report.Seed,
                ["observation_seed"] = observationSeed.HasValue ? new JValue(observationSeed.Value) : null,
                ["requested_day"] = report.RequestedDay,
                ["last_day"] = report.Days.Last().Day,
                ["last_state_hash"] = report.Days.Last().StateHash,
                ["terminal"] = report.Terminal,
                ["stop_reason"] = report.StopReason,
                ["emergence_day"] = report.EmergenceDay
            };
        }

        public string VerifyBundle(ComparisonSlot slot)
        {
            var item = Run(slot);
            string path = ResolveBundle(_directory, item.Value<string>("bundle"));
            if (!string.Equals(item.Value<string>("bundle_sha256"), Hash(path), StringComparison.Ordinal) || !JToken.DeepEquals(item["native_input"], ReadBundleInput(path)))
                throw new FormatException("The bundle for run " + slot + " does not match the paired manifest.");
            return path;
        }

        public void VerifyReport(ComparisonSlot slot, RunReport report)
        {
            var item = Run(slot);
            var source = ComparisonModel.ParseObject(report.Provenance);
            var last = report.Days.Last();
            int? requested = RequestedDay(slot);
            if (requested.HasValue && (requested < last.Day || !report.Terminal && requested != last.Day))
                throw new FormatException("The requested horizon for run " + slot + " conflicts with its stored endpoint.");
            if (item.Value<string>("crop") != report.Crop || item.Value<string>("variant") != report.Variant
                || ReadSeed(item["biological_seed"], false) != report.Seed || ReadDay(item, "last_day", optional: false) != last.Day
                || item.Value<string>("last_state_hash") != last.StateHash || item.Value<bool>("terminal") != report.Terminal
                || item.Value<string>("stop_reason") != report.StopReason || ReadDay(item, "emergence_day", optional: true) != report.EmergenceDay
                || !EqualOptional(item["template_hash"], source["template_hash"]) || !EqualOptional(item["resolved_inputs"], source["resolved_inputs"]))
                throw new FormatException("Native results for run " + slot + " do not match the paired manifest.");
        }

        JObject Run(ComparisonSlot slot) => (_record["runs"] as JObject)?[slot.ToString()] as JObject ?? throw new FormatException("Missing run " + slot + " in the paired manifest.");
        static bool EqualOptional(JToken a, JToken b) => JToken.DeepEquals(a, b ?? JValue.CreateNull());

        static int? ReadDay(JObject record, string field, bool optional)
        {
            var value = record[field];
            if (optional && (value == null || value.Type == JTokenType.Null)) return null;
            if (value?.Type != JTokenType.Integer || !int.TryParse(value.ToString(Formatting.None), NumberStyles.None, CultureInfo.InvariantCulture, out int day)
                || day > ScenarioModel.MaximumDay || field == "emergence_day" && day == 0)
                throw new FormatException("Invalid integer " + field + " in the paired manifest.");
            return day;
        }

        static ulong? ReadSeed(JToken value, bool optional)
        {
            if (optional && (value == null || value.Type == JTokenType.Null)) return null;
            if (value?.Type != JTokenType.Integer || !ulong.TryParse(value.ToString(Formatting.None), NumberStyles.None, CultureInfo.InvariantCulture, out ulong seed))
                throw new FormatException("Expected an exact unsigned 64-bit seed in the paired manifest.");
            return seed;
        }

        static string ResolveBundle(string directory, string relative)
        {
            if (string.IsNullOrEmpty(relative) || relative.Split('/').Any(part => part.Length == 0 || part == "." || part == ".."
                || part.IndexOfAny(new[] { '\\', ':', '\0' }) != -1) || Path.IsPathRooted(relative))
                throw new FormatException("Bundle paths must be relative to and contained in the paired manifest directory.");
            return Path.Combine(directory, relative.Replace('/', Path.DirectorySeparatorChar));
        }

        static string Hash(string path)
        {
            using (var stream = File.OpenRead(path))
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
        }

        public static JObject ReadBundleInput(string path)
        {
            using (var text = File.OpenText(path))
            using (var reader = new JsonTextReader(text) { DateParseHandling = DateParseHandling.None })
            {
                while (reader.Read())
                {
                    if (reader.TokenType != JsonToken.PropertyName || reader.Depth != 1) continue;
                    if ((string)reader.Value == "run_spec")
                    {
                        if (!reader.Read() || reader.TokenType != JsonToken.StartObject) break;
                        return JObject.Load(reader);
                    }
                    reader.Skip();
                }
            }
            throw new FormatException("The standalone native bundle has no run_spec object.");
        }
    }
}
