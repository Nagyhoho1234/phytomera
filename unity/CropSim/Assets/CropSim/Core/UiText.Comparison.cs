namespace CropSim.Core
{
    public static partial class UiText
    {
        // Comparison panel (left sidebar) and the organ inspector.
        static void Comparison()
        {
            Add("Compare runs A and B", "A és B futtatás összehasonlítása");
            Add("Selected run", "Kiválasztott futtatás");
            Add("Align by", "Igazítás");
            Add("Aligned metric", "Igazított mutató");
            Add("Aligned day", "Igazított nap");
            Add("A green   B amber   B − A blue", "A zöld   B borostyán   B − A kék");
            Add("Observation seed", "Megfigyelési véletlenmag");
            Add("Draft input differences", "A tervezet bemeneti eltérései");
            Add("The selected run owns the editor, inspection and individual exports below.", "A kiválasztott futtatáshoz tartozik az alábbi szerkesztő, a vizsgálat és az egyedi exportok.");
            Add("Play / pause aligned days", "Igazított napok lejátszása / szünet");
            Add("Next aligned day", "Következő igazított nap");
            Add("Comparison drafts and observation", "Összehasonlítási tervezetek és megfigyelés");
            Add("Exploratory contrast [D]", "Feltáró kontraszt [D]");
            Add("Ripe-fruit management", "Érett termés kezelése");
            Add("Apply a paired contrast from draft A. A supplies crop, model and the paired biological seed.", "Páros kontraszt alkalmazása az A tervezetből. Az A adja a növényt, a modellt és a páros biológiai véletlenmagot.");
            Add("Apply paired contrast", "Páros kontraszt alkalmazása");
            Add("Use A's biological seed in B", "Az A biológiai véletlenmagjának használata a B-ben");
            Add("Inspect draft input differences", "A tervezet bemeneti eltéréseinek vizsgálata");
            Add("Inspect committed input differences", "A rögzített bemenetek eltéréseinek vizsgálata");
            Add("Optional uint64 for the selected run's TLS randomness. Blank uses the legacy biological-seed fallback.", "Opcionális uint64 a kiválasztott futtatás TLS-véletlenségéhez. Üresen a régi biológiai véletlenmag szolgál tartalékként.");
            Add("Paired files", "Páros fájlok");
            Add("Paired manifest path", "Páros jegyzék elérési útja");
            Add("Save both runs and paired manifest", "Mindkét futtatás és a páros jegyzék mentése");
            Add("Load paired comparison", "Páros összehasonlítás betöltése");
            Add("Export paired DOCX and aligned TSV", "Páros DOCX és igazított TSV exportálása");
            Add("Run a draft or load a bundle to start playback.", "Futtasson egy tervezetet vagy töltsön be egy csomagot a lejátszáshoz.");
            Add("A radiation ", "Az A sugárzás ");
            Add("inactive in this profile", "inaktív ebben a profilban");
            AddExact("active", "aktív");
            Add(" · B radiation ", " · a B sugárzás ");
            Add("Draft requests, scenario fields and native parameters are shown. The comparison manifest retains complete inputs after a run.", "A tervezet kérései, a forgatókönyv mezői és a natív paraméterek láthatók. A páros jegyzék futtatás után megőrzi a teljes bemenetet.");
            Add("Committed native input differences", "A rögzített natív bemenetek eltérései");
            Add("No differences found.", "Nincs eltérés.");
            Add(" · seed ", " · véletlenmag ");
            Add("day unavailable", "nap nem érhető el");
            AddExact("day ", "nap ");
            Add("A day ", "A nap ");
            Add("B day ", "B nap ");
            AddExact("unavailable", "nem érhető el");
            AddExact("Unavailable", "Nem érhető el");
        }

        static void Organs()
        {
            Add("All types", "Minden típus");
            Add("Load a stored run to inspect its organs.", "Töltsön be egy tárolt futtatást a szervek vizsgálatához.");
            Add("Select an organ to inspect its stored traits.", "Válasszon egy szervet a tárolt jellemzők megtekintéséhez.");
            Add("Organ inspector", "Szervvizsgáló");
            Add("Find ID or type", "Azonosító vagy típus keresése");
            Add("Show all organs", "Minden szerv mutatása");
            Add("Clear selection", "Kijelölés törlése");
            Add("Stored run", "Tárolt futtatás");
            Add(" children of ", " gyermek: ");
            Add(" matching organs", " illeszkedő szerv");
            Add(" is not born yet · birth day ", " még nem született meg · születési nap ");
            Add(" is unavailable in this stored day.", " nem érhető el ebben a tárolt napban.");
            Add("Mesh/TLS class unknown", "Háló/TLS osztály ismeretlen");
            Add("Mesh/TLS class ", "Háló/TLS osztály ");
            Add("No botanical parent in the stored graph", "Nincs botanikai szülő a tárolt gráfban");
            Add("Parent unknown", "Szülő ismeretlen");
            Add("Parent ", "Szülő ");
            Add("Show children (", "Gyermekek mutatása (");
            Add("Stored organ history", "A szerv tárolt története");
            Add("Stored simulation traits", "Tárolt szimulációs jellemzők");
            Add("Birth day ", "Születési nap ");
            Add("Developmental age ", "Fejlődési kor ");
            Add("reference days at 20 °C", "referencianap 20 °C-on");
            Add("Senescent tint [D] · still attached", "Öregedési árnyalat [D] · még a növényen van");
            Add("Lamina area ", "Levéllemez területe ");
            Add("Expansion ", "Kiterjedés ");
            Add("Fresh mass ", "Friss tömeg ");
            Add("g fresh", "g friss");
            Add("Dry mass ", "Száraz tömeg ");
            Add("Maturity ", "Érettség ");
            Add("Start ", "Kezdet ");
            Add(" · end ", " · vég ");
            Add("Stored radius ", "Tárolt sugár ");
            Add("potential width ", "potenciális szélesség ");
            Add("stored width ", "tárolt szélesség ");
            Add("Synthetic scan estimates use sampled returns.", "A szintetikus letapogatás becslései mintavételezett visszaverődéseket használnak.");
            Add("Rendered shape details [D] share this organ ID.", "A megjelenített alak részletei [D] ugyanazt a szervazonosítót használják.");
            Add("Parameter evidence unavailable for this organ.", "Ehhez a szervhez nem érhető el paraméter-bizonyíték.");
            Add("Run parameter evidence", "A futtatás paraméter-bizonyítékai");
            Add("Stored day events", "A tárolt nap eseményei");
            Add("Mapped [M]", "Leképezett [M]");
            Add("Located [L]", "Lokalizált [L]");
            Add("Estimate [E]", "Becslés [E]");
            Add("Design [D]", "Tervezési döntés [D]");
            Add("Unknown [?]", "Ismeretlen [?]");
            Add(" · citation unavailable", " · hivatkozás nem érhető el");
            Add("No stop reason recorded", "Nincs rögzített leállási ok");
            Add("Stop reason · ", "Leállási ok · ");
            Add("No events recorded for this day.", "Ehhez a naphoz nincs rögzített esemény.");
            Add("Management · ", "Kezelés · ");
            Add(" and ", " és ");
            Add(" more", " további");
            Add("Affected ", "Érintett ");
            AddExact("Attached", "A növényen");
            Add("Removed and harvested", "Eltávolítva és leszedve");
            AddExact("Removed", "Eltávolítva");
            AddExact("Harvested", "Leszedve");
            Add("Status unknown", "Állapot ismeretlen");
            AddExact("unknown", "ismeretlen");
        }
    }
}
