using CropSim.Core;
using Newtonsoft.Json.Linq;

static class ResearchFineAcceptanceTests
{
    internal static void Register(Action<string, Action> check)
    {
        string semantic = Environment.GetEnvironmentVariable("CROPSIM_W4_EXECUTION_SEMANTIC_FIXTURE");
        if (semantic != null)
            check("verified controlled producer output fails semantic check against changed same-case forcing",
                () => CheckSubmittedForcing(semantic));

        string archive = Environment.GetEnvironmentVariable("CROPSIM_W4_DEPTH4_LOD_FIXTURE");
        string raw = Environment.GetEnvironmentVariable("CROPSIM_W4_DEPTH4_RAW_FIXTURE");
        string output = Environment.GetEnvironmentVariable("CROPSIM_W4_DEPTH4_ACCEPTANCE_EXPORTS");
        if (archive == null || raw == null || output == null) return;

        check("W4 accepted depth-four raw and gzip trajectories export all committed rows", () =>
        {
            var storedRun = ResearchRunImporter.Load(archive);
            var rawRun = ResearchRunImporter.Load(raw);
            if (storedRun.Days.Count != 81 || rawRun.Days.Count != 81 ||
                storedRun.Metadata.PayloadSha256 != rawRun.Metadata.FileSha256 ||
                storedRun.Metadata.PayloadSha256 != rawRun.Metadata.PayloadSha256 ||
                storedRun.Metadata.FileSha256 == rawRun.Metadata.FileSha256)
                throw new InvalidDataException("Raw and gzip source/payload identity mismatch.");
            Export(Path.Combine(output, "gzip"), storedRun);
            Export(Path.Combine(output, "raw"), rawRun);
        });
    }

    static void CheckSubmittedForcing(string fixture)
    {
        var native = JObject.Parse(File.ReadAllText(fixture));
        var scenario = (JObject)native["scenario"];
        string temporary = Path.Combine(Path.GetTempPath(), "cropsim-acceptance-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temporary);
        try
        {
            string input = Path.Combine(temporary, "input.json");
            string exact = Path.Combine(temporary, "original-staged.json");
            string changed = Path.Combine(temporary, "changed-staged.json");
            File.WriteAllText(input, scenario.ToString());
            var staged = ResearchExecutionScenario.Stage(input, exact, 1, CancellationToken.None);
            var valid = ResearchRunImporter.Load(fixture, CancellationToken.None,
                embedded => staged.CheckEmbeddedScenario(embedded, CancellationToken.None));
            if (valid.Metadata.CaseId != (string)scenario["case_id"] || valid.Metadata.CommittedDay != 1)
                throw new InvalidDataException("Expected a complete verified depth-four DAT 1 prefix.");

            var beam = scenario["days"][0]["intervals"][0]["beams"][0];
            beam["normal_par_umol_photons_m2_s"] = (double)beam["normal_par_umol_photons_m2_s"] + 0.25;
            File.WriteAllText(input, scenario.ToString());
            var mismatch = ResearchExecutionScenario.Stage(input, changed, 1, CancellationToken.None);
            try
            {
                ResearchRunImporter.Load(fixture, CancellationToken.None,
                    embedded => mismatch.CheckEmbeddedScenario(embedded, CancellationToken.None));
            }
            catch (InvalidDataException error) when (error.Message.Contains("normal_par_umol_photons_m2_s"))
            {
                return;
            }
            throw new InvalidDataException("Changed forcing under the same case passed embedded validation.");
        }
        finally
        {
            File.Delete(Path.Combine(temporary, "input.json"));
            File.Delete(Path.Combine(temporary, "original-staged.json"));
            File.Delete(Path.Combine(temporary, "changed-staged.json"));
            Directory.Delete(temporary);
        }
    }

    static void Export(string output, ResearchRun run)
    {
        Directory.CreateDirectory(output);
        File.WriteAllText(Path.Combine(output, "daily.tsv"), ResearchRunExport.DailyTsv(run));
        foreach (ResearchDay day in run.Days)
            File.WriteAllText(Path.Combine(output, $"day-{day.Day:D2}.tsv"), ResearchRunExport.OrganTsv(run, day.Day));
    }
}
