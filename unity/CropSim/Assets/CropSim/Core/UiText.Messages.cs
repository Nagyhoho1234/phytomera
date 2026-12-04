namespace CropSim.Core
{
    public static partial class UiText
    {
        // Validation and status messages raised by the scenario model, scheduled events, research execution and checkpoints.
        // They reach the user through the status lines, so they are translated like the interface text.
        static void Messages()
        {
            // scenario model
            Add("Unexpected content after the scenario object.", "Váratlan tartalom a forgatókönyv-objektum után.");
            Add("Invalid scenario JSON. ", "Érvénytelen forgatókönyv-JSON. ");
            Add("Invalid JSON token near character ", "Érvénytelen JSON-elem a következő karakter közelében: ");
            Add("JSON does not allow trailing commas.", "A JSON nem engedélyez záró vesszőt.");
            Add("Requested day must be an integer from 0 to 5000.", "A kért nap 0 és 5000 közötti egész szám legyen.");
            Add("Unknown crop.", "Ismeretlen növény.");
            Add("Remove the draft's scheduled events before changing crops.", "Növényváltás előtt távolítsa el a tervezet ütemezett eseményeit.");
            Add("This scenario has explicit crop overrides or a leaf clock. Remove those inputs in the source JSON before changing crop.", "Ez a forgatókönyv kifejezett növényi felülírásokat vagy levélórát tartalmaz. Növényváltás előtt távolítsa el ezeket a forrás-JSON-ban.");
            Add("Seed must be an integer from 0 to 18446744073709551615.", "A véletlenmag 0 és 18446744073709551615 közötti egész szám legyen.");
            Add("Select the Y profile in the application bar to load the coupled greenhouse scenario.", "A kapcsolt üvegházi forgatókönyv betöltéséhez válassza az Y profilt az alkalmazássávban.");
            Add("Hourly forcing applies to the coupled yield profiles only.", "Az órás hajtóerő csak a kapcsolt termésprofilokra vonatkozik.");
            Add("This crop does not support ", "Ez a növény nem támogatja ezt: ");
            AddExact("Truss limit", "Fürtkorlát");
            Add("Enter a truss limit from 1 to 40.", "Adjon meg 1 és 40 közötti fürtkorlátot.");
            Add("Expected true or false.", "Igen vagy nem érték szükséges.");
            AddExact("Safety day", "Biztonsági nap");
            AddExact("Management termination day", "A kezelés leállításának napja");
            AddExact("Requested day", "Kért nap");
            Add("Select an inline schedule first.", "Előbb válasszon beágyazott ütemezést.");
            Add("Provide 1 to 5000 daily rows.", "Adjon meg 1 és 5000 közötti számú napi sort.");
            Add("Schedule row ", "Ütemezési sor ");
            Add("User-prescribed weather value.", "A felhasználó által előírt időjárási érték.");
            Add("Removed weather values use native fallbacks.", "Az eltávolított időjárási értékek natív tartalékot használnak.");
            Add("User-prescribed daily forcing.", "A felhasználó által előírt napi hajtóerő.");
            Add("Expected consecutive day ", "Egymást követő nap szükséges: ");
            Add(", starting at day 1.", ", az 1. naptól kezdve.");
            Add("Invalid quoted date label.", "Érvénytelen idézett dátumcímke.");
            Add(" exploratory daily mean (°C).", " feltáró napi átlag (°C).");
            Add(" exploratory PAR (MJ m⁻² d⁻¹).", " feltáró PAR (MJ m⁻² nap⁻¹).");
            Add(" exploratory water multiplier (0–1).", " feltáró vízszorzó (0–1).");
            Add(" exploratory nitrogen multiplier (0–1).", " feltáró nitrogénszorzó (0–1).");
            Add("User-selected scenario input.", "A felhasználó által kiválasztott forgatókönyv-bemenet.");
            Add("User-prescribed scenario input.", "A felhasználó által előírt forgatókönyv-bemenet.");
            Add("Unknown curated model profile: ", "Ismeretlen gondozott modellprofil: ");
            Add(" must be an integer from ", " egész szám legyen, ettől: ");
            Add("Expected a finite decimal number. Use a dot as the decimal separator.", "Véges tizedes szám szükséges. Tizedeselválasztóként pontot használjon.");
            Add(" must be numeric.", " szám legyen.");
            Add("Unknown forcing field: ", "Ismeretlen hajtóerő-mező: ");
            Add(" is outside its valid range.", " kívül esik az érvényes tartományon.");
            Add(" must be Boolean.", " logikai érték legyen.");
            Add(" has an unsupported value.", " nem támogatott értéket tartalmaz.");
            Add(" must be an object.", " objektum legyen.");
            Add("Unsupported scenario field ", "Nem támogatott forgatókönyv-mező: ");
            Add(" must be an unsigned 64-bit integer of at least ", " előjel nélküli 64 bites egész szám legyen, legalább ");
            Add(" must be ", " ez legyen: ");
            Add("a string.", "szöveg.");
            Add("a nonempty string.", "nem üres szöveg.");
            Add("The editor requires scenario JSON with run_spec_version set to 1 or 2.", "A szerkesztőhöz 1-es vagy 2-es run_spec_version értékű forgatókönyv-JSON kell.");
            Add("Invalid JSON value at ", "Érvénytelen JSON-érték itt: ");
            Add("/variant must agree with /model_profile.", "A /variant értéke egyezzen a /model_profile értékével.");
            Add("/yield requires a yield profile (yield-vanthoor or yield-wofost).", "A /yield termésprofilt igényel (yield-vanthoor vagy yield-wofost).");
            Add("/yield requires /hourly_weather_file.", "A /yield a /hourly_weather_file mezőt igényli.");
            Add("/yield requires /daily_field_weather_file for the WOFOST profiles.", "A /yield a WOFOST profilokhoz a /daily_field_weather_file mezőt igényli.");
            Add("The seasonal cycle must stay within −30 to 60 °C.", "A szezonális ciklus −30 és 60 °C között maradjon.");
            Add("Provide a weather CSV path or embedded rows.", "Adjon meg időjárási CSV-útvonalat vagy beágyazott sorokat.");
            Add("A weather hash requires embedded weather rows.", "Az időjárási lenyomathoz beágyazott időjárási sorok kellenek.");
            Add("A weather hash must contain 16 bytes.", "Az időjárási lenyomat 16 bájtos legyen.");
            AddExact("Weather hash byte", "Időjárási lenyomat bájtja");
            AddExact("Weather day", "Időjárási nap");
            Add("Weather day must equal ", "Az időjárási nap értéke ez legyen: ");
            Add(". Rows start at day 1.", ". A sorok az 1. napon kezdődnek.");
            Add("Daily mean temperature is required for weather day ", "Napi átlaghőmérséklet szükséges erre az időjárási napra: ");
            AddExact("Weather date", "Időjárási dátum");
            Add("Invalid scenario ID.", "Érvénytelen forgatókönyv-azonosító.");
            Add("Scenario evidence must be an array.", "A forgatókönyv bizonyítékai tömbként legyenek megadva.");
            AddExact("Scenario evidence entry", "Forgatókönyv-bizonyíték bejegyzése");
            AddExact("Evidence path", "Bizonyíték útvonala");
            Add("Evidence must reference a supplied scenario input: ", "A bizonyítéknak a megadott forgatókönyv-bemenetre kell hivatkoznia: ");
            AddExact("Evidence flag", "Bizonyítékjelölő");
            AddExact("Evidence note", "Bizonyítékjegyzet");
            Add("Scenario evidence ", "Forgatókönyv-bizonyíték ");
            AddExact("Physical PDF page", "Fizikai PDF-oldal");
            Add("Override keys must be JSON Pointers: ", "A felülírási kulcsok JSON-mutatók legyenek: ");
            Add("Override value is required at ", "Felülírási érték szükséges itt: ");
            AddExact("Override evidence flag", "Felülírás bizonyítékjelölője");
            AddExact("Mapped override unit", "Leképezett felülírás mértékegysége");
            AddExact("Mapped override scope", "Leképezett felülírás hatóköre");
            AddExact("Mapped override scope.v", "Leképezett felülírás hatóköre (v)");
            Add("Mapped overrides require source IDs.", "A leképezett felülírásokhoz forrásazonosítók kellenek.");
            Add("Mapped overrides require physical PDF pages.", "A leképezett felülírásokhoz fizikai PDF-oldalak kellenek.");
            AddExact("Mapped override source", "Leképezett felülírás forrása");
            AddExact("Mapped override physical page", "Leképezett felülírás fizikai oldala");

            // scheduled events
            Add("Event day must be an integer from 1 to 5000.", "Az esemény napja 1 és 5000 közötti egész szám legyen.");
            Add("Choose a supported event phase.", "Válasszon támogatott eseményfázist.");
            Add("Topping requires the primary shoot at the start of day.", "A visszacsípéshez a fő hajtás szükséges a nap elején.");
            Add("Pruning requires a positive stable organ ID.", "A metszéshez pozitív állandó szervazonosító kell.");
            Add("Harvest requires a positive stable fruit organ ID at the end of day.", "A szüret a nap végén pozitív állandó terméskezdemény-azonosítót igényel.");
            Add("Choose a supported event action.", "Válasszon támogatott eseményműveletet.");
            Add("Playback targets require a tomato run.", "A lejátszási célokhoz paradicsom-futtatás kell.");
            Add("Select a stored day with a matching event phase in the run.", "Válasszon a futtatásból egy tárolt napot, amelyhez illő eseményfázis tartozik.");
            Add("Select a stored tomato day with an emerged primary stem.", "Válasszon egy tárolt paradicsom-napot kikelt fő szárral.");
            Add("primary shoot", "fő hajtás");
            Add("start of day", "a nap kezdete");
            Add("end of day", "a nap vége");
            Add("Scheduled events must be defined.", "Az ütemezett eseményeket meg kell határozni.");
            Add("Duplicate scheduled event ID ", "Ismétlődő ütemezett esemény-azonosító: ");
            Add("Event ", "Esemény ");
            Add(" falls after the draft's day ", " a tervezet határnapja utánra esik: ");
            Add(" hard bound.", " kemény határ.");
            Add("Only one event may target organ ", "Csak egy esemény célozhatja ezt a szervet: ");
            Add(" on day ", " ezen a napon: ");
            Add("Schedule only one primary shoot topping.", "Csak egy fő hajtás visszacsípését ütemezze.");
            Add(" must be an array.", " tömb legyen.");
            Add("/target/id must be from 1 to 4294967295.", "A /target/id értéke 1 és 4294967295 között legyen.");
            Add("Exploratory scheduled management input [D].", "Feltáró ütemezett kezelési bemenet [D].");
            Add("Editor-selected scheduled management input [D].", "A szerkesztőben kiválasztott ütemezett kezelési bemenet [D].");

            // checkpoints
            Add("Load a committed run to continue from its last DAT.", "Töltsön be egy rögzített futtatást, hogy az utolsó DAT-tól folytathassa.");
            Add("This bundle format is unavailable for checkpoint continuation.", "Ez a csomagformátum nem használható az ellenőrzőpont folytatásához.");
            Add("This run has reached its available continuation horizon.", "Ez a futtatás elérte a rendelkezésre álló folytatási horizontot.");
            Add("This bundle exceeds the checkpoint continuation byte limits.", "Ez a csomag meghaladja az ellenőrzőpont-folytatás bájtkorlátait.");
            Add("The embedded forcing exceeds the checkpoint retention budget.", "A beágyazott hajtóerő meghaladja az ellenőrzőpont megőrzési keretét.");
            Add("stored checkpoint", "tárolt ellenőrzőpont");
            Add("The decoded checkpoint differs from the imported payload.", "A dekódolt ellenőrzőpont eltér az importált adattartalomtól.");
            Add("The checkpoint source changed after import. Load it again before continuing.", "Az ellenőrzőpont forrása az importálás után megváltozott. A folytatás előtt töltse be újra.");
            Add("The continuation changed the checkpoint's ", "A folytatás megváltoztatta az ellenőrzőpont következő elemét: ");
            Add("snapshot at DAT ", "pillanatkép ennél: DAT ");
            Add("daily record at DAT ", "napi rekord ennél: DAT ");
            Add("The controlled catalog manifest does not match the frozen release SHA-256.", "A kontrollált katalógus jegyzéke nem egyezik a rögzített kiadás SHA-256 értékével.");
            Add("Unexpected path in the controlled catalog.", "Váratlan útvonal a kontrollált katalógusban.");
            Add("Choose a catalog case at depth 1, 4 or 5.", "Válasszon katalógus-esetet 1, 4 vagy 5 mélységnél.");

            // research execution
            Add("Enter a local scenario JSON path.", "Adjon meg helyi forgatókönyv-JSON elérési utat.");
            Add("The saved scenario changed after selection. Reopen it before running.", "A mentett forgatókönyv a kiválasztás után megváltozott. Futtatás előtt nyissa meg újra.");
            Add("The staged scenario changed before native execution.", "Az előkészített forgatókönyv a natív végrehajtás előtt megváltozott.");
            Add("Enter a local checkpoint path.", "Adjon meg helyi ellenőrzőpont-útvonalat.");
            Add("The staged checkpoint differs from the imported payload.", "Az előkészített ellenőrzőpont eltér az importált adattartalomtól.");
            Add("The verified native research runtime is unavailable.", "Az ellenőrzött natív kutatási futtatókörnyezet nem érhető el.");
            Add("Native research exited with code ", "A natív kutatás kilépési kódja: ");
            Add("Native research finished without producing a committed bundle.", "A natív kutatás rögzített csomag létrehozása nélkül fejeződött be.");
            Add("The bundle declares an unexpected native research build.", "A csomag váratlan natív kutatási összeállítást deklarál.");
            Add("The native continuation changed the checkpoint identity or returned an unexpected DAT.", "A natív folytatás megváltoztatta az ellenőrzőpont azonosságát vagy váratlan DAT-ot adott vissza.");
            Add("The native continuation has an unexpected state hash at DAT ", "A natív folytatás váratlan állapot-lenyomatot ad ennél: DAT ");
            Add("The prepared research file changed before publication: ", "Az előkészített kutatási fájl a közzététel előtt megváltozott: ");
            Add("The native research process did not start.", "A natív kutatási folyamat nem indult el.");
            Add("Cannot run the verified native research executable. ", "Az ellenőrzött natív kutatási futtatható fájl nem indítható. ");
            Add("Missing native research runtime file: ", "Hiányzó natív kutatási futtatókörnyezeti fájl: ");
            Add("Native research runtime SHA-256 mismatch for ", "A natív kutatási futtatókörnyezet SHA-256 értéke nem egyezik ennél: ");
            Add(". Expected ", ". Várt: ");
            Add(", found ", ", talált: ");
            Add("The scenario JSON exceeds the 32 MiB input limit.", "A forgatókönyv-JSON meghaladja a 32 MiB bemeneti korlátot.");
            Add("The selected research scenario is empty.", "A kiválasztott kutatási forgatókönyv üres.");
            Add("Unexpected content after the scenario JSON object.", "Váratlan tartalom a forgatókönyv-JSON objektum után.");
            Add("The scenario must be a UTF-8 JSON object. ", "A forgatókönyv UTF-8 kódolású JSON-objektum legyen. ");
            Add("Choose a W4 whole-plant or controlled scenario JSON file.", "Válasszon W4 teljes növény vagy kontrollált forgatókönyv-JSON fájlt.");
            Add("Select a supported light mode in the scenario.", "Válasszon támogatott fényüzemmódot a forgatókönyvben.");
            Add("dimensionless discriminator", "dimenzió nélküli megkülönböztető");
            Add("integer depth", "egész mélység");
            Add("dimensionless fraction", "dimenzió nélküli hányad");
            Add("Resolved from twiggy35-inventory-v1.", "A twiggy35-inventory-v1 készletből feloldva.");
            Add("The native bundle's embedded scenario differs at ", "A natív csomag beágyazott forgatókönyve eltér itt: ");
            Add("the root", "a gyökér");
            Add("Could not stop the native research process", "A natív kutatási folyamatot nem sikerült leállítani");
            Add("Cannot read the native research exit code", "A natív kutatás kilépési kódja nem olvasható");
            Add("Cannot open a private native research input handle", "Nem nyitható meg privát natív kutatási bemeneti leíró");
            Add("Cannot size the native research handle list", "A natív kutatás leíró-listája nem méretezhető");
            Add("Cannot initialize the native research handle list", "A natív kutatás leíró-listája nem inicializálható");
            Add("Cannot restrict the handles inherited by native research", "A natív kutatás által örökölt leírók nem korlátozhatók");
            Add("Cannot start the verified native research executable", "Az ellenőrzött natív kutatási futtatható fájl nem indítható");
            Add("Cannot wait for the native research process", "A natív kutatási folyamat befejezése nem várható meg");
            Add(" (Windows error ", " (Windows-hiba ");
            Add("Cannot create a native research diagnostic pipe", "Natív kutatási diagnosztikai cső nem hozható létre");
            Add("Cannot protect a native research diagnostic reader", "Natív kutatási diagnosztikai olvasó nem védhető");
            Add("Cannot inspect a native research diagnostic pipe", "Natív kutatási diagnosztikai cső nem vizsgálható");
            Add("Cannot read a native research diagnostic pipe", "Natív kutatási diagnosztikai cső nem olvasható");

            // remaining messages
            Add("Scenario ID must start with a letter or digit and use only letters, digits, dot, underscore or hyphen.", "A forgatókönyv azonosítója betűvel vagy számjeggyel kezdődjön, és csak betűt, számjegyet, pontot, alsóvonást vagy kötőjelet tartalmazzon.");
            Add("Use tab-separated columns beginning with day and temperature.", "Tabulátorral tagolt oszlopokat használjon, a nap és a hőmérséklet oszloppal kezdve.");
            Add("The yield profiles need a /yield block and /hourly_weather_file.", "A termésprofilokhoz /yield blokk és /hourly_weather_file kell.");
            Add("Amplitude and phase day require seasonal forcing.", "Az amplitúdó és a fázisnap szezonális hajtóerőt igényel.");
            Add("Weather rows and CSV paths require weather_file mode.", "Az időjárási sorokhoz és CSV-útvonalakhoz weather_file mód kell.");
            Add("Daily temperatures cannot be combined with seasonal or weather forcing.", "A napi hőmérsékletek nem kombinálhatók szezonális vagy időjárási hajtóerővel.");
            Add("Mapped override pages must name a source from src and its physical page, such as source-id:p7.", "A leképezett felülírások oldalainak meg kell nevezniük a forrást az src-ből és annak fizikai oldalát, például source-id:p7.");
            Add("Event ID must start with an ASCII letter or digit and use only letters, digits, dot, underscore or hyphen.", "Az esemény azonosítója ASCII betűvel vagy számjeggyel kezdődjön, és csak betűt, számjegyet, pontot, alsóvonást vagy kötőjelet tartalmazzon.");
            Add("Checkpoint continuation supports optical depths up to ", "Az ellenőrzőpont folytatása legfeljebb ekkora optikai mélységet támogat: ");
            Add("Choose a continuation target DAT from ", "Válasszon folytatási cél-DAT-ot ettől: ");
            Add("The preset does not match the selected controlled case and depth.", "Az előbeállítás nem egyezik a kiválasztott kontrollált esettel és mélységgel.");
            Add("Checkpoint continuation requires ", "Az ellenőrzőpont folytatásához szükséges: ");
            Add(" bytes of available staging space.", " bájt szabad átmeneti tárhely.");
            Add("The native bundle does not match the requested research scenario and committed DAT.", "A natív csomag nem egyezik a kért kutatási forgatókönyvvel és a rögzített DAT-tal.");
            Add("There is no prepared research job to commit.", "Nincs rögzíthető előkészített kutatási feladat.");
            Add("The prepared research job contains unexpected files.", "Az előkészített kutatási feladat váratlan fájlokat tartalmaz.");
            Add("Enter a target DAT from 0 through ", "Adjon meg cél-DAT-ot 0-tól eddig: ");
            Add("The scenario requires the matching Twiggy Red v1 profile and parameter set.", "A forgatókönyvhöz az illeszkedő Twiggy Red v1 profil és paraméterkészlet kell.");
            Add("The scenario requires initial conditions, provenance and an array of forcing days.", "A forgatókönyvhöz kezdeti feltételek, eredet és hajtóerő-napok tömbje kell.");
            Add("Choose a target DAT between 0 and ", "Válasszon cél-DAT-ot 0 és eközött: ");
            Add("The scenario subdivision depth must be an integer from 0 through 8.", "A forgatókönyv felosztási mélysége 0 és 8 közötti egész szám legyen.");
            Add("A controlled scenario requires its case ID, 80 forcing days, and optical depth 1, 4 or 5.", "A kontrollált forgatókönyvhöz az eset azonosítója, 80 hajtóerő-nap és 1, 4 vagy 5 optikai mélység kell.");
            Add("W4_FULL_PLANT_CONTRACT.md named transplant and reference optics", "W4_FULL_PLANT_CONTRACT.md szerinti megnevezett ültetés és referencia-optika");
            Add("Native research requires absolute executable and working directory paths.", "A natív kutatáshoz abszolút futtatható-fájl és munkakönyvtár útvonal kell.");
        }
    }
}
