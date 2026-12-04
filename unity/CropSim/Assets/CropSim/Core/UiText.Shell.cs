namespace CropSim.Core
{
    public static partial class UiText
    {
        // Top bar, playback bar, lesson and yield panels, metric and alignment labels, shared captions.
        static void Shell()
        {
            Add("Calendar day from initialization", "Naptári nap az inicializálástól");
            Add("Days since emergence", "Kelés óta eltelt napok");
            Add("Calendar day", "Naptári nap");
            Add("Emergence alignment requires a committed emergence day in both runs.", "A kelés szerinti igazításhoz mindkét futtatásban rögzített kelési nap kell.");

            Add("Height (m)", "Magasság (m)");
            Add("Leaf area (m²)", "Levélfelület (m²)");
            Add("Fresh biomass (g)", "Friss biomassza (g)");
            Add("Dry biomass (gDM)", "Száraz biomassza (gDM)");
            Add("Cumulative assimilated dry matter (gDM, legacy S alias)", "Összes asszimilált szárazanyag (gDM, régi S-alias)");
            Add("Fresh harvest (g)", "Friss termés (g)");
            Add("Dry harvest (gDM)", "Száraz termés (gDM)");
            Add("Temperature (°C)", "Hőmérséklet (°C)");
            Add("Cumulative harvested yield (g fresh mass per plant)", "Összes leszedett termés (g friss tömeg növényenként)");
            Add("Cumulative harvested yield (kg fresh mass per m²)", "Összes leszedett termés (kg friss tömeg m²-enként)");
            Add("Cumulative harvested yield (g dry matter per plant)", "Összes leszedett termés (g szárazanyag növényenként)");
            Add("Cumulative harvested yield (g dry matter per m²)", "Összes leszedett termés (g szárazanyag m²-enként)");
            Add("Standing fruit (g dry matter per plant)", "A növényen lévő termés (g szárazanyag növényenként)");
            Add("Leaf area index of the yield model (m² m⁻²)", "A termésmodell levélfelület-indexe (m² m⁻²)");
            Add("Leaf area, yield model (m² per plant)", "Levélfelület, termésmodell (m² növényenként)");
            Add("Leaf area, displayed architecture (m² per plant)", "Levélfelület, megjelenített architektúra (m² növényenként)");
            Add("Leaf area, unplaced (m² per plant)", "Nem elhelyezett levélfelület (m² növényenként)");
            Add("Fruit on the plant", "Termés a növényen");
            Add("Harvest of the displayed fruit (g dry matter per plant)", "A megjelenített termés leszedése (g szárazanyag növényenként)");
            Add("Leaf count", "Levelek száma");
            Add("Organ count", "Szervek száma");
            Add(" dry matter (gDM)", " szárazanyag (gDM)");
            Add("(°C·day)", "(°C·nap)");
            Add("No committed run", "Nincs rögzített futtatás");
            Add("native endpoint", "a modell végpontja");
            Add("partial run requested through day ", "részleges futtatás a kért napig: ");
            Add("stored partial run", "tárolt részleges futtatás");
            Add("Day ", "Nap ");
        }
    }
}
