using System.Security.Cryptography;
using System.Text;
using CropSim.Core;
using Newtonsoft.Json.Linq;

static class ResearchExecutionTests
{
    static readonly string Repository = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../.."));

    internal static void Register(Action<string, Action> check)
    {
        check("research execution requires an explicit bounded target DAT", () =>
        {
            Assert(ResearchExecution.ReadRequestedDay("0") == 0, "missing transplant target");
            Assert(ResearchExecution.ReadRequestedDay(" 80 ") == 80, "missing final target");
            foreach (string invalid in new[] { "", "-1", "+1", "1.0", "81", "99999999999" })
                Throws<ArgumentException>(() => ResearchExecution.ReadRequestedDay(invalid));
        });
        check("research execution stages exact JSON and compares all forcing and provenance", () => WithFiles(directory =>
        {
            string source = Path.Combine(directory, "scenario with spaces.json");
            byte[] input = File.ReadAllBytes(Example("w4_plant_v1.json"));
            File.WriteAllBytes(source, input);
            string staged = Path.Combine(directory, "staged.json");
            var scenario = ResearchExecutionScenario.Stage(source, staged, 1, CancellationToken.None);
            Assert(File.ReadAllBytes(staged).SequenceEqual(input), "staged bytes differ");
            Assert(scenario.InputSha256 == Sha(input) && scenario.Horizon == 80 && scenario.Depth == 1, "incorrect input receipt");
            var reordered = JObject.Parse(File.ReadAllText(staged));
            var days = (JArray)reordered["days"];
            ((JObject)days[0]).Property("mean_temperature_c").Remove();
            ((JObject)days[0]).AddFirst(new JProperty("mean_temperature_c", 21));
            scenario.CheckEmbeddedScenario(reordered, CancellationToken.None);
            days[0]["intervals"][0]["beams"][0]["normal_par_umol_photons_m2_s"] = 230.00001;
            Throws<InvalidDataException>(() => scenario.CheckEmbeddedScenario(reordered, CancellationToken.None));
            reordered = JObject.Parse(File.ReadAllText(staged));
            reordered["provenance"]["/parameter_set"]["description"] = "changed";
            Throws<InvalidDataException>(() => scenario.CheckEmbeddedScenario(reordered, CancellationToken.None));
        }));
        check("research execution rejects other families, invalid envelopes and targets beyond forcing", () => WithFiles(directory =>
        {
            string source = Path.Combine(directory, "scenario.json");
            string staged = Path.Combine(directory, "staged.json");
            var root = JObject.Parse(File.ReadAllText(Example("w4_plant_v1.json")));
            root["format"] = "cropsim-w4-plant-run-1";
            File.WriteAllText(source, root.ToString());
            Throws<InvalidDataException>(() => ResearchExecutionScenario.Stage(source, staged, 1, CancellationToken.None));
            File.Delete(staged);
            root["format"] = ResearchExecutionScenario.PlantFormat;
            root["days"] = new JArray(root["days"][0]);
            File.WriteAllText(source, root.ToString());
            Throws<ArgumentException>(() => ResearchExecutionScenario.Stage(source, staged, 2, CancellationToken.None));
            File.Delete(staged);
            File.WriteAllText(source, """{"format":"cropsim-w4-plant-scenario-1", "format":"cropsim-w4-controlled-scenario-1"}""");
            Throws<InvalidDataException>(() => ResearchExecutionScenario.Stage(source, staged, 0, CancellationToken.None));
        }));
        check("research execution rejects the wrong runtime and removes only its pending job", () => WithFiles(directory =>
        {
            string runtime = Path.Combine(directory, "runtime");
            Directory.CreateDirectory(runtime);
            File.WriteAllText(Path.Combine(runtime, ResearchExecutionRuntime.ExecutableName), "wrong executable");
            string jobRoot = Path.Combine(directory, "research", "native-runs");
            string previous = Path.Combine(jobRoot, "keep.csrun");
            Directory.CreateDirectory(jobRoot);
            File.WriteAllText(previous, "previous run");
            var failure = Throws<InvalidDataException>(() => ResearchExecution.Prepare(runtime, Example("w4_plant_v1.json"),
                0, directory, CancellationToken.None));
            Assert(failure.Message.Contains("SHA-256 mismatch", StringComparison.Ordinal), "missing pin diagnostics");
            Assert(Directory.GetFileSystemEntries(jobRoot).SequenceEqual(new[] { previous }), "a failed job changed saved output");
            using var cancellation = new CancellationTokenSource();
            cancellation.Cancel();
            Throws<OperationCanceledException>(() => ResearchExecution.Prepare(runtime, Example("w4_plant_v1.json"),
                0, directory, cancellation.Token));
            Assert(File.ReadAllText(previous) == "previous run", "cancellation changed saved output");
        }));
        check("research CLI arguments use only owned relative files and an explicit DAT", () =>
        {
            string root = Path.Combine(Path.GetTempPath(), "fixture é with spaces");
            var args = ResearchExecution.CreateStartInfo(root, root, 0);
            Assert(args.FileName == Path.Combine(root, "cropsim.exe"), "unexpected executable");
            Assert(args.Arguments == "run scenario.json --days 0 --hash-every-day --out run.csrun", "unexpected command");
            Assert(args.WorkingDirectory == root && args.CreateNoWindow && !args.UseShellExecute
                && args.RedirectStandardOutput && args.RedirectStandardError, "incorrect process isolation");
        });
        string runtimeDir = Environment.GetEnvironmentVariable(ResearchExecutionRuntime.EditorDirectoryVariable);
        if (!string.IsNullOrEmpty(runtimeDir))
            check("verified plant and controlled native research publish complete bounded outputs", () => WithFiles(directory =>
            {
                string plant = Example("w4_plant_v1.json");
                using var first = ResearchExecution.Prepare(runtimeDir, plant, 0, directory, CancellationToken.None);
                VerifyPublication(first, plant, 0, ResearchRunImporter.PlantFormat);
                string controlled = Path.Combine(directory, "controlled depth1.json");
                var testScenario = JObject.Parse(File.ReadAllText(Example("w4_controlled_v1.json")));
                testScenario["initial"]["subdivision_depth"] = 1;
                File.WriteAllText(controlled, testScenario.ToString(), new UTF8Encoding(false));
                using var second = ResearchExecution.Prepare(runtimeDir, controlled, 1, directory, CancellationToken.None);
                VerifyPublication(second, controlled, 1, ResearchRunImporter.ControlledFormat);
            }));
    }

    static void VerifyPublication(ResearchExecution job, string source, int dat, string format)
    {
        Assert(job.Run.Metadata.CommittedDay == dat && job.Run.Metadata.Format == format
            && job.Run.Days.Count == dat + 1, "unexpected committed run");
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        Throws<OperationCanceledException>(() => job.Commit(cancellation.Token));
        string bundle = job.Commit(CancellationToken.None);
        string directory = Path.GetDirectoryName(bundle);
        Assert(File.Exists(bundle) && !Directory.Exists(directory + ".pending"), "result publication incomplete");
        var receipt = JObject.Parse(File.ReadAllText(Path.Combine(directory, "receipt.json")));
        string inputSha = Sha(File.ReadAllBytes(source));
        Assert(Sha(File.ReadAllBytes(Path.Combine(directory, "scenario.json"))) == inputSha
            && (string)receipt["scenario_sha256"] == inputSha && job.ScenarioSha256 == inputSha, "incorrect scenario digest");
        Assert((string)receipt["bundle_sha256"] == Sha(File.ReadAllBytes(bundle)), "incorrect bundle digest");
        Throws<InvalidOperationException>(() => job.Commit(CancellationToken.None));
    }

    static string Example(string name) => Path.Combine(Repository, "examples", "research", name);
    static string Sha(byte[] input) => Convert.ToHexString(SHA256.HashData(input)).ToLowerInvariant();

    static void WithFiles(Action<string> test)
    {
        string directory = Path.Combine(Path.GetTempPath(), "cropsim execution ő " + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try { test(directory); }
        finally { Directory.Delete(directory, recursive: true); }
    }

    static void Assert(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
    }

    static T Throws<T>(Action action) where T : Exception
    {
        try { action(); }
        catch (T error) { return error; }
        throw new Exception("Expected " + typeof(T).Name);
    }
}
