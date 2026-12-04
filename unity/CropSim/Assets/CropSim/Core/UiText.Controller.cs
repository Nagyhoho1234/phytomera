namespace CropSim.Core
{
    public static partial class UiText
    {
        // Left sidebar, status lines and errors raised by the controller; comparison model errors.
        static void Controller()
        {
            Add("Simulated plant", "Szimulált növény");
            Add("Ready. Choose crop, parameter set and model profile.", "Kész. Válasszon növényt, paraméterkészletet és modellprofilt.");
            Add("Scanner selftest produced no plant returns.", "A letapogató önteszt nem adott növényről visszaverődést.");
            Add("Selftest did not create a complete daily run.", "Az önteszt nem hozott létre teljes napi futtatást.");
            Add("Supply a value for ", "Adjon meg értéket ehhez: ");
            Add("This pair cannot be compared in Research.", "Ez a pár nem hasonlítható össze a Kutatásban.");
            Add("Research DAT must be a nonnegative integer.", "A kutatási DAT nemnegatív egész szám legyen.");
            Add("Comparison alignment must be chronological or emergence.", "Az összehasonlítás igazítása időrendi vagy kelés szerinti lehet.");
            Add("Comparison scan for run ", "Összehasonlító letapogatás a futtatáshoz: ");
            Add(" produced no plant returns.", " nem adott növényről visszaverődést.");
            Add("Running…", "Fut…");
            Add("Ready.", "Kész.");
            Add("Cancel run ", "A(z) ");
            Add(" job", " futtatás megszakítása");
            Add("Cancel active job", "Az aktív feladat megszakítása");
            Add("Fit plant in view", "Növény beillesztése a nézetbe");
            Add("Right-drag to orbit; mouse wheel to zoom.", "Jobb gombbal húzva forgatás; egérgörgővel nagyítás.");
            Add("Same as the W4 research (Twiggy Red) model profile in the top bar.", "Megegyezik a felső sáv W4 kutatási (Twiggy Red) modellprofiljával.");
            Add("Open Research runs", "Kutatási futtatások megnyitása");
            Add("Parameters and evidence", "Paraméterek és bizonyítékok");
            Add("Save standalone run bundle", "Önálló futtatáscsomag mentése");
            Add("Standalone run bundle saved.", "Az önálló futtatáscsomag mentve.");
            Add("Continue bundle to endpoint", "A csomag folytatása a végpontig");
            Add("Load run bundle", "Futtatáscsomag betöltése");
            Add("Geometry and organ records saved.", "A geometria és a szervrekordok mentve.");
            Add("Export current geometry and organs", "A jelenlegi geometria és szervek exportálása");
            Add("Scan current day (soil occludes)", "A jelenlegi nap letapogatása (a talaj takar)");
            Add("Scan see-through soil (FICTION)", "Letapogatás átlátszó talajjal (KITALÁLT)");
            Add("Point cloud view", "Ponthalmaz-nézet");
            Add("Cloud colour", "A felhő színezése");
            AddExact("Intensity", "Intenzitás");
            AddExact("Height", "Magasság");
            AddExact("ReturnNumber", "Visszaverődés sorszáma");
            AddExact("Label", "Címke");
            AddExact("Day", "Nap");
            Add("Video saved.", "Videó mentve.");
            Add("Capture failed; see log.", "A rögzítés nem sikerült; lásd a naplót.");
            Add("Both runs need a committed emergence day.", "Mindkét futtatáshoz rögzített kelési nap kell.");
            Add("Baseline [D]", "Alap [D]");
            Add("Wait for the active job before resolving drafts.", "Várja meg az aktív feladat végét a tervezetek feloldása előtt.");
            Add("Simulating ", "Szimuláció: ");
            Add("Completed ", "Befejezve: ");
            Add("Template hash ", "Sablon lenyomata ");
            Add(" Full source records are in provenance.json.", " A teljes forrásrekordok a provenance.json fájlban vannak.");
            Add("Reading ", "Beolvasás: ");
            Add(". Configured earliest harvest ", ". Beállított legkorábbi szüret ");
            Add(". Actual first harvest ", ". Tényleges első szüret ");
            Add("unreached", "nem érte el");
            Add("Run ", "Futtatás ");
            Add(" cancelled before publication.", " megszakítva a közzététel előtt.");
            Add("Wait for the active job before saving.", "Várja meg az aktív feladat végét mentés előtt.");
            Add("Complete both runs before saving a paired comparison.", "Páros összehasonlítás mentése előtt fejezze be mindkét futtatást.");
            Add("Paired manifest and two native bundles saved.", "A páros jegyzék és a két natív csomag mentve.");
            Add("Wait for the active job before exporting.", "Várja meg az aktív feladat végét exportálás előtt.");
            Add("Paired report, daily table and native provenance saved.", "A páros jelentés, a napi táblázat és a natív eredet mentve.");
            Add("Wait for the active job before reading committed inputs.", "Várja meg az aktív feladat végét a rögzített bemenetek olvasása előtt.");
            Add("Both runs need committed native inputs.", "Mindkét futtatáshoz rögzített natív bemenet kell.");
            Add("The paired manifest requests emergence alignment without both emergence days.", "A páros jegyzék kelés szerinti igazítást kér, de nincs mindkét kelési nap.");
            Add("Loaded both committed runs.", "Mindkét rögzített futtatás betöltve.");
            Add("Native inputs changed since playback was recorded. Run the draft again before selecting targets.", "A natív bemenetek a lejátszás rögzítése óta megváltoztak. Célok kiválasztása előtt futtassa újra a tervezetet.");
            Add("\nheight ", "\nmagasság ");
            Add(" m · leaf area ", " m · levélfelület ");
            Add("Scheduled management applied", "Ütemezett kezelés alkalmazva");
            Add("Comparison plant B", "B összehasonlító növény");
            Add("Scanning day ", "Letapogatás, nap: ");
            Add("The native scanner did not acknowledge the independent observation seed.", "A natív letapogató nem fogadta el a független megfigyelési véletlenmagot.");
            Add(" simulated TLS returns (", " szimulált TLS-visszaverődés (");
            Add(" plant) at day ", " növény) a következő napon: ");
            Add("; see-through soil FICTION.", "; átlátszó talaj (KITALÁLT).");
            Add("; soil occludes underground organs.", "; a talaj takarja a föld alatti szerveket.");
            Add("crop calendar origin", "a növényi naptár kezdete");
            Add(" · seed ", " · véletlenmag ");
            Add("\nDay 0 · ", "\n0. nap · ");
            Add(" forcing · ", " hajtóerő · ");
            Add(" endpoint · safety day ", " végpont · biztonsági nap ");
            Add("\nScenario v2 · ", "\nv2 forgatókönyv · ");
            Add(" scheduled management events", " ütemezett kezelési esemény");
            Add("Report and table saved in ", "A jelentés és a táblázat mentve ide: ");
            Add("The packaged research example is missing.", "A csomagolt kutatási példa hiányzik.");
            Add("Run a scenario first.", "Először futtasson egy forgatókönyvet.");
            Add("Table copied.", "Táblázat a vágólapra másolva.");
            Add("Lesson '", "A(z) '");
            Add("' did not produce both runs.", "' lecke nem hozta létre mindkét futtatást.");
            Add("Lesson run is too short.", "A leckefuttatás túl rövid.");
            Add("Lesson panel was not shown.", "A leckepanel nem jelent meg.");
            Add("The lesson camera path did not move.", "A lecke kamerapályája nem mozdult.");
            Add("Lesson video capture failed; see the log.", "A leckevideó rögzítése nem sikerült; lásd a naplót.");
            Add("Hardware GPU required for screenshots: ", "Képernyőképhez hardveres GPU szükséges: ");
            Add("Off-screen render request is unsupported.", "A képernyőn kívüli renderelés nem támogatott.");
            Add("GPU readback failed for ", "A GPU-visszaolvasás sikertelen: ");
            Add(" · LAI ", " · LAI ");
            Add("Run a scenario to start playback", "Futtasson egy forgatókönyvet a lejátszáshoz");

            // comparison model errors and export captions
            Add("Both runs need committed native provenance.", "Mindkét futtatáshoz rögzített natív eredet kell.");
            Add("Unsupported comparison manifest format.", "Nem támogatott összehasonlítási jegyzékformátum.");
            Add("Unsupported comparison alignment.", "Nem támogatott összehasonlítási igazítás.");
            Add("Both runs need a recorded emergence day.", "Mindkét futtatáshoz rögzített kelési nap kell.");
            Add("Both committed runs are required.", "Mindkét rögzített futtatás szükséges.");
            Add("The bundle for run ", "A csomag ehhez a futtatáshoz: ");
            Add(" does not match the paired manifest.", " nem egyezik a páros jegyzékkel.");
            Add("The requested horizon for run ", "A kért horizont ehhez a futtatáshoz: ");
            Add(" conflicts with its stored endpoint.", " ütközik a tárolt végponttal.");
            Add("Native results for run ", "A natív eredmények ehhez a futtatáshoz: ");
            Add("Missing run ", "Hiányzó futtatás: ");
            Add(" in the paired manifest.", " a páros jegyzékben.");
            Add("Invalid integer ", "Érvénytelen egész szám: ");
            Add("Expected an exact unsigned 64-bit seed in the paired manifest.", "A páros jegyzékben pontos, előjel nélküli 64 bites véletlenmag szükséges.");
            Add("The standalone native bundle has no run_spec object.", "Az önálló natív csomagban nincs run_spec objektum.");
            Add("Draft input differences", "A tervezet bemeneti eltérései");
        }
    }
}
