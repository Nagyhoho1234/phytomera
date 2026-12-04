using System.Globalization;
using CropSim.Core;
using DocumentFormat.OpenXml.Packaging;
using DocumentFormat.OpenXml.Validation;

int passed = 0;
void Check(string name, Action test) { try { test(); Console.WriteLine("PASS " + name); passed++; } catch (Exception e) { Console.Error.WriteLine("FAIL " + name + ": " + e); Environment.Exit(1); } }
void Assert(bool condition, string message = "assertion failed") { if (!condition) throw new Exception(message); }
void Throws<T>(Action action) where T : Exception { try { action(); } catch (T) { return; } throw new Exception("Expected " + typeof(T).Name); }
var first = new DaySummary { Day = 0, Stage = "seed", StateHash = "hash0", Metrics = new() { ["height_m"] = 0, ["leaf_count"] = 0 } };
var second = new DaySummary { Day = 7, Stage = "emergence", StateHash = "hash7", Metrics = new() { ["height_m"] = .02, ["leaf_count"] = 2 } };
var final = new DaySummary { Day = 96, Stage = "senescent", StateHash = "hash96", Metrics = new() { ["height_m"] = .5, ["tuber_count"] = 5 } };
Check("timeline starts empty", () => { var t = new Timeline(); Assert(t.Current == null && !t.Step()); Throws<InvalidOperationException>(() => t.SeekIndex(1)); });
Check("timeline preserves days and hashes", () => { var t = new Timeline(); t.Load(new[] { first, second, final }); t.SeekIndex(2); t.SeekIndex(0); Assert(t.Current.StateHash == "hash0" && t.Days[2].Day == 96); });
Check("timeline clamps and stops at crop endpoint", () => { var t = new Timeline(); t.Load(new[] { first, final }); t.Playing = true; Assert(t.Step()); Assert(!t.Playing && t.Current.Day == 96); Assert(!t.Step()); t.SeekIndex(-5); Assert(t.Current.Day == 0); });
Check("timeline rejects nonmonotone days atomically", () => { var t = new Timeline(); t.Load(new[] { first, final }); Throws<ArgumentException>(() => t.Load(new[] { final, first })); Assert(t.Days.Count == 2 && t.Current.Day == 0); });
Check("timeline rejects duplicates negative and null", () => { var t = new Timeline(); Throws<ArgumentException>(() => t.Load(new[] { first, first })); Throws<ArgumentException>(() => t.Load(new[] { new DaySummary { Day = -1 } })); Throws<ArgumentException>(() => t.Load(new DaySummary[] { null })); Throws<ArgumentNullException>(() => t.Load(null)); });
Check("statistics computes sample deviation", () => { var s = new SeriesStats(new[] { 1.0, 2.0, 3.0 }); Assert(s.Count == 3 && s.Mean == 2 && s.Min == 1 && s.Max == 3 && s.StandardDeviation == 1); });
Check("statistics empty singleton stable large offset", () => { Assert(new SeriesStats(Array.Empty<double>()).Mean == 0); Assert(new SeriesStats(new[] { 9.0 }).StandardDeviation == 0); Assert(Math.Abs(new SeriesStats(new[] { 1e12 + 1, 1e12 + 2, 1e12 + 3 }).StandardDeviation - 1) < 1e-8); });
Check("statistics rejects nonfinite", () => { Throws<ArgumentException>(() => new SeriesStats(new[] { double.NaN })); Throws<ArgumentException>(() => new SeriesStats(new[] { double.PositiveInfinity })); });
Check("TSV invariant decimal and missing values", () => { var prior = CultureInfo.CurrentCulture; try { CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("hu-HU"); var s = TableExport.Tsv(new[] { first, second, final }); Assert(s.Contains("0.02") && !s.Contains("0,02")); Assert(s.Split('\n').Length == 5 && s.Split('\n')[0].Contains("tuber_count")); } finally { CultureInfo.CurrentCulture = prior; } });
Check("TSV removes spreadsheet row delimiter injection", () => { var d = new DaySummary { Day = 0, Stage = "a\tb\nc\rd" }; string s = TableExport.Tsv(new[] { d }); Assert(s.Contains("a b c d")); });
Check("translations have matching coverage and accents", () => { foreach (string key in Labels.Keys) { Assert(Labels.Get(key, "en").Length > 0 && Labels.Get(key, "hu").Length > 0); } Assert(Labels.Get("lifecycle", "hu").Contains("Életciklus")); Throws<KeyNotFoundException>(() => Labels.Get("unknown", "en")); Throws<ArgumentException>(() => Labels.Get("day", "fr")); });
string output = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../../out/test-results/core-docx")); Directory.CreateDirectory(output);
foreach (string language in new[] { "en", "hu" })
{
    Check("DOCX " + language + " schema and lifecycle content", () => {
        string path = Path.Combine(output, "simulation_" + language + ".docx");
        var report = new RunReport { Crop = "potato – őű", Language = language, Lifecycle = "96 DAP; management and maturity are distinct", Provenance = "M: potato-024 physical page 5", Seed = 42, Days = new() { first, second, final } };
        ReportWriter.WriteDocx(path, report);
        using var doc = WordprocessingDocument.Open(path, false);
        var errors = new OpenXmlValidator(DocumentFormat.OpenXml.FileFormatVersions.Office2019).Validate(doc).ToList();
        Assert(errors.Count == 0, string.Join("; ", errors.Select(e => e.Description)));
        string text = doc.MainDocumentPart.Document.InnerText;
        Assert(text.Contains("őű") && text.Contains("96 DAP") && text.Contains("potato-024"));
        Assert(text.Contains(Labels.Get("evidence", language)));
    });
}
Check("DOCX rejects empty and unsupported language", () => { Throws<ArgumentException>(() => ReportWriter.WriteDocx(Path.Combine(output,"empty.docx"), new RunReport())); Throws<ArgumentException>(() => ReportWriter.WriteDocx(Path.Combine(output,"bad.docx"), new RunReport { Language = "xx", Days = new() { first } })); });
Check("yield model attribution follows the run model (EN and HU)", () => {
    var vanthoor = YieldProvenance.Parse("{\"yield_coupling\":{\"model\":\"Vanthoor 2011 tomato yield model (M02 Ch. 9)\"}}");
    var wofost = YieldProvenance.Parse("{\"yield_coupling\":{\"model\":\"WOFOST 7.2 (maize)\"}}");
    Assert(YieldView.Honesty(vanthoor, "en").Contains("Vanthoor") && !YieldView.Honesty(wofost, "en").Contains("Vanthoor"));
    Assert(YieldView.Honesty(wofost, "en").Contains("WOFOST 7.2") && YieldView.Honesty(wofost, "hu").Contains("WOFOST 7.2") && !YieldView.Honesty(wofost, "hu").Contains("Vanthoor"));
});
Check("yield profiles fit their crop only; unplaced note variants", () => {
    Assert(ScenarioModel.YieldProfileFitsCrop(ScenarioModel.YieldMaize, "maize") && !ScenarioModel.YieldProfileFitsCrop(ScenarioModel.YieldMaize, "tomato"));
    Assert(ScenarioModel.YieldProfileFitsCrop(ScenarioModel.YieldBotanical, "tomato") && !ScenarioModel.YieldProfileFitsCrop(ScenarioModel.YieldPotato, "tomato"));
    Assert(YieldView.LeafAreaNote(1.0, 0.1, "en", sourcedLeafSize: true).Contains("never enlarged"));
    Assert(YieldView.LeafAreaNote(0.03, 0.0, "en", preEmergence: true).Contains("not emerged"));
    Assert(YieldView.LeafAreaNote(0.03, 0.0, "hu", preEmergence: true).Contains("kelt ki"));
});
ScenarioTests.Register(Check);
OrganInspectionTests.Register(Check);
ComparisonTests.Register(Check);
ResearchRunTests.Register(Check);
ResearchGeometryTests.Register(Check);
ResearchExecutionTests.Register(Check);
ResearchFineAcceptanceTests.Register(Check);
ResearchScenarioDraftTests.Register(Check);
ResearchContinuationTests.Register(Check);
ResearchWorkflowAcceptanceTests.Register(Check);
Console.WriteLine($"All {passed} C# functional checks passed.");
