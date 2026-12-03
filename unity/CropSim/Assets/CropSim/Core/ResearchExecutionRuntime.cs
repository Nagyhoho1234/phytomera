using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    /// <summary>The independently verified Windows research pair, separate from the F/B/S plugin.</summary>
    public static class ResearchExecutionRuntime
    {
        public const string DirectoryName = "research-native";
        public const string EditorDirectoryVariable = "CROPSIM_RESEARCH_NATIVE_DIR";
        public const string ExecutableName = "cropsim.exe";
        public const string LibraryName = "cropsim_native.dll";
        public const string TestedRevision = "93eee1d7aa49cd5258d836703181a02275f51895";
        public const string ReportedRevision = "93eee1d7aa49";
        public const string Compiler = "msvc 19.51.36263.0";
        public const string ExecutableSha256 = "7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508";
        public const string LibrarySha256 = "17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb";

        public static void CopyVerified(string sourceDirectory, string destinationDirectory)
        {
            using var executable = OpenVerified(sourceDirectory, ExecutableName, ExecutableSha256);
            using var library = OpenVerified(sourceDirectory, LibraryName, LibrarySha256);
            Directory.CreateDirectory(destinationDirectory);
            Copy(executable, Path.Combine(destinationDirectory, ExecutableName));
            Copy(library, Path.Combine(destinationDirectory, LibraryName));
            var identity = new JObject
            {
                ["tested_revision"] = TestedRevision,
                ["reported_revision"] = ReportedRevision,
                ["compiler"] = Compiler,
                ["sha256"] = new JObject { [ExecutableName] = ExecutableSha256, [LibraryName] = LibrarySha256 }
            };
            File.WriteAllText(Path.Combine(destinationDirectory, "RUNTIME_SHA256.json"), identity.ToString(Formatting.Indented),
                new UTF8Encoding(false));
        }

        static void Copy(Stream source, string destination)
        {
            using var file = new FileStream(destination, FileMode.Create, FileAccess.Write, FileShare.None);
            source.CopyTo(file);
        }

        internal static FileStream OpenVerified(string directory, string filename, string expectedHash)
        {
            if (string.IsNullOrWhiteSpace(directory))
                throw new InvalidOperationException("The verified native research runtime is unavailable.");
            string path = Path.Combine(directory, filename);
            if (!File.Exists(path))
                throw new FileNotFoundException("Missing native research runtime file: " + path, path);
            var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            try
            {
                string hash = Digest(file);
                if (hash != expectedHash)
                    throw new InvalidDataException("Native research runtime SHA-256 mismatch for " + path
                        + ". Expected " + expectedHash + ", found " + hash + ".");
                file.Position = 0;
                return file;
            }
            catch
            {
                file.Dispose();
                throw;
            }
        }

        internal static string Digest(Stream input)
        {
            using var sha = SHA256.Create();
            return BitConverter.ToString(sha.ComputeHash(input)).Replace("-", "").ToLowerInvariant();
        }
    }
}
