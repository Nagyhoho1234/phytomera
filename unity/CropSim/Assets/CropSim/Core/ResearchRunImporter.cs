using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Threading;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using static CropSim.Core.ResearchJson;

namespace CropSim.Core
{
    public static class ResearchRunImporter
    {
        public const long MaximumGzipBytes = 512L * 1024 * 1024;
        public const long MaximumDecodedBytes = 3L * 1024 * 1024 * 1024;
        public const int MaximumDays = 4096;
        public const string PlantFormat = "cropsim-w4-plant-run-1";
        public const string ControlledFormat = "cropsim-w4-controlled-run-1";

        public static ResearchRun Load(string path, CancellationToken cancellationToken = default)
            => Load(path, cancellationToken, null);

        internal static ResearchRun Load(string path, CancellationToken cancellationToken, Action<JObject> validateScenario,
            ResearchCheckpointPrefix prefix = null)
        {
            cancellationToken.ThrowIfCancellationRequested();
            using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read,
                64 * 1024, FileOptions.SequentialScan);
            if (file.Length == 0) throw new InvalidDataException("The selected research file is empty.");
            bool gzip = IsGzip(file);
            if (file.Length > (gzip ? MaximumGzipBytes : MaximumDecodedBytes))
                throw ResearchPayloadStream.ByteLimit("stored", gzip ? MaximumGzipBytes : MaximumDecodedBytes);

            try
            {
                try { return ReadFile(file, gzip, cancellationToken, validateScenario, prefix, retainIntervals: true); }
                catch (ResearchScenarioRetentionException) when (validateScenario == null && prefix == null)
                {
                    // Display still admits producer-only forcing that extends beyond the authoring/replay budget.
                    file.Position = 0;
                    return ReadFile(file, gzip, cancellationToken, null, null, retainIntervals: false);
                }
                catch (ResearchScenarioRetentionException error)
                {
                    throw new InvalidDataException(error.Message, error);
                }
            }
            catch (JsonException ex)
            {
                throw new InvalidDataException("Invalid research JSON. " + ex.Message, ex);
            }
            catch (DecoderFallbackException ex)
            {
                throw new InvalidDataException("Research bundles must use UTF-8 JSON.", ex);
            }
        }

        static ResearchRun ReadFile(FileStream file, bool gzip, CancellationToken token, Action<JObject> validateScenario,
            ResearchCheckpointPrefix prefix, bool retainIntervals)
        {
            if (!gzip)
            {
                using var raw = new ResearchPayloadStream(file, MaximumDecodedBytes, "decoded", false, token);
                return Read(raw, file.Length, null, null, token, validateScenario, prefix, retainIntervals);
            }

            var trailer = ReadGzipTrailer(file);
            string fileHash;
            using (var stored = new ResearchPayloadStream(file, MaximumGzipBytes, "stored", false, token))
            {
                var buffer = new byte[64 * 1024];
                while (stored.Read(buffer, 0, buffer.Length) != 0) { }
                fileHash = stored.CompleteHash();
            }
            file.Position = 0;
            using var decompressor = new GZipStream(file, CompressionMode.Decompress, leaveOpen: true);
            using var payload = new ResearchPayloadStream(decompressor, MaximumDecodedBytes, "decoded", true, token);
            return Read(payload, file.Length, fileHash, trailer, token, validateScenario, prefix, retainIntervals);
        }

        static ResearchRun Read(ResearchPayloadStream payload, long fileBytes, string fileHash, (uint crc, uint size)? trailer,
            CancellationToken cancellationToken, Action<JObject> validateScenario, ResearchCheckpointPrefix prefix,
            bool retainIntervals)
        {
            using var text = new StreamReader(payload, new UTF8Encoding(false, true),
                detectEncodingFromByteOrderMarks: false, bufferSize: 64 * 1024, leaveOpen: true);
            using var json = new ResearchJson(new ResearchJsonText(text, cancellationToken), cancellationToken);
            using var fingerprint = prefix == null ? null : new ResearchRecordFingerprint();
            Require(json.Read(), "Expected a native research run object.");
            var envelope = new JObject();
            var snapshots = new List<ResearchSnapshot>();
            var diagnostics = new List<ResearchDiagnostics>();
            JObject closingState = null;
            JObject lastSnapshot = null;
            JObject scenario = null;

            json.ObjectProperties((key) =>
            {
                switch (key)
                {
                    case "snapshots":
                        json.ArrayItems(MaximumDays + 1, index =>
                        {
                            lastSnapshot = ReadPrefixRecord(json, prefix, fingerprint, true, index);
                            snapshots.Add(ResearchSnapshot.Read(lastSnapshot, index,
                                index == 0 ? null : snapshots[index - 1]));
                        });
                        break;
                    case "days":
                        json.ArrayItems(MaximumDays, index => diagnostics.Add(ResearchDiagnostics.Read(
                            ReadPrefixRecord(json, prefix, fingerprint, false, index, "opening_patches", "intervals"), index + 1)));
                        break;
                    case "scenario":
                        scenario = new JObject();
                        json.ObjectProperties(name =>
                        {
                            if (name != "days")
                            {
                                scenario.Add(name, json.Token(name));
                                return;
                            }

                            var forcing = new JArray();
                            json.ArrayItems(MaximumDays, _ => forcing.Add(
                                json.ScenarioDay(retainIntervals, validateScenario != null)));
                            scenario.Add("days", forcing);
                        });
                        break;
                    case "closing_state":
                        closingState = json.Record();
                        break;
                    default:
                        envelope.Add(key, json.Token(key));
                        break;
                }
            });
            Require(!json.Read(), "Unexpected data after the research run object.");

            if (trailer.HasValue) CheckGzipTrailer(payload, trailer.Value);
            string payloadHash = payload.CompleteHash();
            var metadata = Metadata(envelope, scenario, fileHash ?? payloadHash, payloadHash);
            Require(snapshots.Count == metadata.CommittedDay + 1 && diagnostics.Count == metadata.CommittedDay,
                "The committed day, snapshots and daily ledgers have different lengths.");
            Require(closingState != null && JToken.DeepEquals(lastSnapshot, closingState),
                "Closing state differs from the final committed snapshot.");

            var hashes = ReadHashes(envelope, metadata);
            var forcingDays = Array(Need(scenario, "days"));
            var days = new ResearchDay[snapshots.Count];
            for (int day = 0; day < days.Length; ++day)
            {
                cancellationToken.ThrowIfCancellationRequested();
                var current = snapshots[day];
                var previous = day == 0 ? null : snapshots[day - 1];
                var observed = day == 0 ? null : diagnostics[day - 1];
                var events = observed?.Events ?? System.Array.Empty<ResearchEvent>();
                if (day > 0) observed.Check(metadata, current, previous, Object(forcingDays[day - 1]));
                days[day] = new ResearchDay(day, hashes?[day], current.Age, current.Reserve,
                    current.Organs, events, observed?.Flux, current.AttachedMass);
            }
            cancellationToken.ThrowIfCancellationRequested();
            validateScenario?.Invoke(scenario);
            cancellationToken.ThrowIfCancellationRequested();
            return new ResearchRun(metadata, days, retainIntervals ? scenario : null, fileBytes, payload.BytesRead, trailer.HasValue);
        }

        static JObject ReadPrefixRecord(ResearchJson json, ResearchCheckpointPrefix prefix,
            ResearchRecordFingerprint fingerprint, bool snapshot, int index, params string[] discarded)
        {
            if (prefix == null || !prefix.Includes(snapshot, index)) return json.Record(discarded);
            json.RecordFingerprint = fingerprint;
            try
            {
                fingerprint.Add(json.TokenType, json.Value);
                var record = json.Record(discarded);
                prefix.Observe(snapshot, index, fingerprint.Complete());
                return record;
            }
            finally { json.RecordFingerprint = null; }
        }

        static ResearchRunMetadata Metadata(JObject root, JObject scenario, string fileHash, string payloadHash)
        {
            string format = Text(root, "format");
            bool controlled = format == ControlledFormat;
            Require(controlled || format == PlantFormat, "Unsupported research bundle format. Select a native W4 plant or controlled run.");
            Require(scenario != null, "Missing embedded research scenario.");
            Require(Text(scenario, "format") == (controlled ? "cropsim-w4-controlled-scenario-1" : "cropsim-w4-plant-scenario-1"),
                "Run and embedded scenario formats disagree.");

            var profile = Object(Need(scenario, "model_profile"));
            string id = Text(profile, "id");
            int version = Integer(profile, "version");
            string parameters = Text(scenario, "parameter_set");
            Require(version == 1 && parameters == "twiggy35-inventory-v1" &&
                id == (controlled ? "twiggy-red-controlled-comparison" : "twiggy-red-determinate-inventory"),
                "Unsupported W4 research profile or parameter set.");

            var implementation = Object(Need(root, "implementation"));
            var resolved = Object(Need(implementation, "resolved_parameters"));
            var optics = Object(Need(resolved, "optics"));
            var initial = Object(Need(scenario, "initial"));
            int depth = Integer(optics, "subdivision_depth", 8);
            string light = Text(optics, "mode");
            Require(Integer(implementation, "profile_revision") == version && Text(resolved, "id") == parameters &&
                Integer(initial, "subdivision_depth", 8) == depth && Text(initial, "light_mode") == light &&
                (light == "geometry-resolved-direct" || light == "prescribed-absorbed"),
                "Scenario and resolved implementation disagree.");

            var forcing = Array(Need(scenario, "days"));
            int committed = Integer(root, "committed_day", MaximumDays);
            Require(committed <= forcing.Count, "Committed day exceeds the declared forcing horizon.");
            for (int i = 0; i < forcing.Count; i++)
            {
                var day = Object(forcing[i]);
                Require(Integer(day, "day") == i + 1, "The forcing days must be contiguous from DAT 1.");
                Require(Array(Need(day, "events")).Count <= ResearchSnapshot.MaximumOrgans, "Too many scheduled events in one day.");
            }

            var build = Object(Need(implementation, "build"));
            Text(build, "core_version");
            Text(build, "git_hash");
            Text(build, "compiler");
            var provenance = Object(Need(scenario, "provenance"));
            string caseId = null, caseHash = null, demand = null, source = null, hashPolicy = null;
            string resolvedSource = null, baseRevision = null, baseHash = null;
            if (controlled)
            {
                caseId = Text(root, "case_id");
                caseHash = Digest(Text(root, "case_sha256"), 64);
                demand = Text(root, "demand_rule");
                source = Text(root, "source_rule");
                Require(caseId.Length == 18 && caseId.StartsWith("CTRLPLANT-", StringComparison.Ordinal) &&
                    (caseId.Substring(10, 3) == "REF" || caseId.Substring(10, 3) == "SHA" || caseId.Substring(10, 3) == "LOD") &&
                    caseId[13] == '-' && caseId[14] == 'D' && caseId[16] == 'S' &&
                    ((caseId[15] == '0' && demand == "absolute-headroom") || (caseId[15] == '1' && demand == "daily-increment")) &&
                    ((caseId[17] == '0' && source == "linear-beer-quantum-slope") || (caseId[17] == '1' && source == "patch-leaf-response")),
                    "Controlled case identity does not match the declared demand and source rules.");
                Require(caseId == Text(scenario, "case_id") && demand == Text(scenario, "demand_rule") &&
                    source == Text(scenario, "source_rule") && Integer(root, "subdivision_depth") == depth &&
                    (depth == 1 || depth == 4 || depth == 5) && light == "geometry-resolved-direct" &&
                    Integer(root, "forcing_horizon") == forcing.Count && forcing.Count == 80,
                    "Controlled envelope and embedded scenario disagree about case, forcing, depth or selectors.");
                var policy = Object(Need(implementation, "hash_policy"));
                Require(Text(policy, "case") == "sha256-nlohmann-json-compact-utf8-v1" &&
                    Text(policy, "biology") == "xxh3-128-nlohmann-json-compact-le-bytes-v1",
                    "Unsupported controlled native digest declaration.");
                hashPolicy = Compact(policy);
                resolvedSource = Compact(Object(Need(implementation, "resolved_source_parameters")));
                baseRevision = Text(implementation, "base_revision");
                baseHash = Digest(Text(implementation, "base_file_sha256"), 64);
            }

            return new ResearchRunMetadata(format, id, version, parameters, caseId, caseHash, demand, source,
                light, depth, committed, forcing.Count, Compact(build), hashPolicy, fileHash, payloadHash,
                Compact(provenance), Compact(resolved), resolvedSource, baseRevision, baseHash);
        }

        static string[] ReadHashes(JObject root, ResearchRunMetadata metadata)
        {
            if (!root.TryGetValue("daily_hashes", out var token))
            {
                Require(metadata.Format != ControlledFormat, "Controlled run is missing its declared daily hashes.");
                return null;
            }

            var result = Array(token).Select(value =>
            {
                var bytes = Array(value);
                Require(bytes.Count == 16, At(value, "Expected 16 native digest bytes."));
                return Hex(bytes.Select(item => (byte)Integer(item, 255)).ToArray());
            }).ToArray();
            Require(result.Length == metadata.CommittedDay + 1, "Declared daily hash count differs from the committed snapshot count.");
            return result;
        }

        internal static bool IsGzip(Stream file)
        {
            bool gzip = file.ReadByte() == 0x1f && file.ReadByte() == 0x8b;
            file.Position = 0;
            return gzip;
        }

        internal static void CheckGzipTrailer(ResearchPayloadStream payload, (uint crc, uint size) trailer)
        {
            Require(trailer.size == payload.BytesRead, "The gzip trailer does not match the decoded bundle size.");
            Require(trailer.crc == payload.Crc32, "The gzip trailer does not match the decoded bundle checksum.");
        }

        internal static (uint crc, uint size) ReadGzipTrailer(Stream file)
        {
            Require(file.Length >= 18, "The gzip bundle is truncated.");
            file.Seek(-8, SeekOrigin.End);
            var trailer = (ReadUInt32(file), ReadUInt32(file));
            file.Position = 0;
            return trailer;
        }

        static uint ReadUInt32(Stream stream)
        {
            uint result = 0;
            for (int shift = 0; shift < 32; shift += 8)
            {
                int next = stream.ReadByte();
                Require(next >= 0, "The gzip trailer is truncated.");
                result |= (uint)next << shift;
            }
            return result;
        }

    }

    sealed class ResearchScenarioRetentionException : Exception
    {
        internal ResearchScenarioRetentionException() : base("The embedded forcing exceeds the checkpoint retention budget.") { }
    }

    sealed class ResearchJson : JsonTextReader
    {
        internal const int MaximumDepth = 32;
        const int MaximumRecordTokens = 100_000;
        const int MaximumRetainedTokens = 2_000_000;
        const int MaximumRetainedStringCharacters = 8 * 1024 * 1024;
        const int MaximumEmbeddedIntervalTokens = 250_000;
        const int MaximumEmbeddedIntervalCharacters = 2 * 1024 * 1024;
        internal const int MaximumString = 16_384;
        internal const int MaximumArrayItems = 1_048_576;
        internal const int MaximumObjectProperties = 4_096;
        const int MaximumActiveKeyCharacters = 512 * 1024;
        readonly CancellationToken cancellationToken;
        readonly HashSet<string>[] objectKeys = new HashSet<string>[MaximumDepth + 1];
        readonly int[] arrayCounts = Enumerable.Repeat(-1, MaximumDepth + 1).ToArray();
        readonly int[] objectKeyCharacters = new int[MaximumDepth + 1];
        int tokensUntilCancel = 512;
        int activeKeyCharacters;
        int retainedTokens;
        int retainedStringCharacters;
        int recordStart = -1;
        int optionalTokens;
        int optionalStart = -1;
        int optionalCharacters;
        internal ResearchRecordFingerprint RecordFingerprint { get; set; }

        internal ResearchJson(TextReader input, CancellationToken cancellationToken) : base(input)
        {
            this.cancellationToken = cancellationToken;
            DateParseHandling = DateParseHandling.None;
            Culture = CultureInfo.InvariantCulture;
            MaxDepth = MaximumDepth;
            // Only fixed native names enter this table. Arbitrary names stay scoped to their object.
            var names = new DefaultJsonNameTable();
            foreach (string name in new[] {
                "leaf_id", "patch_id", "facet_id", "child_path", "active_area_m2", "absorbed_par_umol_photons_m2_s",
                "potential_umol_co2_m2_s", "adjusted_umol_co2_m2_s", "assimilated_co2_umol", "assimilated_co2_mg",
                "gross_ch2o_mg" })
                names.Add(name);
            PropertyNameTable = names;
        }

        public override bool Read()
        {
            if (--tokensUntilCancel == 0)
            {
                cancellationToken.ThrowIfCancellationRequested();
                tokensUntilCancel = 512;
            }
            if (!base.Read()) return false;
            CheckRetainedToken();
            var type = TokenType;
            int depth = Depth;
            if (type == JsonToken.Comment || type == JsonToken.Undefined || type == JsonToken.StartConstructor)
                throw new InvalidDataException($"Unsupported JSON token at {Path}.");
            if (type == JsonToken.Float && Value is double amount && !Finite(amount))
                throw new InvalidDataException($"Nonfinite amount at {Path}.");
            if (Value is string text && (text.Length > MaximumString || QuoteChar != '"'))
                throw new InvalidDataException($"Unsupported string or property name at {Path}.");

            if (depth > 0 && arrayCounts[depth - 1] >= 0 &&
                type != JsonToken.EndArray && type != JsonToken.EndObject && type != JsonToken.PropertyName &&
                ++arrayCounts[depth - 1] > MaximumArrayItems)
                throw new InvalidDataException("A research JSON array exceeds the import item limit.");

            switch (type)
            {
                case JsonToken.StartArray:
                    arrayCounts[depth] = 0;
                    break;
                case JsonToken.EndArray:
                    arrayCounts[depth] = -1;
                    break;
                case JsonToken.StartObject:
                    if (objectKeys[depth] == null) objectKeys[depth] = new HashSet<string>(StringComparer.Ordinal);
                    break;
                case JsonToken.EndObject:
                    objectKeys[depth].Clear();
                    activeKeyCharacters -= objectKeyCharacters[depth];
                    objectKeyCharacters[depth] = 0;
                    break;
                case JsonToken.PropertyName:
                    int parent = depth - 1;
                    string key = (string)Value;
                    var keys = objectKeys[parent];
                    if (!keys.Add(key))
                        throw new InvalidDataException($"Duplicate property at {Path}.");
                    if (keys.Count > MaximumObjectProperties)
                        throw new InvalidDataException("A research JSON object exceeds the import property limit.");
                    activeKeyCharacters += key.Length;
                    if (activeKeyCharacters > MaximumActiveKeyCharacters)
                        throw new InvalidDataException("Research JSON keys exceed the active object character budget.");
                    objectKeyCharacters[parent] += key.Length;
                    break;
            }
            RecordFingerprint?.Add(type, Value);
            return true;
        }

        void CheckRetainedToken()
        {
            if (optionalStart >= 0)
            {
                if (++optionalTokens > MaximumEmbeddedIntervalTokens || optionalTokens - optionalStart > MaximumRecordTokens)
                    throw new ResearchScenarioRetentionException();
                if (Value is string optionalText)
                {
                    optionalCharacters += optionalText.Length;
                    if (optionalCharacters > MaximumEmbeddedIntervalCharacters) throw new ResearchScenarioRetentionException();
                }
                return;
            }
            if (recordStart < 0) return;
            if (++retainedTokens > MaximumRetainedTokens || retainedTokens - recordStart > MaximumRecordTokens)
                throw new InvalidDataException("A retained research JSON record exceeds the import token budget.");
            if (Value is string text) RetainText(text);
        }

        void RetainText(string text)
        {
            retainedStringCharacters += text.Length;
            if (retainedStringCharacters > MaximumRetainedStringCharacters)
                throw new InvalidDataException("Retained research JSON text exceeds the import character budget.");
        }

        internal void ObjectProperties(Action<string> item)
        {
            Require(TokenType == JsonToken.StartObject, $"Expected an object at {Path}.");
            while (Read() && TokenType != JsonToken.EndObject)
            {
                Require(TokenType == JsonToken.PropertyName, $"Expected a property at {Path}.");
                string name = (string)Value;
                Require(Read(), "Truncated research JSON object.");
                item(name);
            }
            Require(TokenType == JsonToken.EndObject, "Truncated research JSON object.");
        }

        internal void ArrayItems(int maximum, Action<int> item)
        {
            Require(TokenType == JsonToken.StartArray, $"Expected an array at {Path}.");
            int index = 0;
            while (Read() && TokenType != JsonToken.EndArray)
            {
                Require(index < maximum, "A research array exceeds the import item limit.");
                item(index++);
            }
            Require(TokenType == JsonToken.EndArray, "Truncated research JSON array.");
        }

        internal JObject Record(params string[] discardArrays)
        {
            var result = new JObject();
            ObjectProperties(name =>
            {
                if (System.Array.IndexOf(discardArrays, name) >= 0)
                {
                    Require(TokenType == JsonToken.StartArray, $"Expected an array at {Path}.");
                    Skip();
                    Require(TokenType == JsonToken.EndArray, $"Truncated diagnostic array at {Path}.");
                }
                else
                {
                    result.Add(name, Token(name));
                }
            });
            return result;
        }

        internal JObject ScenarioDay(bool retainIntervals, bool requireComplete)
        {
            if (requireComplete) return Record();
            if (!retainIntervals) return Record("intervals");
            var result = new JObject();
            ObjectProperties(name =>
            {
                if (name != "intervals")
                {
                    result.Add(name, Token(name));
                    return;
                }
                Require(TokenType == JsonToken.StartArray, $"Expected an array at {Path}.");
                optionalStart = optionalTokens;
                try
                {
                    CheckRetainedToken();
                    result.Add(name, JToken.ReadFrom(this));
                }
                finally { optionalStart = -1; }
            });
            return result;
        }

        internal JToken Token(string key)
        {
            RetainText(key);
            recordStart = retainedTokens;
            try
            {
                CheckRetainedToken();
                return JToken.ReadFrom(this, new JsonLoadSettings
                {
                    DuplicatePropertyNameHandling = DuplicatePropertyNameHandling.Error
                });
            }
            finally
            {
                recordStart = -1;
            }
        }

        internal static JToken Need(JObject node, string key)
        {
            Require(node.TryGetValue(key, out var value), $"Missing field {node.Path}.{key}.");
            return value;
        }

        internal static JObject Object(JToken token)
        {
            Require(token is JObject, At(token, "Expected an object."));
            return (JObject)token;
        }

        internal static JArray Array(JToken token)
        {
            Require(token is JArray, At(token, "Expected an array."));
            return (JArray)token;
        }

        internal static string Text(JObject node, string key)
        {
            var token = Need(node, key);
            Require(token.Type == JTokenType.String && !string.IsNullOrWhiteSpace(token.Value<string>()),
                At(token, "Expected nonempty text."));
            return token.Value<string>();
        }

        internal static int Integer(JObject node, string key, int maximum = int.MaxValue)
            => Integer(Need(node, key), maximum);

        internal static int Integer(JToken token, int maximum)
        {
            Require(token.Type == JTokenType.Integer && ((JValue)token).Value is long,
                At(token, "Expected an integer."));
            long number = token.Value<long>();
            Require(number >= 0 && number <= maximum, At(token, "Integer is outside the supported range."));
            return (int)number;
        }

        internal static double Number(JObject node, string key) => Number(Need(node, key));

        internal static double Number(JToken token)
        {
            Require(token.Type == JTokenType.Float || (token.Type == JTokenType.Integer && ((JValue)token).Value is long),
                At(token, "Expected a numeric quantity within the supported range."));
            double number = token.Value<double>();
            Require(Finite(number) && number >= 0, At(token, "Expected a finite nonnegative quantity."));
            return number;
        }

        internal static bool Boolean(JObject node, string key)
        {
            var token = Need(node, key);
            Require(token.Type == JTokenType.Boolean, At(token, "Expected a Boolean."));
            return token.Value<bool>();
        }

        internal static void Require(bool condition, string message)
        {
            if (!condition) throw new InvalidDataException(message);
        }

        internal static void Match(double a, double b, string message)
        {
            Require(Finite(a) && Finite(b) && Math.Abs(a - b) <= 1e-10 + 1e-10 * Math.Max(Math.Abs(a), Math.Abs(b)), message);
        }

        internal static string At(JToken token, string message) => $"{message} Field {token.Path}.";
        internal static bool Finite(double value) => !double.IsNaN(value) && !double.IsInfinity(value);
        internal static string Compact(JToken token) => token.ToString(Formatting.None);
        internal static string Hex(byte[] value) => BitConverter.ToString(value).Replace("-", "").ToLowerInvariant();

        internal static string Digest(string digest, int length)
        {
            Require(digest.Length == length && digest.All(c => (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f')),
                "Invalid declared hexadecimal digest.");
            return digest;
        }
    }
}
