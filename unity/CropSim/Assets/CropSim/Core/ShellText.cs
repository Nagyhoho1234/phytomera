using System.Collections.Generic;

namespace CropSim.Core
{
    /// <summary>Hungarian display text for the shell. Keys stay the English identifiers the code uses; only what the user reads is translated.</summary>
    public static class ShellText
    {
        static readonly Dictionary<string, string> Hu = new Dictionary<string, string>
        {
            // crops
            ["tomato"] = "paradicsom", ["maize"] = "kukorica", ["potato"] = "burgonya",
            // exploratory forcing presets
            ["Baseline"] = "Alap", ["Warmer"] = "Melegebb", ["Cooler"] = "Hűvösebb", ["Lower PAR"] = "Kevesebb fény (PAR)",
            ["Resource limitation"] = "Erőforrás-korlátozás",
            // W4 research scenarios
            [ShellModel.W4Example] = "80 napos kontrollált példa (megtekintés)",
            [ShellModel.W4WholePlant] = "Teljes növény példa (natív futtatás)",
            [ShellModel.W4Controlled] = "Kontrollált példa (natív futtatás)",
            // coupled yield scenarios
            [ShellModel.YieldSpring] = "Kapcsolt tavaszi üvegház", [ShellModel.YieldCooler] = "Kapcsolt hűvösebb üvegház",
            // profile tooltips
            ["tip:F"] = "Fraktál (horgonyzott): korlátos sztochasztikus, önhasonló architektúra.",
            ["tip:B"] = "Botanikai: eljárásos architektúra botanikai horgonyokból.",
            ["tip:S"] = "Redukált szárazanyag: forrás–nyelő keret, amely visszahat a levélnövekedésre és a termés méretére.",
            ["tip:W4"] = "Twiggy Red teljes növényes és kontrollált kutatási futtatások (csak paradicsom). Nem validált kutatási profil.",
            ["tip:Y"] = "Vanthoor (2011) paradicsom-termésmodell a botanikai architektúrához kapcsolva (üvegházi szezon). Csak paradicsom.",
            // lesson run labels
            ["Warmer, 24 °C"] = "Melegebb, 24 °C", ["Cooler, 16 °C"] = "Hűvösebb, 16 °C", ["Baseline, 6 MJ PAR"] = "Alap, 6 MJ PAR",
            ["Lower PAR, 3 MJ"] = "Kevesebb PAR, 3 MJ", ["No limitation"] = "Nincs korlátozás", ["Water 0.6, nitrogen 0.8"] = "Víz 0,6, nitrogén 0,8",
            ["Untopped"] = "Nincs visszacsípés", ["Topped on day 70"] = "Visszacsípve a 70. napon", ["Remove ripe fruit"] = "Érett termés eltávolítása",
            ["Keep ripe fruit attached"] = "Érett termés a növényen marad", ["Tomato"] = "Paradicsom", ["Maize"] = "Kukorica", ["Potato"] = "Burgonya",
            ["Botanical profile (B)"] = "Botanikai profil (B)", ["Reduced dry matter (S)"] = "Redukált szárazanyag (S)",
            ["Spring greenhouse"] = "Tavaszi üvegház", ["Cooler greenhouse"] = "Hűvösebb üvegház",
            // metric labels
            ["height_m"] = "Magasság (m)", ["leaf_area_m2"] = "Levélfelület (m²)", ["biomass_g"] = "Friss biomassza (g)", ["harvest_g"] = "Friss termés (g)",
            ["dry_biomass_g"] = "Száraz biomassza (gDM)", ["harvest_dry_g"] = "Száraz termés (gDM)",
            ["nonstructural_reserve_dry_g"] = "Nem szerkezeti tartalék (gDM)", ["total_dry_matter_g"] = "Szárazanyag tartalékkal együtt (gDM)",
            ["yield_fw_har_g_plant"] = "Összes leszedett termés (g friss tömeg növényenként)",
            ["yield_fw_har_kg_m2"] = "Összes leszedett termés (kg friss tömeg m²-enként)",
            ["yield_dm_har_g_plant"] = "Összes leszedett termés (g szárazanyag növényenként)",
            ["yield_dm_har_g_m2"] = "Összes leszedett termés (g szárazanyag m²-enként)",
            ["yield_standing_fruit_dm_g_plant"] = "A növényen lévő termés (g szárazanyag növényenként)",
            ["yield_lai"] = "A termésmodell levélfelület-indexe (m² m⁻²)",
            ["yield_leaf_area_unplaced_m2_plant"] = "Nem elhelyezett levélfelület (m² növényenként)",
            // captions and statuses
            ["No W4 run loaded"] = "Nincs betöltött W4 futtatás",
            ["Run A and B to start playback"] = "Futtassa az A és B futtatást a lejátszáshoz",
            ["Run a scenario to start playback"] = "Futtasson egy forgatókönyvet a lejátszáshoz",
            ["Table copied."] = "Táblázat a vágólapra másolva.",
        };

        public static string Text(string key, string language) => language == "hu" && Hu.TryGetValue(key, out string value) ? value : key;
        public static string Crop(string crop, string language) => Text(crop, language);
        /// <summary>Label of a chart metric: Hungarian where translated, otherwise the English label from ComparisonModel.</summary>
        public static string Metric(string metric, string language) => language == "hu" && Hu.TryGetValue(metric, out string value) ? value : UiText.Translate(ComparisonModel.MetricLabel(metric), language);
        public static string Scenario(string label, string language) => Text(label, language);
        public static string ProfileTooltip(ShellProfile profile, string language) =>
            language == "hu" && Hu.TryGetValue("tip:" + profile.Code, out string value) ? value : profile.Tooltip;
        public static IReadOnlyCollection<string> TranslatedKeys => Hu.Keys;
    }
}
