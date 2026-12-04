using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using static CropSim.Core.OrganInspectionJson;

namespace CropSim.Core
{
    public enum OrganPresence { Unknown, Attached, Removed, Harvested, RemovedAndHarvested }
    public enum OrganSelectionState { None, Present, NotBornYet, Absent }

    public readonly struct OrganPosition
    {
        public readonly double X, Y, Z;
        internal OrganPosition(double x, double y, double z) { X = x; Y = y; Z = z; }
    }

    public sealed class InspectedOrgan
    {
        // Native mesh/TLS class codes. IDs are independent of this per-type code.
        static readonly string[] MeshTypes = { "", "stem", "leaf", "root", "flower", "fruit", "tuber", "kernel",
            "ear", "stolon", "seed", "cotyledon", "tassel", "coleoptile", "inflorescence", "mother_tuber" };

        internal InspectedOrgan(JObject row, string path, int day)
        {
            Id = Unsigned(row["id"], path + "/id", allowZero: false)
                ?? throw Invalid(path + "/id", "expected a positive unsigned 32-bit integer");
            ParentId = Unsigned(row["parent"], path + "/parent");
            Type = Text(row["type"], path + "/type");
            int classIndex = Array.IndexOf(MeshTypes, Type);
            MeshClass = classIndex > 0 ? (ushort?)classIndex : null;
            BirthDay = SignedDay(row["birth_day"], path + "/birth_day");
            if (BirthDay > day) throw Invalid(path + "/birth_day", "organ is born after the snapshot day");
            DevelopmentAge = Number(row["development_age"], path + "/development_age", nonnegative: true);
            Start = Position(row["start"], path + "/start");
            End = Position(row["end"], path + "/end");
            RadiusM = Number(row["radius_m"], path + "/radius_m", nonnegative: true);
            WidthM = Number(row["width_m"], path + "/width_m", nonnegative: true);
            LeafAreaM2 = Number(row["leaf_area_m2"], path + "/leaf_area_m2", nonnegative: true);
            FreshMassG = Number(row["mass_g"], path + "/mass_g", nonnegative: true);
            DryMassGdm = Number(row["dry_mass_g"], path + "/dry_mass_g", nonnegative: true);
            Maturity = Fraction(row["maturity"], path + "/maturity");
            // Model version 2 S leaves carry realised area over the botanical potential, which may exceed 1 (E4); version 1 stays within 0..1.
            Growth = Number(row["growth"], path + "/growth", nonnegative: true);
            bool? removed = Flag(row["removed"], path + "/removed"), harvested = Flag(row["harvested"], path + "/harvested");
            Presence = removed == true && harvested == true ? OrganPresence.RemovedAndHarvested
                : harvested == true ? OrganPresence.Harvested : removed == true ? OrganPresence.Removed
                : removed == false && harvested == false ? OrganPresence.Attached : OrganPresence.Unknown;
        }

        public uint Id { get; }
        public uint? ParentId { get; }
        public string Type { get; }
        public ushort? MeshClass { get; }
        public int? BirthDay { get; }
        public double? DevelopmentAge { get; }
        public OrganPosition? Start { get; }
        public OrganPosition? End { get; }
        public double? RadiusM { get; }
        public double? WidthM { get; }
        public double? LeafAreaM2 { get; }
        public double? FreshMassG { get; }
        public double? DryMassGdm { get; }
        public double? Maturity { get; }
        public double? Growth { get; }
        public OrganPresence Presence { get; }
        public bool IsFoliage => Type == "leaf" || Type == "cotyledon";
        public bool HasMaturity => Type == "fruit" || Type == "tuber" || Type == "kernel";
    }

    public sealed class OrganParameterEvidence
    {
        internal OrganParameterEvidence(string key, JObject row)
        {
            Key = key;
            string path = "/used_parameters/" + key;
            var confidence = Text(row?["conf"], path + "/conf");
            Confidence = confidence == "M" || confidence == "L" || confidence == "E" || confidence == "D" ? confidence : "?";
            Note = Text(row?["note"], path + "/note");
            References = Array.AsReadOnly(ReferencesFrom(row?["rows"], path + "/rows")
                .Concat(ReferencesFrom(row?["src"], path + "/src")).Distinct(StringComparer.Ordinal).ToArray());
            if (key == "leaf_senescence_days")
                EffectiveValue = Number(row?["used_si_value"], path + "/used_si_value", nonnegative: true)
                    ?? Number(row?["v"], path + "/v", nonnegative: true);
        }

        public string Key { get; }
        public string Confidence { get; }
        public string Note { get; }
        public IReadOnlyList<string> References { get; }
        internal double? EffectiveValue { get; }

        static IEnumerable<string> ReferencesFrom(JToken value, string path)
        {
            if (Missing(value)) yield break;
            if (value.Type == JTokenType.String)
            {
                yield return Text(value, path);
                yield break;
            }
            foreach (var item in ArrayValue(value, path))
            {
                var text = Text(item, path);
                if (!string.IsNullOrWhiteSpace(text)) yield return text;
            }
        }
    }

    public sealed class InspectedPlantEvent
    {
        internal InspectedPlantEvent(JObject row, string path)
        {
            Kind = Text(row["kind"], path + "/kind") ?? "Unknown event";
            Id = Text(row["id"], path + "/id");
            Phase = Text(row["phase"], path + "/phase");
            Action = Text(row["action"], path + "/action");
            var target = ObjectValue(row["target"], path + "/target");
            TargetKind = Text(target?["kind"], path + "/target/kind");
            TargetOrganId = Unsigned(target?["id"], path + "/target/id", allowZero: false)
                ?? Unsigned(row["organ_id"], path + "/organ_id", allowZero: false);
            FreshMassG = Number(row["fresh_mass_g"] ?? row["mass_g"], path + "/fresh_mass_g", nonnegative: true);
            DryMassGdm = Number(row["dry_mass_g"], path + "/dry_mass_g", nonnegative: true);
            var affected = ArrayValue(row["affected_organ_ids"], path + "/affected_organ_ids");
            AffectedOrganIds = Array.AsReadOnly(affected.Select((id, i) =>
                Unsigned(id, path + "/affected_organ_ids/" + i, allowZero: false)
                ?? throw Invalid(path + "/affected_organ_ids/" + i, "expected an organ ID")).ToArray());
        }

        public string Kind { get; }
        public string Id { get; }
        public string Phase { get; }
        public string Action { get; }
        public string TargetKind { get; }
        public uint? TargetOrganId { get; }
        public double? FreshMassG { get; }
        public double? DryMassGdm { get; }
        public IReadOnlyList<uint> AffectedOrganIds { get; }
    }

    /// <summary>Presentation state for one run and one immutable committed day.</summary>
    public sealed class OrganInspectionModel
    {
        static readonly string[] FoliageEvidence = { "leaf_length_m", "leaf_width_m", "leaf_expansion_days", "leaf_mass_per_area_dm_g_m2", "leaf_dry_matter_fraction", "leaf_senescence_days" };
        static readonly string[] CotyledonEvidence = { "cotyledon_expansion_days", "leaf_mass_per_area_dm_g_m2", "leaf_dry_matter_fraction", "leaf_senescence_days" };
        static readonly string[] FruitEvidence = { "fruit_radius_m", "fruit_mass_g", "fruit_dry_matter_fraction", "fruit_growth_days" };
        static readonly string[] StemEvidence = { "internode_length_m", "stem_radius_m", "structural_fresh_density_g_m3", "stem_dry_matter_fraction" };
        static readonly string[] RootEvidence = { "root_depth_m", "root_spread_m", "structural_fresh_density_g_m3", "root_dry_matter_fraction" };
        static readonly string[] FlowerEvidence = { "anthesis_delay_days" };
        static readonly string[] TrussEvidence = { "anthesis_delay_days", "fruit_per_truss" };
        static readonly string[] EarEvidence = { "ear_length_m", "ear_radius_m", "ear_node_offset_from_top" };
        static readonly string[] StolonEvidence = { "tuber_depth_m", "structural_fresh_density_g_m3", "root_dry_matter_fraction" };
        static readonly HashSet<string> RelevantKeys = new HashSet<string>(FoliageEvidence.Concat(CotyledonEvidence)
            .Concat(FruitEvidence).Concat(StemEvidence).Concat(RootEvidence).Concat(TrussEvidence).Concat(EarEvidence)
            .Concat(StolonEvidence), StringComparer.Ordinal);
        Dictionary<uint, InspectedOrgan> _byId = new Dictionary<uint, InspectedOrgan>();
        Dictionary<uint, IReadOnlyList<InspectedOrgan>> _children = new Dictionary<uint, IReadOnlyList<InspectedOrgan>>();
        Dictionary<string, OrganParameterEvidence> _evidence = new Dictionary<string, OrganParameterEvidence>(StringComparer.Ordinal);

        public string RunKey { get; private set; }
        public string RunLabel { get; private set; }
        public int? Day { get; private set; }
        public string Crop { get; private set; }
        public string Stage { get; private set; }
        public string StopReason { get; private set; }
        public IReadOnlyList<InspectedOrgan> Organs { get; private set; } = Array.Empty<InspectedOrgan>();
        public IReadOnlyList<InspectedPlantEvent> Events { get; private set; } = Array.Empty<InspectedPlantEvent>();
        public uint? SelectedId { get; private set; }
        public int? KnownBirthDay { get; private set; }
        public InspectedOrgan Selected => SelectedId.HasValue && _byId.TryGetValue(SelectedId.Value, out var selected) ? selected : null;
        public uint? HighlightId => Selected?.Presence == OrganPresence.Attached ? SelectedId : null;
        public OrganSelectionState SelectionState => !SelectedId.HasValue ? OrganSelectionState.None
            : Selected != null ? OrganSelectionState.Present
            : KnownBirthDay > Day ? OrganSelectionState.NotBornYet : OrganSelectionState.Absent;

        public void Load(string runKey, JObject snapshot, JObject provenance = null, string runLabel = null)
        {
            if (string.IsNullOrWhiteSpace(runKey)) throw new ArgumentException("Supply a stable run key.", nameof(runKey));
            if (snapshot == null) throw new ArgumentNullException(nameof(snapshot));
            int day = SignedDay(snapshot["day"], "/day") ?? throw Invalid("/day", "expected a stored day");
            var crop = Text(snapshot["crop"], "/crop");
            var stage = Text(snapshot["stage"], "/stage");
            var lifecycle = ObjectValue(snapshot["lifecycle"], "/lifecycle");
            var stop = Text(lifecycle?["stop_reason"], "/lifecycle/stop_reason");
            var rows = snapshot["organs"] as JArray ?? throw Invalid("/organs", "expected the stored organ array");
            var byId = new Dictionary<uint, InspectedOrgan>();
            var childRows = new Dictionary<uint, List<InspectedOrgan>>();
            for (int i = 0; i < rows.Count; ++i)
            {
                string path = "/organs/" + i;
                var organ = new InspectedOrgan(ObjectValue(rows[i], path) ?? throw Invalid(path, "expected an organ object"), path, day);
                if (byId.ContainsKey(organ.Id)) throw Invalid(path + "/id", "duplicate organ ID");
                byId.Add(organ.Id, organ);
                if (organ.ParentId.HasValue && organ.ParentId.Value != 0)
                {
                    uint parent = organ.ParentId.Value;
                    if (parent >= organ.Id) throw Invalid(path + "/parent", "parent ID must precede organ ID");
                    if (!childRows.TryGetValue(parent, out var children)) childRows.Add(parent, children = new List<InspectedOrgan>());
                    children.Add(organ);
                }
            }
            foreach (uint parent in childRows.Keys)
                if (!byId.ContainsKey(parent)) throw Invalid("/organs", "parent #" + parent.ToString(CultureInfo.InvariantCulture) + " is absent");
            var organList = Array.AsReadOnly(byId.Values.OrderBy(organ => organ.Id).ToArray());
            var childrenById = childRows.ToDictionary(pair => pair.Key,
                pair => (IReadOnlyList<InspectedOrgan>)Array.AsReadOnly(pair.Value.OrderBy(organ => organ.Id).ToArray()));
            var eventRows = ArrayValue(snapshot["events"], "/events");
            var events = eventRows.Select((row, i) =>
            {
                string path = "/events/" + i;
                return new InspectedPlantEvent(ObjectValue(row, path) ?? throw Invalid(path, "expected an event object"), path);
            }).ToArray();
            var parameters = ObjectValue(provenance?["used_parameters"], "/used_parameters");
            var evidence = new Dictionary<string, OrganParameterEvidence>(StringComparer.Ordinal);
            foreach (var property in parameters?.Properties() ?? Enumerable.Empty<JProperty>())
                if (RelevantKeys.Contains(property.Name) && property.Value is JObject context)
                    evidence.Add(property.Name, new OrganParameterEvidence(property.Name, context));

            // Publish only after the new input has been decoded. No JSON tokens are retained.
            if (!string.Equals(RunKey, runKey, StringComparison.Ordinal)) { SelectedId = null; KnownBirthDay = null; }
            RunKey = runKey;
            RunLabel = string.IsNullOrWhiteSpace(runLabel) ? crop : runLabel;
            Day = day;
            Crop = crop;
            Stage = stage;
            StopReason = stop;
            _byId = byId;
            _children = childrenById;
            _evidence = evidence;
            Organs = organList;
            Events = Array.AsReadOnly(events);
            KnownBirthDay = Selected?.BirthDay ?? KnownBirthDay;
        }

        public bool Select(uint? organId)
        {
            if (organId == SelectedId) return true;
            if (organId.HasValue && !_byId.ContainsKey(organId.Value)) return false;
            SelectedId = organId;
            KnownBirthDay = Selected?.BirthDay;
            return true;
        }

        public void Clear()
        {
            RunKey = null;
            RunLabel = null;
            Day = null;
            Crop = null;
            Stage = null;
            StopReason = null;
            SelectedId = null;
            KnownBirthDay = null;
            _byId.Clear();
            _children.Clear();
            _evidence.Clear();
            Organs = Array.Empty<InspectedOrgan>();
            Events = Array.Empty<InspectedPlantEvent>();
        }

        public InspectedOrgan Find(uint id) => _byId.TryGetValue(id, out var organ) ? organ : null;
        public IReadOnlyList<InspectedOrgan> Children(uint parentId) => _children.TryGetValue(parentId, out var children) ? children : Array.Empty<InspectedOrgan>();

        public IEnumerable<InspectedOrgan> Search(string query = null, string type = null, uint? childrenOf = null)
        {
            var list = childrenOf.HasValue ? Children(childrenOf.Value) : Organs;
            string text = (query ?? "").Trim().Replace('_', ' ');
            var rawId = text.StartsWith("#", StringComparison.Ordinal) ? text.Substring(1) : text;
            bool lookingForId = uint.TryParse(rawId, NumberStyles.None, CultureInfo.InvariantCulture, out uint id);
            return list.Where(organ => (type == null || string.Equals(organ.Type, type, StringComparison.Ordinal))
                && (text.Length == 0 || (lookingForId ? organ.Id == id : (organ.Type ?? "unknown").Replace('_', ' ')
                    .IndexOf(text, StringComparison.OrdinalIgnoreCase) >= 0)));
        }

        public IEnumerable<OrganParameterEvidence> Evidence(InspectedOrgan organ)
        {
            var keys = organ.Type switch
            {
                "leaf" => FoliageEvidence, "cotyledon" => CotyledonEvidence,
                "fruit" or "tuber" or "kernel" => FruitEvidence,
                "stem" => StemEvidence, "root" => RootEvidence, "stolon" => StolonEvidence,
                "flower" => FlowerEvidence, "inflorescence" => TrussEvidence, "ear" => EarEvidence,
                _ => Array.Empty<string>()
            };
            foreach (string key in keys)
                if (_evidence.TryGetValue(key, out var record)) yield return record;
        }

        public bool IsSenescentDisplay(InspectedOrgan organ) => Crop == "tomato" && organ.IsFoliage
            && organ.Presence == OrganPresence.Attached && _evidence.TryGetValue("leaf_senescence_days", out var record)
            && Day - organ.BirthDay > record.EffectiveValue;
    }

    internal static class OrganInspectionJson
    {
        internal static FormatException Invalid(string path, string message) => new FormatException(path + " — " + message);
        internal static bool Missing(JToken token) => token == null || token.Type == JTokenType.Null;
        internal static JObject ObjectValue(JToken token, string path) => Missing(token) ? null
            : token as JObject ?? throw Invalid(path, "expected an object");
        internal static JArray ArrayValue(JToken token, string path) => Missing(token) ? new JArray()
            : token as JArray ?? throw Invalid(path, "expected an array");
        internal static string Text(JToken token, string path) => Missing(token) ? null
            : token.Type == JTokenType.String ? (string)token : throw Invalid(path, "expected text");
        internal static bool? Flag(JToken token, string path) => Missing(token) ? (bool?)null
            : token.Type == JTokenType.Boolean ? (bool)token : throw Invalid(path, "expected a boolean");

        internal static uint? Unsigned(JToken token, string path, bool allowZero = true)
        {
            if (Missing(token)) return null;
            if (token.Type == JTokenType.Integer && uint.TryParse(token.ToString(Formatting.None), NumberStyles.None,
                CultureInfo.InvariantCulture, out uint value) && (allowZero || value > 0)) return value;
            throw Invalid(path, allowZero ? "expected an unsigned 32-bit integer" : "expected a positive unsigned 32-bit integer");
        }

        internal static int? SignedDay(JToken token, string path)
        {
            uint? value = Unsigned(token, path);
            if (value > int.MaxValue) throw Invalid(path, "day is out of range");
            return (int?)value;
        }

        internal static double? Number(JToken token, string path, bool nonnegative = false)
        {
            if (Missing(token)) return null;
            if (token.Type != JTokenType.Integer && token.Type != JTokenType.Float) throw Invalid(path, "expected a number");
            double value = (double)token;
            if (double.IsNaN(value) || double.IsInfinity(value) || (nonnegative && value < 0))
                throw Invalid(path, nonnegative ? "expected a finite nonnegative number" : "expected a finite number");
            return value;
        }

        internal static double? Fraction(JToken token, string path)
        {
            var value = Number(token, path, nonnegative: true);
            if (value > 1) throw Invalid(path, "expected a fraction between 0 and 1");
            return value;
        }

        internal static OrganPosition? Position(JToken token, string path)
        {
            if (Missing(token)) return null;
            if (!(token is JArray array) || array.Count != 3) throw Invalid(path, "expected three coordinates in metres");
            double Coordinate(int i) => Number(array[i], path + "/" + i) ?? throw Invalid(path + "/" + i, "expected a coordinate");
            return new OrganPosition(Coordinate(0), Coordinate(1), Coordinate(2));
        }
    }
}
