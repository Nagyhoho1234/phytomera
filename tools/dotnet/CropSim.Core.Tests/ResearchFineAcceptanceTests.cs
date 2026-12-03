using CropSim.Core;

static class ResearchFineAcceptanceTests
{
    internal static void Register(Action<string, Action> check)
    {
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

    static void Export(string output, ResearchRun run)
    {
        Directory.CreateDirectory(output);
        File.WriteAllText(Path.Combine(output, "daily.tsv"), ResearchRunExport.DailyTsv(run));
        foreach (ResearchDay day in run.Days)
            File.WriteAllText(Path.Combine(output, $"day-{day.Day:D2}.tsv"), ResearchRunExport.OrganTsv(run, day.Day));
    }
}
