using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;

namespace CropSim.Core
{
    /// <summary>One run of a lesson: an example scenario file or a template with a forcing preset, plus optional overrides.</summary>
    public sealed class LessonRun
    {
        public string Label { get; }
        /// <summary>File name inside examples/single-plant, or null to start from the crop template.</summary>
        public string Example { get; }
        public string Crop { get; }
        /// <summary>Native profile id override (botanical, fractal-anchored, reduced-dm), or null to keep the example's.</summary>
        public string Profile { get; }
        /// <summary>Forcing preset label applied when no example file is used.</summary>
        public string Preset { get; }
        public string CropOptionKey { get; }
        public string CropOptionValue { get; }
        public int? RequestedDay { get; }
        /// <summary>Hourly greenhouse forcing file (relative to the example) for coupled yield runs, or null to keep the example's.</summary>
        public string HourlyWeather { get; }

        public LessonRun(string label, string example = null, string crop = "tomato", string profile = null, string preset = null,
            string cropOptionKey = null, string cropOptionValue = null, int? requestedDay = null, string hourlyWeather = null)
        {
            Label = label; Example = example; Crop = crop; Profile = profile; Preset = preset;
            CropOptionKey = cropOptionKey; CropOptionValue = cropOptionValue; RequestedDay = requestedDay; HourlyWeather = hourlyWeather;
        }
    }

    /// <summary>Camera keyframe in orbit form around the plant. T runs 0 to 1 over the playback range.</summary>
    public readonly struct CameraKey
    {
        public readonly float T, Azimuth, Elevation, Distance;
        public CameraKey(float t, float azimuthDeg, float elevationDeg, float distance) { T = t; Azimuth = azimuthDeg; Elevation = elevationDeg; Distance = distance; }
    }

    public sealed class CameraPath
    {
        readonly CameraKey[] _keys;
        public CameraPath(params CameraKey[] keys)
        {
            if (keys == null || keys.Length == 0) throw new ArgumentException("A camera path needs at least one key.");
            _keys = keys.OrderBy(key => key.T).ToArray();
        }
        public IReadOnlyList<CameraKey> Keys => _keys;
        public CameraKey Evaluate(float t)
        {
            t = Math.Max(0, Math.Min(1, t));
            if (t <= _keys[0].T) return _keys[0];
            for (int i = 1; i < _keys.Length; i++)
            {
                if (t > _keys[i].T) continue;
                var a = _keys[i - 1]; var b = _keys[i];
                float u = b.T <= a.T ? 1 : (t - a.T) / (b.T - a.T);
                u = u * u * (3 - 2 * u);
                return new CameraKey(t, a.Azimuth + (b.Azimuth - a.Azimuth) * u, a.Elevation + (b.Elevation - a.Elevation) * u, a.Distance + (b.Distance - a.Distance) * u);
            }
            return _keys[_keys.Length - 1];
        }
    }

    public sealed class Lesson
    {
        public string Id { get; }
        public string TitleEn { get; }
        public string TitleHu { get; }
        public string BodyEn { get; }
        public string BodyHu { get; }
        public LessonRun A { get; }
        public LessonRun B { get; }
        /// <summary>Preferred key metric; the first available metric is used when a run lacks it.</summary>
        public string Metric { get; }
        public CameraPath Camera { get; }
        string HonestyOverrideEn { get; }
        string HonestyOverrideHu { get; }
        /// <summary>True for lessons that show the coupled yield model (they get the yield summary and their own honesty note).</summary>
        public bool IsYield => Metric != null && Metric.StartsWith("yield_", StringComparison.Ordinal);

        public Lesson(string id, string titleEn, string titleHu, string bodyEn, string bodyHu, LessonRun a, LessonRun b, string metric, CameraPath camera,
            string honestyEn = null, string honestyHu = null)
        {
            Id = id; TitleEn = titleEn; TitleHu = titleHu; BodyEn = bodyEn; BodyHu = bodyHu; A = a; B = b; Metric = metric; Camera = camera;
            HonestyOverrideEn = honestyEn; HonestyOverrideHu = honestyHu;
        }

        /// <summary>The honesty line shown under the lesson text: the lesson's own, or the general not-validated-for-yield statement.</summary>
        public string Honesty(string language) => language == "hu" ? (HonestyOverrideHu ?? LessonCatalog.HonestyHu) : (HonestyOverrideEn ?? LessonCatalog.HonestyEn);
        /// <summary>The lesson body states its own limit: not validated for yield, or (yield lesson) not calibrated to a cultivar.</summary>
        public bool BodyStatesLimit(string language) => language == "hu"
            ? Body(language).Contains("nincs validálva") || Body(language).Contains("nincs kalibrálva")
            : Body(language).Contains("not validated for yield") || Body(language).Contains("not calibrated to a cultivar");

        public string Title(string language) => language == "hu" ? TitleHu : TitleEn;
        public string Body(string language) => language == "hu" ? BodyHu : BodyEn;
        /// <summary>Lessons flagged in the menu while their model is being corrected. None since the E4 re-baseline (2026-12-04): every lesson text matches the model version 2 outputs.</summary>
        public bool Updating => false;
        public string MenuTitle(string language) => Updating ? Title(language) + (language == "hu" ? " (frissítés alatt \u2013 modellkorrekció folyamatban)" : " (updating \u2013 model fix in progress)") : Title(language);
    }

    public static class LessonCatalog
    {
        const string Baseline = "baseline.json";
        static readonly CameraPath Orbit = new CameraPath(new CameraKey(0, 28, 12, 2.3f), new CameraKey(1, 118, 20, 2.1f));
        static readonly CameraPath Rise = new CameraPath(new CameraKey(0, 35, 6, 2.5f), new CameraKey(.5f, 60, 16, 2.2f), new CameraKey(1, 95, 22, 1.9f));
        static readonly CameraPath Sweep = new CameraPath(new CameraKey(0, -20, 10, 2.4f), new CameraKey(1, 70, 14, 2.4f));

        public static IReadOnlyList<Lesson> All { get; } = Array.AsReadOnly(new[]
        {
            new Lesson("temperature", "Cooler versus warmer",
                "Hűvösebb és melegebb környezet",
                "Both plants are the same RX958 tomato with the same seed and the same prescribed light. Only the constant daily mean temperature differs: 24 °C in run A and 16 °C in run B. In the model, temperature sets the rate of development, so the warmer plant flowers earlier (day 45 against day 74) and completes its 38 leaves by about day 97 against day 155. Because the cooler plant keeps adding leaves for longer, the B minus A leaf-area difference is negative early and positive late: its canopy peaks later and is larger (about 4.5 m² on day 161 against 2.8 m² on day 108), a model result under constant temperature and not a calibrated one. The model is built from published relationships and is not validated for yield, so read the curves as an illustration of the mechanism, not as a forecast.",
                "Mindkét növény ugyanaz az RX958 paradicsom, azonos maggal és azonos előírt fénnyel. Csak az állandó napi középhőmérséklet különbözik: az A futtatásban 24 °C, a B futtatásban 16 °C. A modellben a hőmérséklet a fejlődés ütemét szabja meg, ezért a melegebb növény korábban virágzik (a 45. napon a 74. nap helyett), és 38 levelét körülbelül a 97. napra fejleszti ki a 155. nap helyett. Mivel a hűvösebb növény tovább fejleszt levelet, a B mínusz A levélfelület-különbség korán negatív, később pozitív: lombozata később éri el csúcsát és nagyobb (mintegy 4,5 m² a 161. napon, szemben a 2,8 m²-rel a 108. napon), ez az állandó hőmérsékletű modell eredménye, nem kalibrált érték. A modell publikált összefüggésekre épül, termésre nincs validálva, ezért a görbék a mechanizmust szemléltetik, nem előrejelzést adnak.",
                new LessonRun("Warmer, 24 °C", "warmer.json"), new LessonRun("Cooler, 16 °C", "cooler.json"), "leaf_area_m2", Orbit),

            new Lesson("light", "Lower light (PAR)",
                "Kevesebb fény (PAR)",
                "Run A receives the baseline 6 MJ m⁻² day⁻¹ of PAR and run B receives 3 MJ m⁻² day⁻¹, with identical temperature, seed and parameters. In the reduced dry-matter model (S) daily assimilate depends on the light the canopy receives, so less light leaves less dry matter to share among leaves, stem and fruit. The shortfall also feeds back on leaf expansion, so the shaded plant builds its canopy later and smaller (peak leaf area about 2.2 m² against 3.3 m²) and its biomass stays below the baseline throughout. These PAR levels are exploratory design inputs, and the model is literature-based and not validated for yield.",
                "Az A futtatás az alap 6 MJ m⁻² nap⁻¹ PAR-t kapja, a B futtatás 3 MJ m⁻² nap⁻¹-t, azonos hőmérséklettel, maggal és paraméterekkel. A redukált szárazanyag-modellben (S) a napi asszimiláta a lombozat által kapott fénytől függ, ezért kevesebb fénynél kevesebb szárazanyag jut a levelek, a szár és a termés között megosztani. A hiány visszahat a levélnövekedésre is, így a gyengébben megvilágított növény később és kisebb lombozatot épít (a levélfelület csúcsa mintegy 2,2 m², szemben a 3,3 m²-rel), biomasszája pedig végig az alapváltozat alatt marad. A PAR-szintek feltáró jellegű tervezési bemenetek, a modell szakirodalmi alapú, termésre nincs validálva.",
                new LessonRun("Baseline, 6 MJ PAR", Baseline), new LessonRun("Lower PAR, 3 MJ", "lower-par.json"), "biomass_g", Rise),

            new Lesson("resources", "Water and nitrogen limits",
                "Víz- és nitrogénkorlátozás",
                "Run B applies prescribed multipliers of 0.6 for water and 0.8 for nitrogen, while run A has none. The model scales growth by the smaller of the two multipliers, so this is a single imposed limitation and not a simulated soil water or nitrogen balance. Compare dry matter in A and B to see how the penalty accumulates over time. Because these stress factors are inputs you choose and the model is not validated for yield, read the contrast qualitatively.",
                "A B futtatás előírt szorzókat alkalmaz: 0,6 a víz és 0,8 a nitrogén esetében, az A futtatásban nincs korlátozás. A modell a két szorzó közül a kisebbikkel skálázza a növekedést, ezért ez egyetlen előírt korlátozás, nem szimulált talajvíz- vagy nitrogénmérleg. Hasonlítsa össze a szárazanyagot A és B között, és figyelje, hogyan halmozódik a veszteség az idő során. Mivel a stressztényezők választott bemenetek, a modell pedig termésre nincs validálva, a különbséget kvalitatívan értelmezze.",
                new LessonRun("No limitation", Baseline), new LessonRun("Water 0.6, nitrogen 0.8", "resource-limits.json"), "biomass_g", Orbit),

            new Lesson("topping", "Pruning: topping the primary shoot",
                "Metszés: a főhajtás visszacsípése",
                "Run B tops the primary shoot at the opening of day 70, after four trusses have formed: apical growth stops and no mass is removed, while existing trusses and fruit keep developing. Run A is left untopped. Watch plant height level off in B while A keeps climbing. The event is an exploratory management example and the model is literature-based and not validated for yield, so it shows the direction of the response rather than its size.",
                "A B futtatás a 70. nap elején, négy fürt kialakulása után visszacsípi a főhajtást: a csúcsi növekedés megáll, tömeg nem távozik, a meglévő fürtök és termések tovább fejlődnek. Az A futtatásban nincs visszacsípés. Figyelje, hogy B-ben a növénymagasság ellaposodik, miközben A tovább emelkedik. Az esemény feltáró jellegű kezelési példa, a modell szakirodalmi alapú és termésre nincs validálva, ezért a válasz irányát mutatja, nem a nagyságát.",
                new LessonRun("Untopped", Baseline), new LessonRun("Topped on day 70", "topped.json"), "height_m", Sweep),

            new Lesson("ripe-fruit", "Ripe-fruit management",
                "Érett termések kezelése",
                "The two plants are identical tomatoes. In run A ripe fruit is picked automatically as soon as it becomes eligible, while in run B it stays attached. In the S model fruit are sinks that compete with vegetative growth for the dry-matter budget, so leaving ripe fruit on the plant changes where assimilate goes. Harvested mass accumulates only in A, because B never picks. The model is literature-based and not validated for yield, so use this to see the bookkeeping, not to estimate a harvest.",
                "A két növény azonos paradicsom. Az A futtatásban az érett termést automatikusan leszedik, amint szedhetővé válik, a B futtatásban a növényen marad. Az S modellben a termések nyelők, amelyek a vegetatív növekedéssel versengenek a szárazanyag-keretért, ezért az érett termés a növényen hagyása megváltoztatja az asszimiláta útját. A szedett tömeg csak A-ban gyűlik, mert B soha nem szed. A modell szakirodalmi alapú és termésre nincs validálva, ezért a könyvelés megértésére használja, nem a termés becslésére.",
                new LessonRun("Remove ripe fruit", Baseline, cropOptionKey: "harvest", cropOptionValue: "remove_ripe"),
                new LessonRun("Keep ripe fruit attached", Baseline, cropOptionKey: "harvest", cropOptionValue: "keep_ripe"), "harvest_g", Rise),

            new Lesson("tomato-maize", "Tomato versus maize",
                "Paradicsom és kukorica",
                "Both plants grow under the same prescribed 20 °C and 6 MJ m⁻² day⁻¹ PAR with the S model. Tomato builds a branching shoot with trusses of fruit and keeps climbing until about day 120, while maize builds a single unbranched stem of 20 leaves with an ear in a mid-stem leaf axil and a tassel at the top, reaches its height of about 2.2 m by day 93 and finishes at day 150. Compare the height curves and the final plant shapes. The two crops use separate parameter sets with different evidence quality, and the model is not validated for yield, so compare architecture and timing, not productivity.",
                "Mindkét növény ugyanazon előírt 20 °C-on és 6 MJ m⁻² nap⁻¹ PAR mellett nő, az S modellel. A paradicsom elágazó hajtást épít termésfürtökkel, és körülbelül a 120. napig tovább magasodik; a kukorica egyetlen el nem ágazó szárat épít 20 levéllel, a szár közepén levélhónaljban csővel, a csúcson címerrel, a 93. napra eléri a mintegy 2,2 m-es magasságát, és a 150. napon fejeződik be. Hasonlítsa össze a magassággörbéket és a végső növényalakot. A két faj külön paraméterkészletet használ, eltérő bizonyítékminőséggel, a modell termésre nincs validálva, ezért az architektúrát és az időzítést hasonlítsa, ne a termőképességet.",
                new LessonRun("Tomato", Baseline), new LessonRun("Maize", crop: "maize", profile: "reduced-dm", preset: "Baseline"), "height_m", Orbit),

            new Lesson("tomato-potato", "Tomato versus potato",
                "Paradicsom és burgonya",
                "Both plants grow under the same prescribed 20 °C and 6 MJ m⁻² day⁻¹ PAR with the S model. Tomato fruit form on trusses above ground, whereas potato tubers form on stolon tips below ground, so the yield organ sits in a different place in each plant. Watch the foliage develop and compare the leaf-area curves. The crops use separate literature-derived parameter sets and the model is not validated for yield, so the contrast is about structure and timing.",
                "Mindkét növény ugyanazon előírt 20 °C-on és 6 MJ m⁻² nap⁻¹ PAR mellett nő, az S modellel. A paradicsomtermés a föld feletti fürtökön fejlődik, a burgonyagumó a föld alatti sztólóvégeken, így a termésképző szerv mindkét növényben máshol van. Kövesse a lombozat fejlődését és hasonlítsa össze a levélfelület-görbéket. A fajok külön, szakirodalomból származtatott paraméterkészletet használnak, a modell termésre nincs validálva, így a különbség a szerkezetről és az időzítésről szól.",
                new LessonRun("Tomato", Baseline), new LessonRun("Potato", crop: "potato", profile: "reduced-dm", preset: "Baseline"), "leaf_area_m2", Sweep),

            new Lesson("model-profiles", "Same tomato, two model profiles",
                "Ugyanaz a paradicsom, két modellprofil",
                "Both runs use identical inputs. Run A uses the botanical profile (B), whose architecture follows botanical anchors without a resource budget. Run B uses the reduced dry-matter profile (S), where assimilate supply feeds back on leaf expansion and fruit size. Differences in leaf area show what the source/sink budget adds to the botanical skeleton. Both profiles are literature-based simplifications and are not validated for yield.",
                "Mindkét futtatás azonos bemenetekkel dolgozik. Az A futtatás a botanikai profilt (B) használja, amelynek architektúrája botanikai horgonyokat követ erőforrás-keret nélkül. A B futtatás a redukált szárazanyag-profilt (S) használja, ahol az asszimiláta-ellátás visszahat a levélnövekedésre és a termésméretre. A levélfelület-különbség megmutatja, mit ad a forrás-nyelő keret a botanikai vázhoz. Mindkét profil szakirodalmi egyszerűsítés, termésre nincs validálva.",
                new LessonRun("Botanical profile (B)", Baseline, profile: "botanical"), new LessonRun("Reduced dry matter (S)", Baseline, profile: "reduced-dm"), "leaf_area_m2", Orbit),

            new Lesson("yield-season", "Yield under a greenhouse season",
                "Termés egy üvegházi szezonban",
                "Both plants are the same tomato under the Vanthoor (2011) yield model coupled to the botanical architecture, from transplanting through a 120-day greenhouse season. Run A grows under a spring greenhouse climate and run B under a cooler one; only the hourly forcing differs. The yield model supplies the dry-matter budget while the architecture keeps the positions of trusses and fruit, so harvested yield builds up as a curve you can compare between A and B. The leaf area drawn on the 3D plant is smaller than the model's own LAI-based leaf area, and the panel reports both. Yield comes from the Vanthoor model, verified against published simulations within documented deviations, and is not calibrated to a cultivar, so read it as a model result rather than a forecast.",
                "Mindkét növény ugyanaz a paradicsom, a botanikai architektúrához kapcsolt Vanthoor (2011) termésmodellel, az átültetéstől egy 120 napos üvegházi szezonon át. Az A futtatás tavaszi üvegházi klímában nő, a B hűvösebben; csak az óránkénti kényszerítés különbözik. A termésmodell adja a szárazanyag-keretet, az architektúra pedig a fürtök és termések helyét, így a leszedett termés görbeként épül fel, amelyet A és B között hasonlíthat össze. A 3D növényen rajzolt levélfelület kisebb a modell saját, LAI-alapú levélfelületénél, az oldalpanel mindkettőt közli. A termés a Vanthoor-modellből származik, közölt szimulációkkal vetették össze a dokumentált eltérések keretein belül, fajtára nincs kalibrálva, ezért modelleredmény, nem előrejelzés.",
                new LessonRun("Spring greenhouse", "../yield/" + ShellModel.YieldExample),
                new LessonRun("Cooler greenhouse", "../yield/" + ShellModel.YieldExample, hourlyWeather: ShellModel.YieldCoolerForcing),
                YieldView.FwPerPlant, Orbit, YieldView.HonestyEn, YieldView.HonestyHu)
        });

        public static Lesson ById(string id) => All.FirstOrDefault(l => string.Equals(l.Id, id, StringComparison.OrdinalIgnoreCase))
            ?? throw new ArgumentException("Unknown lesson '" + id + "'. Known: " + string.Join(", ", All.Select(l => l.Id)), nameof(id));

        public const string HonestyEn = "Literature-based simulation; not validated for yield.";
        public const string HonestyHu = "Szakirodalmi alapú szimuláció; termésre nincs validálva.";
        public static string Honesty(string language) => language == "hu" ? HonestyHu : HonestyEn;

        /// <summary>Builds the frozen native request for one lesson run. Example files are resolved relative to examplesDirectory.</summary>
        public static ScenarioRunRequest Build(LessonRun run, string dataDirectory, string examplesDirectory)
        {
            if (run == null) throw new ArgumentNullException(nameof(run));
            ScenarioModel draft;
            if (run.Example != null)
            {
                string path = Path.Combine(examplesDirectory, run.Example);
                if (!File.Exists(path)) throw new FileNotFoundException("Lesson example scenario is missing.", path);
                draft = ScenarioModel.LoadFile(path);
            }
            else
            {
                draft = ScenarioModel.Create(Path.Combine(dataDirectory, "crops", run.Crop, run.Crop + ".yaml"), null, "reduced-dm", ulong.MaxValue);
                if (run.Preset != null) ScenarioPreset.Choices.Single(p => p.Label == run.Preset).Apply(draft);
            }
            if (run.HourlyWeather != null) draft.SetHourlyWeather(run.HourlyWeather);
            if (run.Profile != null) draft.SetProfile(run.Profile);
            if (run.CropOptionKey != null) draft.SetCropOption(run.CropOptionKey, run.CropOptionValue);
            return draft.PrepareRun(run.RequestedDay);
        }

        /// <summary>The coupled yield scenario for the shell's Y profile (spring or cooler greenhouse), as a frozen native request.</summary>
        public static ScenarioRunRequest BuildYieldScenario(string label, string dataDirectory)
        {
            string path = Path.GetFullPath(Path.Combine(dataDirectory, "..", "examples", "yield", ShellModel.YieldExample));
            if (!File.Exists(path)) throw new FileNotFoundException("The coupled yield example scenario is missing.", path);
            var draft = ScenarioModel.LoadFile(path);
            if (label == ShellModel.YieldCooler) draft.SetHourlyWeather(ShellModel.YieldCoolerForcing);
            else if (label != ShellModel.YieldSpring) throw new ArgumentException("Unknown coupled yield scenario '" + label + "'.", nameof(label));
            return draft.PrepareRun(null);
        }

        public static string ExamplesDirectory(string dataDirectory) =>
            Path.GetFullPath(Path.Combine(dataDirectory, "..", "examples", "single-plant"));
    }
}
