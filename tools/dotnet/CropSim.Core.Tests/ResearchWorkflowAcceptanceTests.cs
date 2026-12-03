using System.Security.Cryptography;
using CropSim.Core;
using Newtonsoft.Json.Linq;

static class ResearchWorkflowAcceptanceTests
{
    const string FixturesVariable = "CROPSIM_RESEARCH_WORKFLOW_FIXTURES";
    const string ContinuationReceipt = "cropsim-research-continuation-receipt-1";
    static readonly string Root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../.."));

    internal static void Register(Action<string, Action> check)
    {
        string catalog = Path.Combine(Root, "examples", "research", "controlled-catalog");
        check("workflow opens all 36 frozen managed catalog entries by case and depth", () =>
        {
            var manifest = ResearchControlledCatalog.Open(catalog);
            Assert(manifest.Entries.Count() == 36, "Wrong number of catalog entries.");
            foreach (string treatment in new[] { "REF", "SHA", "LOD" })
            foreach (int demand in new[] { 0, 1 })
            foreach (int source in new[] { 0, 1 })
            foreach (int depth in new[] { 1, 4, 5 })
            {
                string caseId = $"CTRLPLANT-{treatment}-D{demand}S{source}";
                var preset = manifest.OpenPreset(caseId, depth);
                Assert(preset.ReadInitial().SubdivisionDepth == depth, $"Wrong depth for {caseId}.");
                Assert(preset.ReadDay(1).Intervals[0].Beams[0].NormalPar == (treatment == "SHA" ? 115.0 : 230.0),
                    $"Wrong treatment forcing for {caseId}.");
                Assert(preset.ReadDay(28).Events.Count() == (treatment == "LOD" ? 1 : 0),
                    $"Wrong intervention for {caseId}.");
            }
        });
        check("workflow stops digest verification after cancellation during streaming", () =>
        {
            using var cancellation = new CancellationTokenSource();
            using var input = new CancelDuringDigest(cancellation);
            Throws<OperationCanceledException>(() => ResearchCheckpoint.BoundedDigest(input, input.Length,
                cancellation.Token));
            Assert(input.Position > 0 && input.Position < input.Length, "The digest finished after its cancellation.");
        });
        if (OperatingSystem.IsWindows())
        {
            check("workflow queries Windows staging space for existing and future folders", () => WithFiles(output =>
            {
                string existing = Path.Combine(output, "Kutatási eredmények");
                Directory.CreateDirectory(Path.Combine(existing, "research", "native-runs"));
                string future = Path.Combine(output, "Jövőbeli eredmények", "nested output");
                Assert(ResearchExecution.AvailableStagingBytes(existing) is long known && known >= 0,
                    "Windows reported an unknown byte count for an existing staging directory.");
                Assert(ResearchExecution.AvailableStagingBytes(future) is long inherited && inherited >= 0,
                    "Windows failed to query the nearest existing directory for future staging.");
                Assert(!Directory.Exists(Path.Combine(output, "Jövőbeli eredmények")),
                    "A free-space query created staging directories.");
            }));
            check("workflow returns unknown Windows staging space for invalid paths", () => WithFiles(output =>
            {
                string file = Path.Combine(output, "file instead of folder");
                File.WriteAllText(file, "keep");
                foreach (string invalid in new[] { null, "", " ", "invalid\0name", file, Path.Combine(file, "child") })
                    Assert(ResearchExecution.AvailableStagingBytes(invalid) == null,
                        "A missing, invalid or file-backed directory did not return unknown.");
                Assert(File.ReadAllText(file) == "keep", "A free-space check altered the existing file.");
                string stagingParent = Path.Combine(output, "research");
                Directory.CreateDirectory(stagingParent);
                string blockedStaging = Path.Combine(stagingParent, "native-runs");
                File.WriteAllText(blockedStaging, "keep staging obstruction");
                Assert(ResearchExecution.AvailableStagingBytes(output) == null
                    && File.ReadAllText(blockedStaging) == "keep staging obstruction",
                    "A file blocking the configured staging directory was treated as available.");
            }));
        }

        string fixtures = Environment.GetEnvironmentVariable(FixturesVariable);
        if (string.IsNullOrWhiteSpace(fixtures))
            return;
        fixtures = Path.GetFullPath(fixtures);
        string runtime = Path.Combine(fixtures, "runtime");
        string plant = Path.Combine(fixtures, "plant");

        check("workflow runs an exact saved beam edit and reproduces the transplant", () => WithFiles(output =>
        {
            string source = Path.Combine(plant, "scenario.json");
            string sourceSha = Sha(source);
            var draft = ResearchScenarioDraft.NewWholePlant(source);
            var intervals = draft.ReadDay(1).Intervals.ToArray();
            var beams = intervals[0].Beams.ToArray();
            Assert(beams[0].NormalPar == 230.0, "Original beam input is not the independent 230 control.");
            beams[0] = new ResearchDraftBeam(beams[0].X, beams[0].Y, beams[0].Z, 143.5);
            intervals[0] = new ResearchDraftInterval(intervals[0].StartHour, intervals[0].EndHour, beams);
            draft.ApplyForcing(1, 1, null, intervals);
            var saved = draft.SaveAs(Path.Combine(output, "drafts"), "Edited beam");
            var reopened = ResearchScenarioDraft.Open(saved.ScenarioPath);
            Assert(reopened.ReadDay(1).Intervals[0].Beams[0].NormalPar == 143.5, "The saved beam did not reopen.");
            Assert(reopened.ReadDay(2).Intervals[0].Beams[0].NormalPar == 230.0, "The edit changed the next day.");
            const string pointer = "/days/0/intervals/0/beams/0/normal_par_umol_photons_m2_s";
            var provenance = reopened.ProvenanceAt(pointer);
            Assert(provenance.Confidence == "D" && !string.IsNullOrWhiteSpace(provenance.Units)
                && provenance.Description.Contains("Changed from 230 to 143.5."),
                "The changed beam lost its values, design provenance or units.");
            Assert(File.Exists(saved.LineagePath) && saved.Sha256 == Sha(saved.ScenarioPath),
                "The saved draft lost its lineage or input identity.");
            var lineage = Json(saved.LineagePath);
            Assert((string)lineage["source_sha256"] == sourceSha && (string)lineage["draft_sha256"] == saved.Sha256,
                "The lineage does not bind source and saved draft digests.");
            string savedSha = saved.Sha256;
            using var job = ResearchExecution.Prepare(runtime, saved.ScenarioPath, 1, output, CancellationToken.None,
                savedSha);
            string result = job.Commit(CancellationToken.None);
            string committed = Path.GetDirectoryName(result);
            Assert(HasPublicationMarker(committed), "The fresh result did not have an empty publication marker.");
            var receipt = Json(Path.Combine(committed, "receipt.json"));
            Assert((string)receipt["format"] == "cropsim-research-execution-receipt-1", "Fresh receipt format changed.");
            Assert((string)receipt["scenario_sha256"] == savedSha
                && Sha(Path.Combine(committed, "scenario.json")) == savedSha && Sha(source) == sourceSha,
                "A saved, staged or original input digest differs.");
            var unedited = ResearchRunImporter.Load(Path.Combine(plant, "day2.csrun"));
            Assert(job.Run.Days[0].StateHash == unedited.Days[0].StateHash, "Editing a DAT 1 beam changed the transplant.");
            Assert(job.Run.Days[1].StateHash != unedited.Days[1].StateHash, "The beam change did not affect DAT 1.");
            string prior = Sha(result);
            File.AppendAllText(saved.ScenarioPath, "\n");
            Throws<InvalidDataException>(() => ResearchExecution.Prepare(runtime, saved.ScenarioPath, 1, output,
                CancellationToken.None, savedSha));
            Assert(JobEntries(output).Length == 1 && Sha(result) == prior,
                "A replaced saved snapshot changed prior committed output or left a staged job.");
        }));

        check("workflow invalidates management eligibility only when the committed prefix differs", () =>
        {
            var original = ResearchRunImporter.Load(Path.Combine(plant, "day2.csrun"));
            var other = ResearchRunImporter.Load(Path.Combine(fixtures, "controlled", "day2.csrun"));
            var draft = ResearchScenarioDraft.NewWholePlant(Path.Combine(plant, "scenario.json"));
            Assert(draft.MatchesCommittedPrefix(original, 2), "The matching DAT 1 close was not recognized.");
            Assert(!draft.MatchesCommittedPrefix(other, 2), "A controlled run supplied a whole-plant prefix.");
            Assert(!draft.MatchesCommittedPrefix(original, 4), "A future previous close was fabricated.");
            draft.ApplyForcing(2, 2, 22.0, null);
            Assert(draft.MatchesCommittedPrefix(original, 2), "DAT 2 forcing invalidated its unchanged previous close.");
            draft.ApplyForcing(1, 1, 22.0, null);
            Assert(!draft.MatchesCommittedPrefix(original, 2), "An earlier change left stale eligibility active.");
        });

        check("workflow displays ordered native management exports and keeps earlier output after rejection", () =>
            WithFiles(output =>
            {
                string directory = Path.Combine(fixtures, "management");
                string input = Path.Combine(directory, "eligible.json");
                using var job = ResearchExecution.Prepare(runtime, input, 1, output, CancellationToken.None);
                string committed = job.Commit(CancellationToken.None);
                string prior = Sha(committed);
                var day = job.Run.Days[1];
                var pruned = day.Events.Where(entry => entry.Kind == "prune_leaf").ToArray();
                Assert(pruned.Select(entry => entry.OrganId).SequenceEqual(new[] { 7, 6 }),
                    "The native management order changed.");
                foreach (var removal in pruned)
                {
                    var organ = day.Organs.Single(entry => entry.Id == removal.OrganId);
                    Assert(!organ.Attached && organ.RemovalDay == 1 && organ.ExportedStructuralDmMg == 25.2
                        && removal.ExportedStructuralDmMg == 25.2, "Native tombstone or export mass changed.");
                }
                Assert(Math.Abs(day.Flux.ExportedStructuralDmMg - 50.4) < 1e-10, "Wrong daily management export.");
                string invalid = Path.Combine(directory, "ineligible.json");
                string invalidSha = Sha(invalid);
                var rejected = Throws<IOException>(() => ResearchExecution.Prepare(runtime, invalid, 1, output,
                    CancellationToken.None));
                Assert(rejected.Message.Contains("removal target 7"), "Missing the native event failure diagnostic.");
                Assert(Sha(committed) == prior && Sha(invalid) == invalidSha, "A failed event changed earlier files.");
                Assert(JobEntries(output).Length == 1, "The refused job retained staging files.");
            }));

        foreach (string family in new[] { "plant", "controlled" })
        {
            check($"workflow continues real {family} raw and gzip sources with exact direct DAT 3 parity", () =>
                WithFiles(output => VerifyContinuation(runtime, Path.Combine(fixtures, family), output)));
        }
        check("workflow continues when only checkpoint object member order has changed", () => WithFiles(output =>
        {
            foreach (string family in new[] { "plant", "controlled" })
            {
                string directory = Path.Combine(fixtures, family);
                string input = Path.Combine(output, family + " reordered parent.csrun");
                File.WriteAllText(input, Reorder(Json(Path.Combine(directory, "day2.csrun"))).ToString());
                string reorderedSha = Sha(input);
                Assert(reorderedSha != Sha(Path.Combine(directory, "day2.csrun")), "The reorder fixture is byte identical.");
                var checkpoint = ResearchRunImporter.Load(input);
                using var job = ResearchExecution.PrepareContinuation(runtime, input, checkpoint, 3, output,
                    CancellationToken.None);
                string result = job.Commit(CancellationToken.None);
                Assert(Sha(result) == Sha(Path.Combine(directory, "day3.csrun")), "Member ordering changed native replay.");
                Assert(Sha(Path.Combine(Path.GetDirectoryName(result), "checkpoint.csrun")) == reorderedSha,
                    "The checkpoint archive lost the imported member ordering.");
            }
        }));

        check("workflow refuses prepared input, bundle and receipt mutations before publication", () => WithFiles(output =>
        {
            string clean = Path.Combine(plant, "day2.csrun");
            string sourceSha = Sha(clean);
            var checkpoint = ResearchRunImporter.Load(clean);
            using var accepted = ResearchExecution.PrepareContinuation(runtime, clean, checkpoint, 3, output,
                CancellationToken.None);
            string earlier = accepted.Commit(CancellationToken.None);
            string earlierSha = Sha(earlier);
            foreach (string name in new[] { "checkpoint.csrun", "run.csrun", "receipt.json" })
            {
                using var prepared = ResearchExecution.PrepareContinuation(runtime, clean, checkpoint, 3, output,
                    CancellationToken.None);
                string staged = JobEntries(output).Single(path => path.EndsWith(".pending", StringComparison.Ordinal));
                File.AppendAllText(Path.Combine(staged, name), "\n");
                Throws<InvalidDataException>(() => prepared.Commit(CancellationToken.None));
                Assert(Sha(earlier) == earlierSha && Sha(clean) == sourceSha, "The changed job affected prior custody.");
            }
            Assert(JobEntries(output).Length == 1, "A changed prepared job left pending files or was published.");
        }));

        check("workflow locks verified publication files and cancels before creating the final marker", () => WithFiles(output =>
        {
            string clean = Path.Combine(plant, "day2.csrun");
            string sourceSha = Sha(clean);
            var checkpoint = ResearchRunImporter.Load(clean);
            using (var job = ResearchExecution.PrepareContinuation(runtime, clean, checkpoint, 3, output,
                CancellationToken.None))
            {
                job.VerifyForCommit(CancellationToken.None);
                string provisional = JobEntries(output).Single();
                Assert(!HasPublicationMarker(provisional), "Verification exposed a result before commit.");
                foreach (string name in new[] { "checkpoint.csrun", "run.csrun", "receipt.json" })
                {
                    string path = Path.Combine(provisional, name);
                    Throws<IOException>(() => File.AppendAllText(path, " "));
                    Throws<IOException>(() => File.Move(path, path + ".replacement"));
                }
                using var cancellation = new CancellationTokenSource();
                cancellation.Cancel();
                Throws<OperationCanceledException>(() => job.Commit(cancellation.Token));
                Assert(!HasPublicationMarker(provisional), "A cancelled operation published a marker.");
            }
            Assert(!JobEntries(output).Any() && Sha(clean) == sourceSha, "A cancelled verified job affected source custody.");
        }));

        check("workflow rejects changed source, invalid targets, unexpected build and native replay tampering", () =>
            WithFiles(output =>
            {
                string clean = Path.Combine(plant, "day2.csrun");
                var checkpoint = ResearchRunImporter.Load(clean);
                string loaded = Path.Combine(output, "loaded checkpoint.csrun");
                File.Copy(clean, loaded);
                File.AppendAllText(loaded, "\n");
                Throws<InvalidDataException>(() => ResearchExecution.PrepareContinuation(runtime, loaded, checkpoint,
                    3, output, CancellationToken.None));
                foreach (int target in new[] { -1, 1, 2, 81 })
                {
                    Throws<ArgumentException>(() => ResearchExecution.PrepareContinuation(runtime, clean, checkpoint,
                        target, output, CancellationToken.None));
                }
                string wrongBuild = Path.Combine(plant, "day2-unsupported-build.csrun");
                var wrong = ResearchRunImporter.Load(wrongBuild);
                Throws<InvalidDataException>(() => ResearchExecution.PrepareContinuation(runtime, wrongBuild, wrong,
                    3, output, CancellationToken.None));
                string changedFeature = Path.Combine(output, "foreign native features.csrun");
                var foreign = Json(clean);
                foreign["implementation"]["build"]["features"]["embree"] = false;
                File.WriteAllText(changedFeature, foreign.ToString());
                var declared = ResearchRunImporter.Load(changedFeature);
                Throws<InvalidDataException>(() => ResearchExecution.PrepareContinuation(runtime, changedFeature, declared,
                    3, output, CancellationToken.None));
                string tampered = Path.Combine(plant, "day2-hidden-tamper.csrun");
                var display = ResearchRunImporter.Load(tampered);
                Assert(display.Days.Select(day => day.StateHash).SequenceEqual(checkpoint.Days.Select(day => day.StateHash)),
                    "The adversarial input must leave displayed hashes intact.");
                var invalidReplay = Throws<IOException>(() => ResearchExecution.PrepareContinuation(runtime, tampered,
                    display, 3, output, CancellationToken.None));
                Assert(invalidReplay.Message.Contains("/days: stored record differs from canonical W4 plant replay"),
                    "The invalid input did not fail native replay of the hidden optical records.");
                Throws<InvalidDataException>(() =>
                    ResearchRunImporter.Load(Path.Combine(plant, "day2-unsupported-format.csrun")));
                Throws<InvalidDataException>(() =>
                    ResearchRunImporter.Load(Path.Combine(plant, "day2-tampered-trailer.csrun.gz")));
                Throws<InvalidDataException>(() =>
                    ResearchRunImporter.Load(Path.Combine(plant, "oversize-stored.csrun.gz")));
                Assert(!JobEntries(output).Any(), "An invalid continuation retained staged files.");
            }));

        check("workflow refuses targets past a short native forcing horizon", () => WithFiles(output =>
        {
            string input = Path.Combine(output, "two scheduled days.json");
            var scenario = Json(Path.Combine(plant, "scenario.json"));
            scenario["days"] = new JArray(scenario["days"].Take(2));
            File.WriteAllText(input, scenario.ToString());
            using var seed = ResearchExecution.Prepare(runtime, input, 1, output, CancellationToken.None);
            string source = seed.Commit(CancellationToken.None);
            string sourceSha = Sha(source);
            Assert(seed.Run.Metadata.ForcingHorizon == 2, "Fixture has the wrong native forcing horizon.");
            Throws<ArgumentException>(() => ResearchExecution.PrepareContinuation(runtime, source, seed.Run,
                3, output, CancellationToken.None));
            Assert(JobEntries(output).Length == 1 && Sha(source) == sourceSha, "A horizon rejection affected its source.");
        }));

        check("workflow keeps display admission separate from decoded continuation bounds", () => WithFiles(output =>
        {
            string source = Path.Combine(plant, "oversize-decoded.csrun.gz");
            var loaded = ResearchRunImporter.Load(source);
            Assert(loaded.Metadata.CommittedDay == 2 && loaded.PayloadBytes == 536870913L,
                "The decoded oversize fixture did not open for display at the expected length.");
            var rejected = Throws<InvalidDataException>(() => ResearchExecution.PrepareContinuation(runtime, source,
                loaded, 3, output, CancellationToken.None));
            Assert(rejected.Message.Contains("continuation", StringComparison.OrdinalIgnoreCase)
                && !JobEntries(output).Any(), "The decoded limit was not enforced before creating a job.");
        }));
    }

    static void VerifyContinuation(string runtime, string sourceDirectory, string output)
    {
        string direct = Path.Combine(sourceDirectory, "day3.csrun");
        string directSha = Sha(direct);
        string sourcePayloadSha = Sha(Path.Combine(sourceDirectory, "day2.csrun"));
        foreach (string suffix in new[] { "", ".gz" })
        {
            string source = Path.Combine(sourceDirectory, "day2.csrun" + suffix);
            string sourceSha = Sha(source);
            var checkpoint = ResearchRunImporter.Load(source);
            using var job = ResearchExecution.PrepareContinuation(runtime, source, checkpoint, 3, output,
                CancellationToken.None);
            using var cancellation = new CancellationTokenSource();
            cancellation.Cancel();
            Throws<OperationCanceledException>(() => job.Commit(cancellation.Token));
            int priorCount = JobEntries(output).Count(HasPublicationMarker);
            string result = job.Commit(CancellationToken.None);
            Assert(JobEntries(output).Length == priorCount + 1 && Sha(result) == directSha,
                "Continuation differs byte for byte from the direct run or left a staged directory.");
            Assert(job.Run.Days.Take(3).Select(day => day.StateHash)
                .SequenceEqual(checkpoint.Days.Select(day => day.StateHash)), "Checkpoint prefix hash changed.");
            string directory = Path.GetDirectoryName(result);
            Assert(HasPublicationMarker(directory), "The continued result has no empty publication marker.");
            string archived = Path.Combine(directory, "checkpoint.csrun" + suffix);
            Assert(Sha(archived) == sourceSha && Sha(source) == sourceSha, "The source checkpoint bytes differ.");
            var receipt = Json(Path.Combine(directory, "receipt.json"));
            Assert((string)receipt["format"] == ContinuationReceipt && (int)receipt["source_dat"] == 2
                && (int)receipt["requested_dat"] == 3 && (string)receipt["checkpoint_sha256"] == sourceSha
                && (string)receipt["checkpoint_payload_sha256"] == sourcePayloadSha
                && (string)receipt["bundle_sha256"] == directSha
                && (string)receipt["declared_case_sha256"] == checkpoint.Metadata.CaseSha256,
                "The continuation receipt does not identify its exact operands.");
        }
        using (var pending = ResearchExecution.PrepareContinuation(runtime, Path.Combine(sourceDirectory, "day2.csrun"),
            ResearchRunImporter.Load(Path.Combine(sourceDirectory, "day2.csrun")), 3, output, CancellationToken.None))
        {
            using var cancellation = new CancellationTokenSource();
            cancellation.Cancel();
            Throws<OperationCanceledException>(() => pending.Commit(cancellation.Token));
        }
        Assert(JobEntries(output).Length == 2, "A cancelled prepared job affected the prior publications.");
    }

    static string[] JobEntries(string output)
    {
        string directory = Path.Combine(output, "research", "native-runs");
        return Directory.Exists(directory) ? Directory.GetFileSystemEntries(directory) : Array.Empty<string>();
    }

    static bool HasPublicationMarker(string directory)
    {
        var marker = new FileInfo(Path.Combine(directory, "COMMITTED"));
        return marker.Exists && marker.Length == 0;
    }

    static string Sha(string path)
    {
        using var file = File.OpenRead(path);
        return Convert.ToHexString(SHA256.HashData(file)).ToLowerInvariant();
    }

    static JObject Json(string path) => JObject.Parse(File.ReadAllText(path));

    static JToken Reorder(JToken token)
    {
        return token switch
        {
            JObject obj => new JObject(obj.Properties().Reverse().Select(prop =>
                new JProperty(prop.Name, Reorder(prop.Value)))),
            JArray array => new JArray(array.Select(Reorder)),
            _ => token.DeepClone(),
        };
    }

    sealed class CancelDuringDigest : MemoryStream
    {
        readonly CancellationTokenSource _cancellation;
        int _reads;

        internal CancelDuringDigest(CancellationTokenSource cancellation) : base(new byte[512 * 1024])
        {
            _cancellation = cancellation;
        }

        public override int Read(byte[] buffer, int offset, int count)
        {
            if (++_reads == 2) _cancellation.Cancel();
            return base.Read(buffer, offset, count);
        }
    }

    static void WithFiles(Action<string> run)
    {
        string directory = Path.Combine(Path.GetTempPath(), "cropsim workflow ő " + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try { run(directory); }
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
        if (!condition)
            throw new Exception(message);
    }
}
