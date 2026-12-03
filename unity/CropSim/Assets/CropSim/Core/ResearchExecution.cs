using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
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
        readonly string _staging;
        readonly string _destination;
        bool _disposed;
        bool _committed;

        ResearchExecution(string staging, string destination)
        {
            _staging = staging;
            _destination = destination;
        }

        public ResearchRun Run { get; private set; }
        public string ScenarioSha256 { get; private set; }
        public static int MaximumInteractiveDay => ResearchExecutionScenario.MaximumDay;

        public static int ReadRequestedDay(string text) => ResearchExecutionScenario.ReadRequestedDay(text);

        /// <summary>Call on a worker thread. The caller must commit or dispose the returned job.</summary>
        public static ResearchExecution Prepare(string runtimeDirectory, string scenarioPath, int requestedDay,
            string outputDirectory, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (string.IsNullOrWhiteSpace(scenarioPath))
                throw new ArgumentException("Enter a local scenario JSON path.");
            string source = Path.GetFullPath(scenarioPath.Trim().Trim('"'));
            if (string.IsNullOrWhiteSpace(runtimeDirectory))
                throw new InvalidOperationException("The verified native research runtime is unavailable.");
            string runtime = Path.GetFullPath(runtimeDirectory);
            string directory = Path.GetFullPath(Path.Combine(outputDirectory, "research", "native-runs"));
            string destination = Path.Combine(directory, Guid.NewGuid().ToString("N"));
            var job = new ResearchExecution(destination + ".pending", destination);
            try
            {
                Directory.CreateDirectory(job._staging);
                string stagedInput = Path.Combine(job._staging, ScenarioName);
                string stagedBundle = Path.Combine(job._staging, BundleName);
                var scenario = ResearchExecutionScenario.Stage(source, stagedInput, requestedDay, cancellationToken);
                job.ScenarioSha256 = scenario.InputSha256;
                using var inputLock = new FileStream(stagedInput, FileMode.Open, FileAccess.Read, FileShare.Read);
                if (ResearchExecutionRuntime.Digest(inputLock) != scenario.InputSha256)
                    throw new InvalidDataException("The staged scenario changed before native execution.");
                using var executable = ResearchExecutionRuntime.OpenVerified(runtime, ResearchExecutionRuntime.ExecutableName,
                    ResearchExecutionRuntime.ExecutableSha256);
                using var library = ResearchExecutionRuntime.OpenVerified(runtime, ResearchExecutionRuntime.LibraryName,
                    ResearchExecutionRuntime.LibrarySha256);
                var startInfo = CreateStartInfo(runtime, job._staging, requestedDay);
                var (exitCode, stdout, stderr) = ResearchExecutionProcess.Run(startInfo, cancellationToken);
                if (exitCode != 0)
                {
                    string detail = string.IsNullOrWhiteSpace(stderr) ? stdout : stderr;
                    throw new IOException("Native research exited with code " + exitCode
                        + (string.IsNullOrWhiteSpace(detail) ? "." : ". " + detail));
                }
                if (!File.Exists(stagedBundle))
                    throw new IOException("Native research finished without producing a committed bundle.");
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
                File.WriteAllText(Path.Combine(job._staging, "receipt.json"), receipt.ToString(Formatting.Indented),
                    new UTF8Encoding(false));
                cancellationToken.ThrowIfCancellationRequested();
                return job;
            }
            catch
            {
                job.Dispose();
                throw;
            }
        }

        // Paths to the input and result are fixed filenames in the owned working directory.
        // This avoids interpreting any user-provided path as part of the CLI argument string.
        internal static ProcessStartInfo CreateStartInfo(string runtime, string workingDirectory, int requestedDay) =>
            new ProcessStartInfo(Path.Combine(runtime, ResearchExecutionRuntime.ExecutableName),
                "run " + ScenarioName + " --days " + requestedDay.ToString(CultureInfo.InvariantCulture)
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
            CheckBuild(JObject.Parse(metadata.BuildIdentity));
        }

        internal static void CheckBuild(JObject build)
        {
            if ((string)build["git_hash"] != ResearchExecutionRuntime.ReportedRevision
                || (string)build["compiler"] != ResearchExecutionRuntime.Compiler
                || (string)build["build_type"] != "Release"
                || (string)build["core_version"] != "0.1.0"
                || (string)build["toolchain"] != "msvc"
                || build["git_dirty"]?.Type != JTokenType.Boolean || (bool)build["git_dirty"])
                throw new InvalidDataException("The bundle declares an unexpected native research build.");
        }

        public string Commit(CancellationToken cancellationToken)
        {
            if (_disposed || _committed || Run == null) throw new InvalidOperationException("There is no prepared research job to commit.");
            cancellationToken.ThrowIfCancellationRequested();
            Directory.Move(_staging, _destination);
            _committed = true;
            return Path.Combine(_destination, BundleName);
        }

        public void Dispose()
        {
            if (_disposed) return;
            _disposed = true;
            if (!_committed && Directory.Exists(_staging))
                Directory.Delete(_staging, recursive: true);
        }
    }
}
