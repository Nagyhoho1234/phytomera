using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    /// <summary>A validated native result in a private job directory, ready to publish as a unit.</summary>
    public sealed class ResearchExecution : IDisposable
    {
        const string ScenarioName = "scenario.json";
        const string BundleName = "run.csrun";
        const string ReceiptName = "receipt.json";
        public const string CommitMarkerName = "COMMITTED";
        readonly string _staging;
        readonly string _destination;
        bool _disposed;
        bool _committed;
        bool _atDestination;
        (string name, long maximum, string digest)[] _publication;
        List<FileStream> _publicationLocks;

        ResearchExecution(string staging, string destination)
        {
            _staging = staging;
            _destination = destination;
        }

        public ResearchRun Run { get; private set; }
        public string ScenarioSha256 { get; private set; }
        public static int MaximumInteractiveDay => ResearchExecutionScenario.MaximumDay;
        public static int MaximumCheckpointDepth => ResearchCheckpoint.MaximumDepth;
        public static long MaximumCheckpointStoredGzipBytes => ResearchCheckpoint.MaximumStoredGzipBytes;
        public static long MaximumCheckpointDecodedBytes => ResearchCheckpoint.MaximumDecodedBytes;

        public static int ReadRequestedDay(string text) => ResearchExecutionScenario.ReadRequestedDay(text);

        public static string ContinuationIssue(ResearchRun checkpoint) => ResearchCheckpoint.EligibilityIssue(checkpoint);
        public static int MaximumContinuationDay(ResearchRun checkpoint) => ResearchCheckpoint.MaximumTarget(checkpoint);
        public static long ContinuationScratchBytes(ResearchRun checkpoint) => ResearchCheckpoint.ScratchBytes(checkpoint);
        public static long? AvailableStagingBytes(string outputDirectory) => ResearchDiskSpace.AvailableStagingBytes(outputDirectory);

        /// <summary>Call on a worker thread. The caller must commit or dispose the returned job.</summary>
        public static ResearchExecution Prepare(string runtimeDirectory, string scenarioPath, int requestedDay,
            string outputDirectory, CancellationToken cancellationToken) =>
            Prepare(runtimeDirectory, scenarioPath, requestedDay, outputDirectory, cancellationToken, null);

        public static ResearchExecution Prepare(string runtimeDirectory, string scenarioPath, int requestedDay,
            string outputDirectory, CancellationToken cancellationToken, string expectedScenarioSha256)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (string.IsNullOrWhiteSpace(scenarioPath))
                throw new ArgumentException("Enter a local scenario JSON path.");
            string source = Path.GetFullPath(scenarioPath.Trim().Trim('"'));
            string runtime = RuntimePath(runtimeDirectory);
            var job = NewJob(outputDirectory);
            try
            {
                Directory.CreateDirectory(job._staging);
                string stagedInput = Path.Combine(job._staging, ScenarioName);
                string stagedBundle = Path.Combine(job._staging, BundleName);
                var scenario = ResearchExecutionScenario.Stage(source, stagedInput, requestedDay, cancellationToken);
                if (expectedScenarioSha256 != null && scenario.InputSha256 != expectedScenarioSha256)
                    throw new InvalidDataException("The saved scenario changed after selection. Reopen it before running.");
                job.ScenarioSha256 = scenario.InputSha256;
                using var inputLock = ResearchCheckpoint.OpenRead(stagedInput);
                if (ResearchCheckpoint.BoundedDigest(inputLock, ResearchExecutionScenario.MaximumBytes, cancellationToken) != scenario.InputSha256)
                    throw new InvalidDataException("The staged scenario changed before native execution.");
                string stderr = RunNative(runtime, job._staging, requestedDay, ScenarioName, cancellationToken);
                job.Run = ResearchRunImporter.Load(stagedBundle, cancellationToken,
                    actual => scenario.CheckEmbeddedScenario(actual, cancellationToken));
                CheckResult(job.Run, scenario, requestedDay);
                var receipt = new JObject
                {
                    ["format"] = "cropsim-research-execution-receipt-1",
                    ["scenario_sha256"] = scenario.InputSha256,
                    ["requested_dat"] = requestedDay,
                    ["bundle_sha256"] = job.Run.Metadata.FileSha256,
                    ["declared_case_sha256"] = job.Run.Metadata.CaseSha256,
                    ["tested_native_revision"] = ResearchExecutionRuntime.TestedRevision,
                    ["native_executable_sha256"] = ResearchExecutionRuntime.ExecutableSha256,
                    ["native_library_sha256"] = ResearchExecutionRuntime.LibrarySha256,
                    ["native_stderr_tail"] = stderr
                };
                job.Seal(receipt, ScenarioName, ResearchExecutionScenario.MaximumBytes, scenario.InputSha256);
                cancellationToken.ThrowIfCancellationRequested();
                return job;
            }
            catch
            {
                job.Dispose();
                throw;
            }
        }

        /// <summary>Replay an unchanged imported checkpoint to a later DAT and prepare the validated result for publication.</summary>
        public static ResearchExecution PrepareContinuation(string runtimeDirectory, string checkpointPath, ResearchRun checkpoint,
            int requestedDay, string outputDirectory, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            ResearchCheckpoint.ValidateRequest(checkpoint, requestedDay);
            if (string.IsNullOrWhiteSpace(checkpointPath)) throw new ArgumentException("Enter a local checkpoint path.");
            string source = Path.GetFullPath(checkpointPath.Trim().Trim('"'));
            string runtime = RuntimePath(runtimeDirectory);
            long requiredScratch = ResearchCheckpoint.ScratchBytes(checkpoint);
            if (AvailableStagingBytes(outputDirectory) is long free && free < requiredScratch)
                throw new IOException($"Checkpoint continuation requires {requiredScratch:N0} bytes of available staging space.");

            var job = NewJob(outputDirectory);
            try
            {
                Directory.CreateDirectory(job._staging);
                using var staged = ResearchCheckpoint.Stage(source, job._staging, checkpoint, cancellationToken);
                var previous = checkpoint.Metadata;
                var prefix = new ResearchCheckpointPrefix(previous.CommittedDay);
                var stagedRun = ResearchRunImporter.Load(staged.NativePath, cancellationToken, null, prefix);
                if (stagedRun.Metadata.FileSha256 != previous.PayloadSha256 || stagedRun.PayloadBytes != checkpoint.PayloadBytes)
                    throw new InvalidDataException("The staged checkpoint differs from the imported payload.");
                var expectedScenario = stagedRun.EmbeddedScenario;
                string stderr = RunNative(runtime, job._staging, requestedDay, staged.NativeName, cancellationToken);
                prefix.VerifyNextRun();
                job.Run = ResearchRunImporter.Load(Path.Combine(job._staging, BundleName), cancellationToken,
                    actual => ResearchExecutionScenario.Compare(expectedScenario, actual, cancellationToken, normalizeNumbers: false), prefix);
                CheckContinuationResult(checkpoint, job.Run, requestedDay, cancellationToken);
                var receipt = new JObject
                {
                    ["format"] = "cropsim-research-continuation-receipt-1",
                    ["checkpoint_file"] = staged.ArchiveName,
                    ["checkpoint_sha256"] = previous.FileSha256,
                    ["checkpoint_payload_sha256"] = previous.PayloadSha256,
                    ["checkpoint_bytes"] = checkpoint.FileBytes,
                    ["checkpoint_payload_bytes"] = checkpoint.PayloadBytes,
                    ["source_dat"] = previous.CommittedDay,
                    ["requested_dat"] = requestedDay,
                    ["committed_dat"] = job.Run.Metadata.CommittedDay,
                    ["forcing_horizon"] = previous.ForcingHorizon,
                    ["subdivision_depth"] = previous.SubdivisionDepth,
                    ["bundle_format"] = previous.Format,
                    ["bundle_sha256"] = job.Run.Metadata.FileSha256,
                    ["declared_case_id"] = previous.CaseId,
                    ["declared_case_sha256"] = previous.CaseSha256,
                    ["checkpoint_native_build"] = JObject.Parse(previous.BuildIdentity),
                    ["result_native_build"] = JObject.Parse(job.Run.Metadata.BuildIdentity),
                    ["tested_native_revision"] = ResearchExecutionRuntime.TestedRevision,
                    ["native_executable_sha256"] = ResearchExecutionRuntime.ExecutableSha256,
                    ["native_library_sha256"] = ResearchExecutionRuntime.LibrarySha256,
                    ["native_stderr_tail"] = stderr
                };
                job.Seal(receipt, staged.ArchiveName,
                    checkpoint.IsGzip ? ResearchCheckpoint.MaximumStoredGzipBytes : ResearchCheckpoint.MaximumDecodedBytes,
                    previous.FileSha256);
                cancellationToken.ThrowIfCancellationRequested();
                return job;
            }
            catch
            {
                job.Dispose();
                throw;
            }
        }

        static string RuntimePath(string directory)
        {
            if (string.IsNullOrWhiteSpace(directory))
                throw new InvalidOperationException("The verified native research runtime is unavailable.");
            return Path.GetFullPath(directory);
        }

        static ResearchExecution NewJob(string outputDirectory)
        {
            string destination = Path.Combine(RunDirectory(outputDirectory), Guid.NewGuid().ToString("N"));
            return new ResearchExecution(destination + ".pending", destination);
        }

        internal static string RunDirectory(string outputDirectory) =>
            Path.GetFullPath(Path.Combine(outputDirectory, "research", "native-runs"));

        static string RunNative(string runtime, string staging, int requestedDay, string inputName, CancellationToken token)
        {
            using var executable = ResearchExecutionRuntime.OpenVerified(runtime, ResearchExecutionRuntime.ExecutableName,
                ResearchExecutionRuntime.ExecutableSha256);
            using var library = ResearchExecutionRuntime.OpenVerified(runtime, ResearchExecutionRuntime.LibraryName,
                ResearchExecutionRuntime.LibrarySha256);
            var (exitCode, stdout, stderr) = ResearchExecutionProcess.Run(CreateStartInfo(runtime, staging, requestedDay, inputName), token);
            if (exitCode != 0)
            {
                string detail = string.IsNullOrWhiteSpace(stderr) ? stdout : stderr;
                throw new IOException("Native research exited with code " + exitCode
                    + (string.IsNullOrWhiteSpace(detail) ? "." : ". " + detail));
            }
            if (!File.Exists(Path.Combine(staging, BundleName)))
                throw new IOException("Native research finished without producing a committed bundle.");
            return stderr;
        }

        // Paths to the input and result are fixed filenames in the owned working directory.
        // This avoids interpreting any user-provided path as part of the CLI argument string.
        internal static ProcessStartInfo CreateStartInfo(string runtime, string workingDirectory, int requestedDay,
            string inputName = ScenarioName) =>
            new ProcessStartInfo(Path.Combine(runtime, ResearchExecutionRuntime.ExecutableName),
                "run " + inputName + " --days " + requestedDay.ToString(CultureInfo.InvariantCulture)
                + " --hash-every-day --out " + BundleName)
            {
                WorkingDirectory = workingDirectory,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8
            };

        internal static void CheckResult(ResearchRun run, ResearchExecutionScenario scenario, int requestedDay)
        {
            var metadata = run.Metadata;
            if (metadata.Format != scenario.OutputFormat || metadata.CommittedDay != requestedDay
                || metadata.ForcingHorizon != scenario.Horizon || metadata.SubdivisionDepth != scenario.Depth
                || metadata.CaseId != scenario.CaseId || metadata.LightMode != scenario.LightMode
                || string.IsNullOrEmpty(run.Days[requestedDay].StateHash))
                throw new InvalidDataException("The native bundle does not match the requested research scenario and committed DAT.");
            CheckBuild(JObject.Parse(metadata.BuildIdentity), metadata.Format == ResearchRunImporter.ControlledFormat);
        }

        internal static void CheckBuild(JObject build, bool? controlled = null)
        {
            var expected = new JObject
            {
                ["abi"] = "0.1",
                ["build_type"] = "Release",
                ["compiler"] = ResearchExecutionRuntime.Compiler,
                ["core_version"] = "0.1.0",
                ["cxx_standard"] = 202002L,
                ["features"] = new JObject { ["asan"] = false, ["embree"] = true, ["laszip"] = true, ["tracy"] = false },
                ["git_dirty"] = false,
                ["git_hash"] = ResearchExecutionRuntime.ReportedRevision,
                ["schemas"] = new JObject { ["crop_template"] = "0.3" },
                ["toolchain"] = "msvc"
            };
            if (controlled ?? build.ContainsKey("nlohmann_json_version")) expected["nlohmann_json_version"] = "3.12.0";
            if (!JToken.DeepEquals(build, expected))
                throw new InvalidDataException("The bundle declares an unexpected native research build.");
        }

        internal static void CheckContinuationResult(ResearchRun source, ResearchRun result, int requestedDay,
            CancellationToken token)
        {
            var expected = source.Metadata;
            var actual = result.Metadata;
            if (result.IsGzip || actual.Format != expected.Format || actual.CommittedDay != requestedDay
                || actual.ForcingHorizon != expected.ForcingHorizon || actual.SubdivisionDepth != expected.SubdivisionDepth
                || actual.LightMode != expected.LightMode || actual.ModelProfile != expected.ModelProfile
                || actual.ProfileVersion != expected.ProfileVersion || actual.ParameterSet != expected.ParameterSet
                || actual.CaseId != expected.CaseId || actual.CaseSha256 != expected.CaseSha256
                || actual.DemandRule != expected.DemandRule || actual.SourceRule != expected.SourceRule
                || !SameObject(actual.BuildIdentity, expected.BuildIdentity, token)
                || !SameObject(actual.HashPolicy, expected.HashPolicy, token)
                || actual.BaseRevision != expected.BaseRevision || actual.BaseFileSha256 != expected.BaseFileSha256
                || !SameObject(actual.ResolvedParameters, expected.ResolvedParameters, token)
                || !SameObject(actual.ResolvedSourceParameters, expected.ResolvedSourceParameters, token))
                throw new InvalidDataException("The native continuation changed the checkpoint identity or returned an unexpected DAT.");
            CheckBuild(JObject.Parse(actual.BuildIdentity), actual.Format == ResearchRunImporter.ControlledFormat);
            for (int day = 0; day <= requestedDay; ++day)
            {
                token.ThrowIfCancellationRequested();
                string resultHash = result.Days[day].StateHash;
                string sourceHash = day <= expected.CommittedDay ? source.Days[day].StateHash : null;
                if (string.IsNullOrEmpty(resultHash) || (sourceHash != null && sourceHash != resultHash))
                    throw new InvalidDataException("The native continuation has an unexpected state hash at DAT " + day + ".");
            }
        }

        static bool SameObject(string actual, string expected, CancellationToken token)
        {
            if (actual == expected) return true;
            if (actual == null || expected == null) return false;
            try { ResearchExecutionScenario.Compare(JObject.Parse(expected), JObject.Parse(actual), token, normalizeNumbers: false); }
            catch (InvalidDataException) { return false; }
            return true;
        }

        void Seal(JObject receipt, string inputName, long maximumInput, string inputDigest)
        {
            byte[] contents = Encoding.UTF8.GetBytes(receipt.ToString(Formatting.Indented));
            File.WriteAllBytes(Path.Combine(_staging, ReceiptName), contents);
            using var sha = SHA256.Create();
            _publication = new[]
            {
                (inputName, maximumInput, inputDigest),
                (BundleName, ResearchRunImporter.MaximumDecodedBytes, Run.Metadata.FileSha256),
                (ReceiptName, (long)contents.Length, ResearchJson.Hex(sha.ComputeHash(contents)))
            };
        }

        /// <summary>Verify the pending files on a worker and hold them read-only until commit or disposal.</summary>
        public void VerifyForCommit(CancellationToken cancellationToken)
        {
            if (_disposed || _committed || _publication == null) throw new InvalidOperationException("There is no prepared research job to commit.");
            cancellationToken.ThrowIfCancellationRequested();
            if (_publicationLocks != null) return;
            // Until the marker is created, the candidate at the destination is still provisional.
            // Open files by their final names so Windows locks prevent their replacement through commit.
            if (!_atDestination)
            {
                Directory.Move(_staging, _destination);
                _atDestination = true;
            }
            if (Directory.GetFileSystemEntries(_destination).Length != _publication.Length)
                throw new InvalidDataException("The prepared research job contains unexpected files.");
            var locks = new List<FileStream>(_publication.Length);
            try
            {
                foreach (var (name, maximum, digest) in _publication)
                {
                    var file = ResearchCheckpoint.OpenRead(Path.Combine(_destination, name));
                    locks.Add(file);
                    if (ResearchCheckpoint.BoundedDigest(file, maximum, cancellationToken) != digest)
                        throw new InvalidDataException("The prepared research file changed before publication: " + name + ".");
                }
                _publicationLocks = locks;
            }
            catch
            {
                foreach (var file in locks) file.Dispose();
                throw;
            }
        }

        void ReleasePublicationLocks()
        {
            if (_publicationLocks == null) return;
            foreach (var file in _publicationLocks) file.Dispose();
            _publicationLocks = null;
        }

        public string Commit(CancellationToken cancellationToken)
        {
            VerifyForCommit(cancellationToken);
            if (Directory.GetFileSystemEntries(_destination).Length != _publication.Length)
                throw new InvalidDataException("The prepared research job contains unexpected files.");
            cancellationToken.ThrowIfCancellationRequested();
            using (File.Open(Path.Combine(_destination, CommitMarkerName), FileMode.CreateNew, FileAccess.Write, FileShare.None))
                _committed = true;
            ReleasePublicationLocks();
            return Path.Combine(_destination, BundleName);
        }

        public void Dispose()
        {
            if (_disposed) return;
            _disposed = true;
            ReleasePublicationLocks();
            string directory = _atDestination ? _destination : _staging;
            if (!_committed && Directory.Exists(directory))
                Directory.Delete(directory, recursive: true);
        }
    }
}
