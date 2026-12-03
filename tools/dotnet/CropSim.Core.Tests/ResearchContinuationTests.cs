using System.IO.Compression;
using CropSim.Core;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

static class ResearchContinuationTests
{
    static readonly string Repository = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../.."));
    static readonly string Fixture = Path.Combine(Repository, "tests", "data", "single_plant", "research",
        "ctrlplant-ref-d1s1-dat1.csrun.gz");

    internal static void Register(Action<string, Action> check)
    {
        check("research disk space resolves existing and prospective Windows staging paths", () => WithFiles(directory =>
        {
            if (!OperatingSystem.IsWindows()) return;
            string existing = Path.Combine(directory, "existing \u0151 folder");
            Directory.CreateDirectory(existing);
            string prospective = Path.Combine(existing, "future", "native-runs");
            Assert(ResearchExecution.AvailableStagingBytes(existing) is long disk && disk >= 0,
                "the Windows query could not measure a Unicode directory");
            Assert(ResearchExecution.AvailableStagingBytes(prospective) is long nearest && nearest >= 0,
                "the Windows query could not measure a prospective directory");
            Assert(!Directory.Exists(prospective), "the free-space query created a staging directory");

            string file = Path.Combine(existing, "file");
            File.WriteAllText(file, "fixture");
            foreach (string invalid in new[] { null, " ", "invalid\0path", file, Path.Combine(file, "child") })
                Assert(ResearchExecution.AvailableStagingBytes(invalid) == null, "an invalid staging path returned a disk estimate");
        }));

        check("checkpoint stages exact gzip and raw inputs by magic and cleans its decode", () => WithFiles(directory =>
        {
            byte[] compressed = File.ReadAllBytes(Fixture);
            string disguised = Path.Combine(directory, "original.csrun");
            File.WriteAllBytes(disguised, compressed);
            var imported = ResearchRunImporter.Load(disguised);
            byte[] decoded;
            using (var staged = ResearchCheckpoint.Stage(disguised, directory, imported, CancellationToken.None))
            {
                Assert(staged.ArchiveName == ResearchCheckpoint.GzipName && staged.NativeName == ResearchCheckpoint.DecodedName,
                    "gzip did not use an archived and native-only input");
                Assert(File.ReadAllBytes(Path.Combine(directory, staged.ArchiveName)).SequenceEqual(compressed), "stored bytes changed");
                decoded = File.ReadAllBytes(staged.NativePath);
                Assert(ResearchExecutionRuntime.Digest(new MemoryStream(decoded)) == imported.Metadata.PayloadSha256, "decoded SHA changed");
            }
            Assert(!File.Exists(Path.Combine(directory, ResearchCheckpoint.DecodedName)), "temporary decode survived disposal");
            string rawPath = Path.Combine(directory, "local.csrun.gz");
            File.WriteAllBytes(rawPath, decoded);
            var raw = ResearchRunImporter.Load(rawPath);
            using var rawStage = ResearchCheckpoint.Stage(rawPath, directory, raw, CancellationToken.None);
            Assert(rawStage.NativeName == ResearchCheckpoint.RawName && rawStage.ArchiveName == ResearchCheckpoint.RawName,
                "raw input was not used in place");
            Assert(raw.Metadata.FileSha256 == imported.Metadata.PayloadSha256
                && File.ReadAllBytes(rawStage.NativePath).SequenceEqual(decoded), "raw/gzip payloads differ");
        }));

        check("checkpoint refuses changed source, invalid targets, trailer corruption and incompatible builds", () => WithFiles(directory =>
        {
            string path = Path.Combine(directory, "source.csrun.gz");
            byte[] compressed = File.ReadAllBytes(Fixture);
            File.WriteAllBytes(path, compressed);
            var checkpoint = ResearchRunImporter.Load(path);
            foreach (int target in new[] { -1, 0, 1, 81 })
                Throws<ArgumentException>(() => ResearchCheckpoint.ValidateRequest(checkpoint, target));
            ResearchCheckpoint.ValidateRequest(checkpoint, 2);
            ResearchCheckpoint.ValidateRequest(checkpoint, 80);
            JObject unknownBuild = ReadFixture();
            unknownBuild["implementation"]["build"]["features"]["embree"] = false;
            string changed = Path.Combine(directory, "changed.csrun");
            File.WriteAllText(changed, unknownBuild.ToString(Formatting.None));
            ResearchRun foreign = ResearchRunImporter.Load(changed);
            Throws<InvalidDataException>(() => ResearchCheckpoint.ValidateRequest(foreign, 2));
            compressed[^8] ^= 1;
            File.WriteAllBytes(path, compressed);
            var change = Throws<InvalidDataException>(() => ResearchExecution.PrepareContinuation(directory,
                path, checkpoint, 2, directory, CancellationToken.None));
            Assert(change.Message.Contains("changed after import"), "source race did not fail before native launch");
            Assert(!Directory.EnumerateFileSystemEntries(Path.Combine(directory, "research", "native-runs")).Any(),
                "changed source left a provisional job");
            Throws<InvalidDataException>(() => ResearchRunImporter.Load(path));
        }));

        check("checkpoint prefix covers reordered object fields and skipped optics", () => WithFiles(directory =>
        {
            var prefix = new ResearchCheckpointPrefix(1);
            ResearchRun original = ResearchRunImporter.Load(Fixture, CancellationToken.None, null, prefix);
            JObject reordered = (JObject)ReverseProperties(ReadFixture());
            string candidate = Path.Combine(directory, "reordered.csrun");
            File.WriteAllText(candidate, reordered.ToString(Formatting.None));
            prefix.VerifyNextRun();
            var result = ResearchRunImporter.Load(candidate, CancellationToken.None,
                scenario => ResearchExecutionScenario.Compare(original.EmbeddedScenario, scenario, CancellationToken.None, false), prefix);
            ResearchExecution.CheckContinuationResult(original, result, 1, CancellationToken.None);

            var opening = (JArray)reordered["days"][0]["opening_patches"];
            var patch = (JObject)opening[0];
            patch["active_area_m2"] = patch["active_area_m2"].Value<double>() + 0.00001;
            File.WriteAllText(candidate, reordered.ToString(Formatting.None));
            Assert(ResearchRunImporter.Load(candidate).Days.Count == 2, "display unexpectedly retained optical arrays");
            var change = Throws<InvalidDataException>(() => ResearchRunImporter.Load(candidate, CancellationToken.None, null, prefix));
            Assert(change.Message.Contains("daily record at DAT 1"), "the altered optical record was not bound to the prefix");
        }));

        check("checkpoint rejects resource envelopes without narrowing display admission", () => WithFiles(directory =>
        {
            JObject bundle = ReadFixture();
            var intervals = (JArray)bundle["scenario"]["days"][0]["intervals"];
            // The projections ignore interval contents on display, but full authoring/replay identity is bounded.
            var extra = new JObject { ["many_values"] = new JArray(Enumerable.Repeat<JToken>(new JValue(0), 110_000)) };
            intervals.Add(extra);
            string path = Path.Combine(directory, "large-forcing.csrun");
            File.WriteAllText(path, bundle.ToString(Formatting.None));
            var display = ResearchRunImporter.Load(path);
            Assert(display.Days.Count == 2 && display.EmbeddedScenario == null, "oversize forcing changed display admission");
            Assert(ResearchExecution.ContinuationIssue(display)?.Contains("retention budget") == true, "eligibility accepted unavailable forcing");
            var ordinary = ResearchRunImporter.Load(Fixture);
            var tooLarge = new ResearchRun(ordinary.Metadata, ordinary.Days.ToArray(), ordinary.EmbeddedScenario,
                ordinary.FileBytes, ResearchExecution.MaximumCheckpointDecodedBytes + 1, gzip: true);
            Assert(ResearchExecution.ContinuationIssue(tooLarge)?.Contains("byte limits") == true, "decoded replay bound was not applied");
        }));

        check("draft launch binds the staged scenario snapshot before opening the native pair", () => WithFiles(directory =>
        {
            string scenario = Path.Combine(Repository, "examples", "research", "w4_plant_v1.json");
            var failure = Throws<InvalidDataException>(() => ResearchExecution.Prepare(directory, scenario, 1, directory,
                CancellationToken.None, new string('0', 64)));
            Assert(failure.Message.Contains("saved scenario changed"), "stale draft ran or attempted to launch");
            Assert(!Directory.EnumerateFileSystemEntries(Path.Combine(directory, "research", "native-runs")).Any(),
                "stale draft left a provisional job");
        }));

        string fixtures = Environment.GetEnvironmentVariable("CROPSIM_W4_CONTINUATION_FIXTURES");
        if (!string.IsNullOrEmpty(fixtures))
        {
            foreach (string family in new[] { "plant", "controlled" })
                check("same-build " + family + " checkpoint matches direct run and publishes only sealed jobs", () => WithFiles(directory =>
                    CheckRealContinuation(fixtures, directory, family)));
        }
    }

    static void CheckRealContinuation(string fixtures, string directory, string family)
    {
        string runtime = Path.Combine(fixtures, "runtime");
        string input = Path.Combine(fixtures, family, "day2.csrun.gz");
        byte[] sourceBytes = File.ReadAllBytes(input);
        string root = Path.Combine(directory, "research", "native-runs");
        var source = ResearchRunImporter.Load(input);
        using (var tampered = ResearchExecution.PrepareContinuation(runtime, input, source, 3, directory, CancellationToken.None))
        {
            string pending = Directory.GetDirectories(root).Single();
            File.AppendAllText(Path.Combine(pending, "receipt.json"), "modified");
            Throws<InvalidDataException>(() => tampered.VerifyForCommit(CancellationToken.None));
            Assert(!Directory.GetFiles(root, ResearchExecution.CommitMarkerName, SearchOption.AllDirectories).Any(), "tampered job published");
        }
        Assert(!Directory.GetDirectories(root).Any(), "tampered job survived disposal");
        using (var cancelled = ResearchExecution.PrepareContinuation(runtime, input, source, 3, directory, CancellationToken.None))
        {
            cancelled.VerifyForCommit(CancellationToken.None);
            string provisional = Directory.GetDirectories(root).Single();
            Assert(!File.Exists(Path.Combine(provisional, ResearchExecution.CommitMarkerName)), "verification published the job early");
            if (OperatingSystem.IsWindows())
                Throws<IOException>(() => File.Move(Path.Combine(provisional, "run.csrun"), Path.Combine(provisional, "moved.csrun")));
            using var cancellation = new CancellationTokenSource();
            cancellation.Cancel();
            Throws<OperationCanceledException>(() => cancelled.Commit(cancellation.Token));
        }
        Assert(!Directory.GetDirectories(root).Any(), "cancelled final provisional job survived disposal");
        using var success = ResearchExecution.PrepareContinuation(runtime, input, source, 3, directory, CancellationToken.None);
        string bundle = success.Commit(CancellationToken.None);
        string job = Path.GetDirectoryName(bundle);
        Assert(File.Exists(Path.Combine(job, ResearchExecution.CommitMarkerName)), "committed marker was absent");
        Assert(File.ReadAllBytes(bundle).SequenceEqual(File.ReadAllBytes(Path.Combine(fixtures, family, "day3.csrun"))),
            "continuation did not match the direct output");
        Assert(File.ReadAllBytes(Path.Combine(job, ResearchCheckpoint.GzipName)).SequenceEqual(sourceBytes)
            && File.ReadAllBytes(input).SequenceEqual(sourceBytes) && !File.Exists(Path.Combine(job, ResearchCheckpoint.DecodedName)),
            "checkpoint archive, source, or decode lifetime changed");
        var receipt = JObject.Parse(File.ReadAllText(Path.Combine(job, "receipt.json")));
        Assert((string)receipt["format"] == "cropsim-research-continuation-receipt-1" && (int)receipt["source_dat"] == 2
            && (int)receipt["requested_dat"] == 3 && (string)receipt["checkpoint_sha256"] == source.Metadata.FileSha256
            && (string)receipt["checkpoint_payload_sha256"] == source.Metadata.PayloadSha256
            && (string)receipt["declared_case_sha256"] == source.Metadata.CaseSha256
            && (string)receipt["bundle_sha256"] == success.Run.Metadata.FileSha256, "wrong continuation receipt identities");
    }

    static JObject ReadFixture()
    {
        using var file = File.OpenRead(Fixture);
        using var gzip = new GZipStream(file, CompressionMode.Decompress);
        using var text = new StreamReader(gzip);
        using var json = new JsonTextReader(text) { DateParseHandling = DateParseHandling.None };
        return JObject.Load(json);
    }

    static JToken ReverseProperties(JToken token) => token switch
    {
        JObject obj => new JObject(obj.Properties().Reverse().Select(property => new JProperty(property.Name, ReverseProperties(property.Value)))),
        JArray items => new JArray(items.Select(ReverseProperties)),
        _ => token.DeepClone()
    };

    static void WithFiles(Action<string> test)
    {
        string directory = Path.Combine(Path.GetTempPath(), "cropsim-continuation-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try { test(directory); }
        finally { Directory.Delete(directory, recursive: true); }
    }

    static T Throws<T>(Action action) where T : Exception
    {
        try { action(); }
        catch (T error) { return error; }
        throw new Exception("Expected " + typeof(T).Name);
    }

    static void Assert(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
    }
}
