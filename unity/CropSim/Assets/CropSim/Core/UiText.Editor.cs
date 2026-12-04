namespace CropSim.Core
{
    public static partial class UiText
    {
        // Scenario draft (Expert editor).
        static void Editor()
        {
            Add("Use template or named set", "Sablon vagy elnevezett készlet használata");
            Add("B · Botanical", "B · Botanikai");
            Add("F · Fractal anchored", "F · Fraktál (horgonyzott)");
            Add("S · Reduced dry matter", "S · Redukált szárazanyag");
            Add("Y · Vanthoor yield on botanical architecture", "Y · Vanthoor-termés botanikai architektúrán");
            Add("Y · Vanthoor yield on fractal architecture", "Y · Vanthoor-termés fraktál architektúrán");
            AddExact("Constant", "Állandó");
            Add("Daily weather rows", "Napi időjárási sorok");
            Add("Daily temperatures", "Napi hőmérsékletek");
            Add("Weather CSV path", "Időjárási CSV elérési útja");
            Add("Synthetic season", "Szintetikus szezon");
            Add("Scenario draft", "Forgatókönyv-tervezet");
            Add("Scenario \"", "A(z) \"");
            Add("\" applied to the draft.", "\" forgatókönyv alkalmazva a tervezetre.");
            Add("Custom template", "Egyéni sablon");
            Add("Model profile", "Modellprofil");
            Add("Seed (uint64)", "Véletlenmag (uint64)");
            Add("Exploratory presets [D]", "Feltáró előbeállítások [D]");
            Add("Forcing preset", "Környezeti hajtóerő előbeállítása");
            Add("Exploratory forcing applied to the draft.", "A feltáró környezeti hajtóerő alkalmazva a tervezetre.");
            Add("Apply preset to forcing", "Előbeállítás alkalmazása a hajtóerőre");
            Add("Applying a preset replaces the temperature, PAR, water and nitrogen inputs and any daily schedule. [D] levels are exploratory design choices.", "Az előbeállítás felülírja a hőmérséklet-, PAR-, víz- és nitrogénbemenetet és minden napi ütemezést. A [D] szintek feltáró tervezési döntések.");
            Add("Prescribed environment", "Előírt környezet");
            Add("Endpoints and requested day", "Végpontok és kért nap");
            Add("Scheduled management", "Ütemezett kezelés");
            Add("Crop options", "Növényi beállítások");
            Add("Scenario file and evidence", "Forgatókönyv-fájl és bizonyítékok");
            Add("Template default", "Sablon alapértéke");
            Add("Parameter set", "Paraméterkészlet");
            Add("Forcing type", "Hajtóerő típusa");
            Add("Switching forcing type replaces the previous schedule. Day 0 initializes the crop propagule. Daily rows start on day 1 and never repeat.", "A hajtóerő típusának váltása felülírja az előző ütemezést. A 0. nap inicializálja a növény szaporítóanyagát. A napi sorok az 1. napon kezdődnek és nem ismétlődnek.");
            Add("Use an absolute CSV path, or a path from the application's working directory. Required columns are day and temperature_degC. Optional columns are date, radiation_mj_m2_day, par_mj_m2_day, water_stress and nitrogen_stress.", "Használjon abszolút CSV-útvonalat vagy az alkalmazás munkakönyvtárából induló útvonalat. A kötelező oszlopok: day és temperature_degC. Opcionális oszlopok: date, radiation_mj_m2_day, par_mj_m2_day, water_stress és nitrogen_stress.");
            Add("Amplitude (°C)", "Amplitúdó (°C)");
            Add("Phase day (0–365)", "Fáziselcsúszás napja (0–365)");
            Add("Temperature follows a 365-day sine cycle. Phase day is its warm-going mean crossing.", "A hőmérséklet 365 napos szinuszciklust követ. A fázisnap az a nap, amikor az átlag felett emelkedik.");
            Add("Mean temperature (°C)", "Átlaghőmérséklet (°C)");
            Add("Initial / fallback temperature (°C)", "Kezdeti / tartalék hőmérséklet (°C)");
            Add("PAR (MJ/m²/day)", "PAR (MJ/m²/nap)");
            Add("Global light (MJ/m²/day)", "Globálsugárzás (MJ/m²/nap)");
            Add("Ground area (m²/plant)", "Alapterület (m²/növény)");
            Add("Water multiplier (0–1)", "Vízszorzó (0–1)");
            Add("Nitrogen multiplier (0–1)", "Nitrogénszorzó (0–1)");
            Add("Blank values use native defaults or the static fallback for missing row values. PAR takes precedence over global light. The model uses the smaller of the two prescribed resource multipliers.", "Az üres értékek a natív alapértéket vagy a hiányzó sorértékek statikus tartalékát használják. A PAR elsőbbséget élvez a globálsugárzással szemben. A modell a két előírt erőforrás-szorzó közül a kisebbet használja.");
            Add("Paste tab-separated rows without a header. Columns are day, mean °C, PAR, global light, water, nitrogen and date label. Day and temperature are required. Leave optional cells blank.", "Illesszen be tabulátorral tagolt sorokat fejléc nélkül. Az oszlopok: nap, átlag °C, PAR, globálsugárzás, víz, nitrogén és dátumcímke. A nap és a hőmérséklet kötelező. Az opcionális cellákat hagyja üresen.");
            Add("Enter one daily mean temperature (°C) per line. Light, water and nitrogen use the static values below.", "Soronként egy napi átlaghőmérsékletet (°C) adjon meg. A fény, a víz és a nitrogén az alábbi statikus értékeket használja.");
            Add("Embedded rows take precedence over the CSV path retained in this file.", "A beágyazott sorok elsőbbséget élveznek a fájlban megőrzött CSV-útvonallal szemben.");
            Add("Daily rows have a pending edit.", "A napi sorokon függőben lévő módosítás van.");
            Add("Daily schedule is ready.", "A napi ütemezés kész.");
            Add("Validate daily rows", "Napi sorok ellenőrzése");
            Add("Management stop day", "A kezelés leállításának napja");
            Add("First harvest day", "Az első szüret napja");
            Add("Calendar days follow the crop's sowing or planting origin. Blank inherits crop settings. A zero disables that configured day. First harvest timing and physiological maturity are distinct from management termination.", "A naptári napok a növény vetési vagy ültetési napjától számítanak. Az üres érték a növény beállítását örökli. A nulla kikapcsolja az adott napot. Az első szüret időzítése és a fiziológiai érettség különbözik a kezelés leállításától.");
            Add("Safety limit (days)", "Biztonsági határ (nap)");
            Add("The safety limit is a numerical guard. Blank uses the native default. The crop and parameter set provide the lifecycle endpoint and origin.", "A biztonsági határ numerikus védelem. Üresen a natív alapérték érvényes. Az életciklus végpontját és kezdetét a növény és a paraméterkészlet adja.");
            Add("Run through day", "Futtatás eddig a napig");
            Add("Optional playback horizon for this run. Zero shows initialization. Blank requests the native endpoint. Native preflight checks schedule coverage through the request or an earlier hard bound.", "Opcionális lejátszási horizont ehhez a futtatáshoz. A nulla az inicializálást mutatja. Üresen a natív végpontot kéri. A natív előellenőrzés a kért napig vagy egy korábbi kemény határig ellenőrzi az ütemezés lefedettségét.");
            Add("Growth habit", "Növekedési típus");
            Add("Harvest ripe fruit", "Érett termés szüretelése");
            Add("Side shoot removal", "Oldalhajtások eltávolítása");
            Add("Age-based leaf removal", "Korfüggő levéleltávolítás");
            AddExact("Topping", "Visszacsípés");
            Add("Truss limit (1–40)", "Fürtök korlátja (1–40)");
            AddExact("Propagule", "Szaporítóanyag");
            Add("Maturity class", "Érési osztály");
            Add("Leaving an option at its inherited value uses crop and parameter-set settings. Changing crop resets the named set and crop options.", "Az örökölt értéken hagyott beállítás a növény és a paraméterkészlet értékét használja. A növény váltása visszaállítja az elnevezett készletet és a növényi beállításokat.");
            Add("Scenario ID", "Forgatókönyv azonosítója");
            Add("Scenario label", "Forgatókönyv címkéje");
            Add("Scenario JSON path", "Forgatókönyv JSON elérési útja");
            Add("Scenario loaded into the draft.", "A forgatókönyv betöltve a tervezetbe.");
            Add("Load scenario JSON", "Forgatókönyv JSON betöltése");
            Add("Scenario draft saved.", "A forgatókönyv-tervezet mentve.");
            Add("Save scenario JSON", "Forgatókönyv JSON mentése");
            Add("[M] mapped evidence · [E] estimate · [D] design choice · [?] unknown. Edits record new [D] input evidence and keep unaffected source records.", "[M] leképezett bizonyíték · [E] becslés · [D] tervezési döntés · [?] ismeretlen. A módosítások új [D] bemeneti bizonyítékot rögzítenek, az érintetlen forrásrekordokat megtartják.");
            Add("Input evidence", "Bemeneti bizonyítékok");
            Add("Enter a path for the scenario JSON.", "Adjon meg elérési utat a forgatókönyv JSON-hoz.");
            Add("Radiation drives the reduced dry-matter budget.", "A sugárzás hajtja a redukált szárazanyag-mérleget.");
            Add("Radiation is inactive for the current model selections.", "A sugárzás inaktív a jelenlegi modellválasztással.");
            Add(" Group choices: ", " Csoportos választások: ");
            Add(" Imported inputs: ", " Importált bemenetek: ");
            Add("Coverage through day ", "Lefedettség a következő napig: ");
            Add("Native fallback: ", "Natív tartalék: ");
            Add("Daily rows start", "A napi sorok kezdődnek");
        }

        // Scheduled management events.
        static void Events()
        {
            Add("Start of day", "A nap kezdete");
            Add("End of day", "A nap vége");
            Add("Top primary shoot", "Fő hajtás visszacsípése");
            Add("Prune organ", "Szerv metszése");
            Add("Harvest ripe fruit", "Érett termés szüretelése");
            Add("Apply or cancel the scheduled event edit before continuing.", "A folytatás előtt alkalmazza vagy vesse el az ütemezett esemény módosítását.");
            Add("Adding a scheduled event upgrades this draft to scenario v2.", "Ütemezett esemény hozzáadása a tervezetet v2 forgatókönyvvé frissíti.");
            Add("Scenario v2 · submitted order. Native playback uses chronological phase and action order.", "v2 forgatókönyv · beküldési sorrend. A natív lejátszás időrendi fázis- és műveleti sorrendet használ.");
            Add("Event days use the crop calendar. Start-of-day uses the opening graph from the previous day. End-of-day uses the graph after growth. Native execution checks each target and rolls back an invalid day.", "Az esemény napjai a növény naptárát használják. A nap eleji esemény az előző nap záró gráfját használja. A nap végi esemény a növekedés utáni gráfot használja. A natív végrehajtás minden célt ellenőriz, és az érvénytelen napot visszavonja.");
            Add(" · day ", " · nap ");
            AddExact("Edit", "Szerkesztés");
            AddExact("Remove", "Eltávolítás");
            Add("Add scheduled event", "Ütemezett esemény hozzáadása");
            Add("Exploratory topping scheduled for day ", "Feltáró visszacsípés ütemezve erre a napra: ");
            Add("Use playback day for exploratory topping [D]", "A lejátszási nap használata feltáró visszacsípéshez [D]");
            Add("Select a stored tomato day with an emerged stem. The preset uses the next stored day and requires a run with the same draft inputs. Topping arrests the primary apex and keeps existing organs and fruit ripening.", "Válasszon egy tárolt paradicsom-napot kikelt szárral. Az előbeállítás a következő tárolt napot használja, és azonos tervezet-bemenetű futtatást igényel. A visszacsípés megállítja a fő csúcsot, a meglévő szerveket megtartja, a termés tovább érik.");
            Add("Scheduled management is available for tomato.", "Az ütemezett kezelés a paradicsomhoz érhető el.");
            Add("Event ID", "Esemény azonosítója");
            Add("Event day (1–5000)", "Esemény napja (1–5000)");
            AddExact("Action", "Művelet");
            AddExact("Phase", "Fázis");
            Add("Stable organ ID", "Állandó szervazonosító");
            Add("Inspect matching playback targets", "Az illeszkedő lejátszási célok vizsgálata");
            Add("Target type · stable organ", "Cél típusa · állandó szerv");
            Add("Target type · primary shoot", "Cél típusa · fő hajtás");
            Add("No eligible organs were found on the selected playback day.", "A kiválasztott lejátszási napon nincs megfelelő szerv.");
            Add("Stored organ", "Tárolt szerv");
            Add("Playback targets changed. Inspect the selected day again.", "A lejátszási célok megváltoztak. Vizsgálja meg újra a kiválasztott napot.");
            Add("Use stored organ and event day", "A tárolt szerv és az esemény napjának használata");
            Add("Add a scheduled management event", "Ütemezett kezelési esemény hozzáadása");
            Add("Edit scheduled event ", "Ütemezett esemény szerkesztése: ");
            Add("Pruning targets an active leaf, cotyledon or inflorescence subtree. Harvest targets attached ripe fruit. Organ IDs come from inspected playback or the organ export. Changes to scenario inputs can change those IDs.", "A metszés aktív levél, sziklevél vagy virágzat részfa célozza. A szüret a növényen lévő érett termést célozza. A szervazonosítók a megvizsgált lejátszásból vagy a szervexportból származnak. A forgatókönyv bemeneteinek módosítása megváltoztathatja ezeket.");
            Add("New inputs use [D] design evidence. The editor keeps mapped evidence on unchanged event fields.", "Az új bemenetek [D] tervezési bizonyítékot használnak. A szerkesztő a változatlan eseménymezőkön megtartja a leképezett bizonyítékot.");
            Add("Enter an integer event day from 1 to 5000.", "Adjon meg egész eseménynapot 1 és 5000 között.");
            Add("Enter a stable organ ID from 1 to 4294967295.", "Adjon meg állandó szervazonosítót 1 és 4294967295 között.");
            Add("Apply scheduled event", "Ütemezett esemény alkalmazása");
            Add("Cancel event edit", "Eseményszerkesztés elvetése");
        }
    }
}
