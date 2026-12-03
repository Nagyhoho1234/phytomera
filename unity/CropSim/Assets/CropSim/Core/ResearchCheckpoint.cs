using System;
using System.IO;
using System.IO.Compression;
using System.Threading;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    sealed class ResearchCheckpoint : IDisposable
    {
        internal const int MaximumDepth = 4;
        // The retained depth-4 LOD checkpoint and its completed output are both below this replay envelope.
        internal const long MaximumDecodedBytes = 512L * 1024 * 1024;
        internal const long MaximumStoredGzipBytes = ResearchRunImporter.MaximumGzipBytes;
        internal const string RawName = "checkpoint.csrun";
        internal const string GzipName = "checkpoint.csrun.gz";
        internal const string DecodedName = "decoded-checkpoint.csrun";
        readonly FileStream _archive;
        readonly FileStream _decoded;

        ResearchCheckpoint(FileStream archive, FileStream decoded)
        {
            _archive = archive;
            _decoded = decoded;
        }

        internal string ArchiveName => _decoded == null ? RawName : GzipName;
        internal string NativePath => (_decoded ?? _archive).Name;
        internal string NativeName => Path.GetFileName(NativePath);

        internal static int MaximumTarget(ResearchRun checkpoint) =>
            Math.Min(checkpoint.Metadata.ForcingHorizon, ResearchExecution.MaximumInteractiveDay);

        internal static string EligibilityIssue(ResearchRun checkpoint)
        {
            if (checkpoint == null) return "Load a committed run to continue from its last DAT.";
            var metadata = checkpoint.Metadata;
            if (metadata.Format != ResearchRunImporter.PlantFormat && metadata.Format != ResearchRunImporter.ControlledFormat)
                return "This bundle format is unavailable for checkpoint continuation.";
            try { ResearchExecution.CheckBuild(JObject.Parse(metadata.BuildIdentity), metadata.Format == ResearchRunImporter.ControlledFormat); }
            catch (InvalidDataException error) { return error.Message; }
            if (metadata.CommittedDay >= MaximumTarget(checkpoint))
                return "This run has reached its available continuation horizon.";
            if (metadata.SubdivisionDepth > MaximumDepth)
                return "Checkpoint continuation supports optical depths up to " + MaximumDepth + ".";
            if (checkpoint.FileBytes > (checkpoint.IsGzip ? MaximumStoredGzipBytes : MaximumDecodedBytes)
                || checkpoint.PayloadBytes > MaximumDecodedBytes)
                return "This bundle exceeds the checkpoint continuation byte limits.";
            if (!checkpoint.HasEmbeddedScenario)
                return "The embedded forcing exceeds the checkpoint retention budget.";
            return null;
        }

        internal static void ValidateRequest(ResearchRun checkpoint, int requestedDay)
        {
            string issue = EligibilityIssue(checkpoint);
            if (issue != null) throw new InvalidDataException(issue);
            int minimum = checkpoint.Metadata.CommittedDay + 1;
            int maximum = MaximumTarget(checkpoint);
            if (requestedDay < minimum || requestedDay > maximum)
                throw new ArgumentException($"Choose a continuation target DAT from {minimum} through {maximum}.");
        }

        internal static long ScratchBytes(ResearchRun checkpoint) => checkpoint.FileBytes
            + (checkpoint.IsGzip ? checkpoint.PayloadBytes : 0L) + ResearchRunImporter.MaximumDecodedBytes;

        internal static long? AvailableBytes(string directory)
        {
            try
            {
                return new DriveInfo(Path.GetPathRoot(Path.GetFullPath(directory))).AvailableFreeSpace;
            }
            catch (Exception error) when (error is IOException || error is UnauthorizedAccessException
                || error is ArgumentException || error is NotSupportedException)
            {
                return null;
            }
        }

        internal static ResearchCheckpoint Stage(string path, string directory, ResearchRun checkpoint,
            CancellationToken token)
        {
            string archivePath = Path.Combine(directory, checkpoint.IsGzip ? GzipName : RawName);
            string decodedPath = Path.Combine(directory, DecodedName);
            long maximumStored = checkpoint.IsGzip ? MaximumStoredGzipBytes : MaximumDecodedBytes;
            var metadata = checkpoint.Metadata;
            FileStream archive = null;
            FileStream decoded = null;
            try
            {
                using (var source = OpenRead(path))
                {
                    token.ThrowIfCancellationRequested();
                    if (source.Length > maximumStored)
                        throw ResearchPayloadStream.ByteLimit("stored checkpoint", maximumStored);
                    if (source.Length != checkpoint.FileBytes || ResearchRunImporter.IsGzip(source) != checkpoint.IsGzip)
                        throw ChangedSource();
                    using var stored = new ResearchPayloadStream(source, maximumStored, "stored checkpoint", false, token);
                    using var copy = File.Open(archivePath, FileMode.CreateNew, FileAccess.Write, FileShare.None);
                    Copy(stored, copy);
                    if (stored.CompleteHash() != metadata.FileSha256) throw ChangedSource();
                }

                archive = OpenRead(archivePath);
                if (checkpoint.IsGzip)
                {
                    // Recheck the archive through the locked handle before using it as the decode source.
                    if (BoundedDigest(archive, maximumStored, token) != metadata.FileSha256) throw ChangedSource();
                    archive.Position = 0;
                    var trailer = ResearchRunImporter.ReadGzipTrailer(archive);
                    using (var gzip = new GZipStream(archive, CompressionMode.Decompress, leaveOpen: true))
                    using (var payload = new ResearchPayloadStream(gzip, MaximumDecodedBytes, "decoded checkpoint", true, token))
                    using (var raw = File.Open(decodedPath, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                    {
                        Copy(payload, raw);
                        ResearchRunImporter.CheckGzipTrailer(payload, trailer);
                        if (payload.BytesRead != checkpoint.PayloadBytes || payload.CompleteHash() != metadata.PayloadSha256)
                            throw new InvalidDataException("The decoded checkpoint differs from the imported payload.");
                    }
                    decoded = OpenRead(decodedPath);
                }
                return new ResearchCheckpoint(archive, decoded);
            }
            catch
            {
                decoded?.Dispose();
                archive?.Dispose();
                throw;
            }
        }

        internal static FileStream OpenRead(string path) => new FileStream(path, FileMode.Open, FileAccess.Read,
            FileShare.Read, 64 * 1024, FileOptions.SequentialScan);

        internal static string BoundedDigest(Stream source, long maximum, CancellationToken token)
        {
            using var payload = new ResearchPayloadStream(source, maximum, "verified job", false, token);
            Copy(payload, Stream.Null);
            return payload.CompleteHash();
        }

        static InvalidDataException ChangedSource() =>
            new InvalidDataException("The checkpoint source changed after import. Load it again before continuing.");

        static void Copy(ResearchPayloadStream source, Stream destination)
        {
            var buffer = new byte[64 * 1024];
            int count;
            while ((count = source.Read(buffer, 0, buffer.Length)) != 0)
                destination.Write(buffer, 0, count);
        }

        public void Dispose()
        {
            _archive.Dispose();
            if (_decoded == null) return;
            _decoded.Dispose();
            File.Delete(_decoded.Name);
        }
    }
}
