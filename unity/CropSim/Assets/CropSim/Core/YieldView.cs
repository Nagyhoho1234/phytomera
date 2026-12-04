using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    /// <summary>Provenance of the coupled yield model, read from the run manifest (manifest.yield_coupling).</summary>
    public sealed class YieldProvenance
    {
        public string Model = "", Coupling = "", ParamsId = "";
        public int StartDay, LastDay;
        public double NPlantsM2;
        /// <summary>Counts of parameters per provenance flag: M mapped from a paper, E estimate, D design decision, C calibrated.</summary>
        public IReadOnlyDictionary<string, int> Counts = new Dictionary<string, int>();
        public string ForcingSource = "";

        public int Count(string flag) => Counts.TryGetValue(flag, out int value) ? value : 0;

        /// <summary>Reads provenance from the full manifest JSON a run reports, or null when the run is not a coupled yield run.</summary>
        public static YieldProvenance Parse(string manifestJson)
        {
            if (string.IsNullOrEmpty(manifestJson)) return null;
            JObject manifest;
            try { manifest = JObject.Parse(manifestJson); } catch (Exception) { return null; }
            if (!(manifest["yield_coupling"] is JObject yc)) return null;
            var counts = new Dictionary<string, int>();
            if (yc["parameter_provenance_counts"] is JObject c)
                foreach (var property in c.Properties()) counts[property.Name] = property.Value.Value<int>();
            return new YieldProvenance
            {
                Model = yc.Value<string>("model") ?? "", Coupling = yc.Value<string>("coupling") ?? "", ParamsId = yc.Value<string>("params_id") ?? "",
                StartDay = yc.Value<int?>("start_day") ?? 0, LastDay = yc.Value<int?>("last_day") ?? 0,
                NPlantsM2 = yc.Value<double?>("n_plants_m2") ?? 0, Counts = counts,
                ForcingSource = (yc["forcing_meta"] as JObject)?.Value<string>("source") ?? ""
            };
        }
    }

    /// <summary>Which yield quantity the panel shows: fresh or dry mass, per plant or per m2 of ground.</summary>
    public static class YieldView
    {
        public const string DmPerPlant = "yield_dm_har_g_plant", FwPerPlant = "yield_fw_har_g_plant",
            DmPerM2 = "yield_dm_har_g_m2", FwPerM2 = "yield_fw_har_kg_m2",
            StandingFruit = "yield_standing_fruit_dm_g_plant", Lai = "yield_lai",
            LeafAreaY = "yield_leaf_area_y_m2_plant", LeafAreaDisplay = "yield_leaf_area_display_m2_plant",
            FruitCount = "yield_fruit_count", RipeCount = "yield_ripe_count", DisplayHarvestDm = "yield_display_harvest_dm_g_plant";

        /// <summary>Adds the architecture-versus-model quantities of a frame's yield block to its flat metrics (charts and tables read them).</summary>
        public static void AddFrameMetrics(IDictionary<string, double> metrics, JObject yield)
        {
            if (yield == null) return;
            void Put(string key, JToken token) { if (token != null && (token.Type == JTokenType.Float || token.Type == JTokenType.Integer)) metrics[key] = token.Value<double>(); }
            var perPlant = yield["per_plant"] as JObject; var display = yield["display"] as JObject;
            Put(LeafAreaY, perPlant?["leaf_area_m2"]);
            Put(LeafAreaDisplay, display?["leaf_area_m2"]);
            Put(FruitCount, display?["fruit_count"]);
            Put(RipeCount, display?["ripe_count"]);
            Put(DisplayHarvestDm, display?["harvested_dm_g_cum"]);
        }

        /// <summary>True when the run carries coupled-yield metrics (they exist from the transplant day on).</summary>
        public static bool HasYield(IReadOnlyList<DaySummary> days) => days != null && days.Any(d => d.Metrics.ContainsKey(FwPerPlant));

        public static string HarvestKey(bool freshMass, bool perPlant) =>
            freshMass ? (perPlant ? FwPerPlant : FwPerM2) : (perPlant ? DmPerPlant : DmPerM2);

        public static string HarvestUnit(bool freshMass, bool perPlant) =>
            freshMass ? (perPlant ? "g FW per plant" : "kg FW m⁻²") : (perPlant ? "g DM per plant" : "g DM m⁻²");

        public static string HarvestLabel(bool freshMass, bool perPlant, string language)
        {
            string mass = language == "hu" ? (freshMass ? "friss tömeg" : "szárazanyag") : (freshMass ? "fresh mass" : "dry matter");
            string basis = language == "hu" ? (perPlant ? "növényenként" : "m²-enként") : (perPlant ? "per plant" : "per m² of ground");
            return (language == "hu" ? "Összes leszedett termés, " : "Cumulative harvested yield, ") + mass + " " + basis;
        }

        /// <summary>Latest value of a metric on or before the given index (the series starts at the transplant day), or null.</summary>
        public static double? ValueAt(IReadOnlyList<DaySummary> days, int index, string key)
        {
            if (days == null || days.Count == 0) return null;
            index = Math.Max(0, Math.Min(index, days.Count - 1));
            return days[index].Measurement(key);
        }

        /// <summary>Since E5 the drawn leaves carry the yield model's leaf area (each leaf is enlarged beyond its template size, up to 4 times the area). They differ only when every leaf is at that limit. Returns the note, or null when they agree within 5 percent.</summary>
        public static string LeafAreaNote(double? yArea, double? displayArea, string language)
        {
            if (!yArea.HasValue || !displayArea.HasValue || yArea.Value <= 0) return null;
            if (Math.Abs(yArea.Value - displayArea.Value) <= 0.05 * yArea.Value) return null;
            string y = yArea.Value.ToString("0.00", CultureInfo.InvariantCulture), d = displayArea.Value.ToString("0.00", CultureInfo.InvariantCulture);
            return language == "hu"
                ? "A termésmodell levélfelülete (LAI alapú, " + y + " m² növényenként) nagyobb, mint amennyit a megjelenített levelek hordozni tudnak (" + d + " m²): minden levél már a sablonméret négyszeresére (területben) van nagyítva. A termés a modell saját LAI-jával számolódik."
                : "The yield model's leaf area (LAI based, " + y + " m² per plant) is larger than the displayed leaves can carry (" + d + " m²): every leaf is already enlarged to 4 times its template area. Yield uses the model's own LAI.";
        }

        public static string ProvenanceLine(YieldProvenance p, string language)
        {
            if (p == null) return "";
            string flags = "[M] " + p.Count("M") + "  [E] " + p.Count("E") + "  [D] " + p.Count("D") + (p.Count("C") > 0 ? "  [C] " + p.Count("C") : "");
            string head = language == "hu" ? "Paraméterek eredete: " : "Parameter provenance: ";
            string tail = language == "hu"
                ? " · " + p.NPlantsM2.ToString("0.##", CultureInfo.InvariantCulture) + " növény/m² · indulás: " + p.StartDay + ". nap"
                : " · " + p.NPlantsM2.ToString("0.##", CultureInfo.InvariantCulture) + " plants/m² · starts day " + p.StartDay;
            return head + flags + tail;
        }

        public static string Source(YieldProvenance p, string language) => p == null ? "" :
            (language == "hu" ? "Modell: " : "Model: ") + p.Model + " (" + p.ParamsId + ")";

        public const string HonestyEn = "Yield comes from the Vanthoor (2011) model, checked against published simulations within documented deviations. It is not calibrated to a cultivar, so treat it as a model result, not a forecast.";
        public const string HonestyHu = "A termést a Vanthoor (2011) modell adja; közölt szimulációkkal vetették össze, a dokumentált eltérések keretein belül. Fajtára nincs kalibrálva, ezért modelleredmény, nem előrejelzés.";
        public static string Honesty(string language) => language == "hu" ? HonestyHu : HonestyEn;
    }
}
