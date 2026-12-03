using System.Globalization;
using CropSim.Core;
using DocumentFormat.OpenXml.Packaging;
using DocumentFormat.OpenXml.Validation;
using Newtonsoft.Json.Linq;

static class ComparisonTests
{
    static readonly string Output = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../../out/test-results/comparison-dotnet"));

    public static void Register(Action<string, Action> check)
    {
        check("paired alignment retains unequal endpoints, missing days and null metrics", Alignment);
        check("draft comparison preserves exact uint64 and structured input differences", InputDifferences);
        check("paired manifest relocates both bundle paths and verifies exact identity", Manifest);
        check("paired DOCX and TSV retain scope, provenance, units and equivalent loaded inputs", Report);
    }

    static void Alignment()
    {
        var a = Run(1, 2, Day(0, 0), Day(2, null), Day(4, 6));
        var b = Run(1, 1, Day(0, 1), Day(1, 2), Day(2, 0), Day(3, 5));
        var chronological = ComparisonModel.Align(a, b, ComparisonAlignment.Chronological);
        Assert(chronological.Count == 5 && chronological[1].A == null && chronological[4].B == null);
        Assert(chronological[0].Delta("dry_biomass_g") == 1 && chronological[2].Delta("dry_biomass_g") == null);
        Assert(chronological[2].B.Measurement("dry_biomass_g") == 0);
        var aligned = ComparisonModel.Align(a, b, ComparisonAlignment.Emergence);
        Assert(aligned[0].Day == -2 && aligned[0].B == null);
        var origin = aligned.Single(day => day.Day == 0);
        Assert(origin.A.Day == 2 && origin.B.Day == 1 && origin.Delta("dry_biomass_g") == null);
        b.EmergenceDay = null;
        Refuse<InvalidOperationException>(() => ComparisonModel.Align(a, b, ComparisonAlignment.Emergence));
        string tsv = ComparisonModel.AlignedTsv(a, b, ComparisonAlignment.Chronological);
        Assert(tsv.Contains("gDM") && tsv.Contains("B-A") && tsv.Contains("4\tavailable\t4\t"));
        Assert(tsv.Split('\n')[3].EndsWith("\t\t0\t"));
    }

    static void InputDifferences()
    {
        var a = JObject.Parse("""{"seed":18446744073709551615,"variants":{"roots":"S"},"management":{"events":[{"id":"top","day":40}]},"overrides":{"a/b":1}}""");
        var b = JObject.Parse("""{"seed":18446744073709551614,"variants":{"roots":"B"},"management":{"events":[{"id":"top","day":41}]},"overrides":{"a/b":2}}""");
        var differences = ComparisonModel.Differences(a, b);
        Assert(differences.Count == 4 && differences.Any(delta => delta.Path == "/variants/roots"));
        Assert(differences.Any(delta => delta.Path == "/overrides/a~1b"));
        Assert(differences.Single(delta => delta.Path == "/seed").A == ulong.MaxValue.ToString(CultureInfo.InvariantCulture));
        Assert(differences.Single(delta => delta.Path == "/management/events").B.Contains("\"day\":41"));
        Assert(ComparisonModel.MetricLabel("carbon_g") == "Cumulative assimilated dry matter (gDM, legacy S alias)");
    }

    static void Manifest()
    {
        var a = Run(ulong.MaxValue, 1, Day(0, null), Day(1, 2));
        var b = Run(0, 2, Day(0, 0), Day(1, 2), Day(2, 4));
        a.RequestedDay = 1;
        string original = Path.Combine(Output, "original"), moved = Path.Combine(Output, "moved");
        Directory.CreateDirectory(original); Directory.CreateDirectory(moved);
        string bundleA = Path.Combine(original, "a.json"), bundleB = Path.Combine(original, "b.json");
        File.WriteAllText(bundleA, """{"frames":[{"nested":{"run_spec":{"ignore":true}}}],"run_spec":{"seed":18446744073709551615,"environment":{"date":"2026-03-02T03:04:05Z"}}}""");
        File.WriteAllText(bundleB, """{"frames":[],"run_spec":{"seed":0}}""");
        string manifest = Path.Combine(original, "comparison.json");
        ComparisonManifest.Save(manifest, ComparisonAlignment.Emergence, bundleA, a, ulong.MaxValue, bundleB, b, null);
        foreach (string file in new[] { manifest, bundleA, bundleB }) File.Copy(file, Path.Combine(moved, Path.GetFileName(file)), true);
        string movedPath = Path.Combine(moved, "comparison.json");
        var loaded = ComparisonManifest.Load(movedPath);
        Assert(loaded.Alignment == ComparisonAlignment.Emergence && loaded.RequestedDay(ComparisonSlot.A) == 1);
        Assert(loaded.ObservationSeed(ComparisonSlot.A) == ulong.MaxValue && loaded.ObservationSeed(ComparisonSlot.B) == null);
        Assert(loaded.VerifyBundle(ComparisonSlot.A) == Path.Combine(moved, "a.json") && loaded.VerifyBundle(ComparisonSlot.B) == Path.Combine(moved, "b.json"));
        loaded.VerifyReport(ComparisonSlot.A, a);
        loaded.VerifyReport(ComparisonSlot.B, b);
        Refuse<FormatException>(() => loaded.VerifyReport(ComparisonSlot.A, b));
        var shortRequest = JObject.Parse(File.ReadAllText(manifest));
        shortRequest["runs"]["A"]["requested_day"] = 0;
        File.WriteAllText(movedPath, shortRequest.ToString());
        Refuse<FormatException>(() => ComparisonManifest.Load(movedPath).VerifyReport(ComparisonSlot.A, a));
        File.AppendAllText(Path.Combine(moved, "a.json"), " ");
        Refuse<FormatException>(() => loaded.VerifyBundle(ComparisonSlot.A));
        var corrupted = JObject.Parse(File.ReadAllText(movedPath));
        corrupted["runs"]["B"]["bundle"] = "../b.json";
        File.WriteAllText(movedPath, corrupted.ToString());
        Refuse<FormatException>(() => ComparisonManifest.Load(movedPath).VerifyBundle(ComparisonSlot.B));
        foreach (var (field, invalid) in new (string, JToken)[]
        {
            ("last_day", new JValue(1.0)), ("requested_day", new JValue("1")), ("emergence_day", new JValue(1.8)), ("terminal", new JValue(0))
        })
        {
            var badMetadata = JObject.Parse(File.ReadAllText(manifest));
            badMetadata["runs"]["A"][field] = invalid;
            File.WriteAllText(movedPath, badMetadata.ToString());
            Refuse<FormatException>(() => ComparisonManifest.Load(movedPath));
        }
    }

    static void Report()
    {
        var a = Run(ulong.MaxValue, null, Day(0, 0), Day(1, 3));
        var b = Run(ulong.MaxValue, null, Day(0, 0), Day(1, null), Day(2, 8));
        a.SubmittedInput = """{"seed":18446744073709551615,"template":"tomato.yaml"}""";
        b.SubmittedInput = null;
        b.Terminal = true;
        b.StopReason = "management_termination";
        string directory = Path.Combine(Output, "report");
        ComparisonReportWriter.Write(directory, a, b, ComparisonAlignment.Chronological);
        using var doc = WordprocessingDocument.Open(Path.Combine(directory, "comparison.docx"), false);
        var errors = new OpenXmlValidator(DocumentFormat.OpenXml.FileFormatVersions.Office2019).Validate(doc).ToList();
        Assert(errors.Count == 0, string.Join(" | ", errors.Select(e => e.Description)));
        string text = doc.MainDocumentPart.Document.InnerText;
        Assert(text.Contains("18446744073709551615") && text.Contains("gDM") && text.Contains("management termination"));
        Assert(text.Contains("provenance-A.json") && text.Contains("provenance-B.json"));
        Assert(!text.Contains("Scenario input differences"), "equivalent native inputs must not compare submitted against resolved");
        Assert(File.ReadAllText(Path.Combine(directory, "provenance-A.json")) == a.Provenance);
        Assert(File.ReadAllText(Path.Combine(directory, "comparison.tsv")).Contains("2\tunavailable"));
        a.CommittedInput = """{"environment":{"par_mj_m2_day":6}}""";
        b.CommittedInput = """{"environment":{"par_mj_m2_day":3}}""";
        b.SubmittedInput = """{"environment":{"par_mj_m2_day":1}}""";
        var par = ComparisonModel.ExecutedDifferences(a, b).Single();
        Assert(par.Path == "/prescribed_forcing_levels/par_mj_m2_day" && par.A == "6" && par.B == "3");
    }

    static RunReport Run(ulong seed, int? emergence, params DaySummary[] days) => new RunReport
    {
        Crop = "tomato", Variant = "S", Seed = seed, EmergenceDay = emergence, Days = days.ToList(),
        Provenance = """{"template_hash":[1,2],"resolved_inputs":{"model_profile":{"id":"reduced-dm","version":1},"paramset":"rx958"}}"""
    };

    static DaySummary Day(int day, double? dry)
    {
        var summary = new DaySummary { Day = day, Stage = "stage", StateHash = "hash-" + day };
        if (dry.HasValue) summary.Metrics["dry_biomass_g"] = dry.Value;
        return summary;
    }

    static void Assert(bool condition, string message = "assertion failed") { if (!condition) throw new InvalidOperationException(message); }
    static void Refuse<T>(Action action) where T : Exception
    {
        try { action(); } catch (T) { return; }
        throw new InvalidOperationException("Expected " + typeof(T).Name);
    }
}
