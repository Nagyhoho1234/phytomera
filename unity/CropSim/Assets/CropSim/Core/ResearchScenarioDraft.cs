using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    public sealed class ResearchDraftInitial
    {
        public ResearchDraftInitial(double? reserveCh2OMg, IEnumerable<double> relativeGrowthRatesPerDay,
            int? subdivisionDepth, double? parAbsorptance)
        {
            ReserveCh2OMg = reserveCh2OMg;
            RelativeGrowthRatesPerDay = relativeGrowthRatesPerDay == null ? null :
                System.Array.AsReadOnly(relativeGrowthRatesPerDay.ToArray());
            SubdivisionDepth = subdivisionDepth;
            ParAbsorptance = parAbsorptance;
        }

        public double? ReserveCh2OMg { get; }
        public IReadOnlyList<double> RelativeGrowthRatesPerDay { get; }
        public int? SubdivisionDepth { get; }
        public double? ParAbsorptance { get; }
    }

    public sealed class ResearchDraftDay
    {
        public ResearchDraftDay(int day, double meanTemperatureC, IEnumerable<ResearchDraftInterval> intervals,
            IEnumerable<ResearchDraftEvent> events)
        {
            Day = day;
            MeanTemperatureC = meanTemperatureC;
            Intervals = System.Array.AsReadOnly(intervals.ToArray());
            Events = System.Array.AsReadOnly(events.ToArray());
        }

        public int Day { get; }
        public double MeanTemperatureC { get; }
        public IReadOnlyList<ResearchDraftInterval> Intervals { get; }
        public IReadOnlyList<ResearchDraftEvent> Events { get; }
    }

    public sealed class ResearchDraftInterval
    {
        public ResearchDraftInterval(double startHour, double endHour, IEnumerable<ResearchDraftBeam> beams)
        {
            StartHour = startHour;
            EndHour = endHour;
            Beams = System.Array.AsReadOnly(beams.ToArray());
        }

        public double StartHour { get; }
        public double EndHour { get; }
        public IReadOnlyList<ResearchDraftBeam> Beams { get; }
    }

    public sealed class ResearchDraftBeam
    {
        public ResearchDraftBeam(double x, double y, double z, double normalPar)
        {
            X = x;
            Y = y;
            Z = z;
            NormalPar = normalPar;
        }

        public double X { get; }
        public double Y { get; }
        public double Z { get; }
        public double NormalPar { get; }
    }

    public sealed class ResearchDraftEvent
    {
        public ResearchDraftEvent(string kind, long organId)
        {
            Kind = kind;
            OrganId = organId;
        }

        public string Kind { get; }
        public long OrganId { get; }
    }

    public sealed class ResearchDraftProvenance
    {
        internal ResearchDraftProvenance(string origin, string confidence, string units, string description)
        {
            Origin = origin;
            Confidence = confidence;
            Units = units;
            Description = description;
        }

        public string Origin { get; }
        public string Confidence { get; }
        public string Units { get; }
        public string Description { get; }
    }

    public sealed class ResearchSavedDraft
    {
        internal ResearchSavedDraft(string name, string scenarioPath, string lineagePath, string sha256)
        {
            Name = name;
            ScenarioPath = scenarioPath;
            LineagePath = lineagePath;
            Sha256 = sha256;
        }

        public string Name { get; }
        public string ScenarioPath { get; }
        public string LineagePath { get; }
        public string Sha256 { get; }
    }

    /// <summary>A whole-plant authoring copy or a read-only view of a native scenario.</summary>
    public sealed class ResearchScenarioDraft
    {
        public const int MaximumTargetDay = 80;
        internal const string PlantProfile = "twiggy-red-determinate-inventory";
        internal const string NativeParameterSet = "twiggy35-inventory-v1";
        internal const string GeometryLight = "geometry-resolved-direct";
        const string LineageFormat = "cropsim-research-draft-lineage-1";
        const string ScenarioName = "scenario.json";
        const string LineageName = "lineage.json";
        const string Reserve = "reserve_ch2o_mg";
        const string Rates = "relative_growth_rates_per_day";
        const string Depth = "subdivision_depth";
        const string Absorptance = "par_absorptance";
        const string Temperature = "mean_temperature_c";
        const string BeamPar = "normal_par_umol_photons_m2_s";
        static readonly string[] InitialFields = { Reserve, Rates, "light_mode", Depth, Absorptance };
        static readonly string[] EventKinds = { "prune_leaf", "thin_fruit", "harvest_ripe_fruit" };
        static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);

        readonly byte[] _sourceBytes;
        byte[] _savedBytes;
        readonly JObject _scenario;
        readonly JObject _lineage;
        readonly Dictionary<string, JObject> _provenance;
        JObject Initial => (JObject)_scenario["initial"];
        JArray Days => (JArray)_scenario["days"];

        ResearchScenarioDraft(string path, byte[] bytes, string sha256, JObject scenario, JObject lineage,
            ResearchSavedDraft saved)
        {
            SourcePath = path;
            SourceSha256 = sha256;
            _sourceBytes = bytes;
            _scenario = scenario;
            _lineage = lineage ?? new JObject
            {
                ["format"] = LineageFormat,
                ["source_sha256"] = sha256,
                ["changes"] = new JArray(),
                ["transfers"] = new JArray()
            };
            _provenance = ((JObject)scenario["provenance"]).Properties().ToDictionary(
                field => field.Name, field => (JObject)field.Value, StringComparer.Ordinal);
            Saved = saved;
        }

        public string SourcePath { get; }
        public string SourceSha256 { get; }
        public bool IsReadOnly => IsControlled || LightMode != GeometryLight;
        public bool IsControlled => Format == ResearchExecutionScenario.ControlledFormat;
        public string CaseId => Text(_scenario["case_id"]);
        public string DemandRule => Text(_scenario["demand_rule"]);
        public string SourceRule => Text(_scenario["source_rule"]);
        public string Format => Text(_scenario["format"]);
        public string ProfileId => Text(_scenario["model_profile"]["id"]);
        public int ProfileVersion => (int)_scenario["model_profile"]["version"];
        public string ParameterSet => Text(_scenario["parameter_set"]);
        public string LightMode => Text(Initial["light_mode"]) ?? GeometryLight;
        public int Horizon => Days.Count;
        public int MaxTargetDay => Math.Min(Horizon, MaximumTargetDay);
        public bool IsModified { get; private set; }
        public int SubdivisionDepth => (int?)Initial[Depth] ?? 1;
        public ResearchSavedDraft Saved { get; private set; }

        public static ResearchScenarioDraft NewWholePlant(string templatePath)
        {
            var draft = Open(templatePath, null, false);
            if (draft.IsReadOnly)
                throw Invalid("/format", "a new whole-plant draft requires a geometry-resolved whole-plant template");
            return draft;
        }

        public static ResearchScenarioDraft Open(string scenarioPath) => Open(scenarioPath, null, true);

        internal static ResearchScenarioDraft Open(string scenarioPath, string expectedSha256, bool useLineage)
        {
            string path = Path.GetFullPath(scenarioPath);
            byte[] bytes = ReadBytes(path);
            string hash = Digest(bytes);
            if (expectedSha256 != null && hash != expectedSha256)
                throw Invalid("/sha256", "scenario bytes differ from the selected catalog preset");
            JObject scenario = ParseObject(bytes, isScenario: true);
            ValidateScenario(scenario);

            JObject lineage = null;
            ResearchSavedDraft saved = null;
            if (useLineage && Path.GetFileName(path) == ScenarioName)
            {
                string lineagePath = Path.Combine(Path.GetDirectoryName(path), LineageName);
                if (File.Exists(lineagePath))
                {
                    lineage = ParseObject(ReadBytes(lineagePath), isScenario: false);
                    if (Text(lineage["format"]) != LineageFormat || Text(lineage["draft_sha256"]) != hash ||
                        !IsSha256(Text(lineage["source_sha256"])) || string.IsNullOrWhiteSpace(Text(lineage["name"])) ||
                        !(lineage["changes"] is JArray) || !(lineage["transfers"] is JArray))
                        throw Invalid("/draft_sha256", "the draft lineage is invalid or does not match scenario.json");
                    saved = new ResearchSavedDraft(Text(lineage["name"]), path, lineagePath, hash);
                }
            }
            return new ResearchScenarioDraft(path, bytes, hash, scenario, lineage, saved);
        }

        /// <summary>Publish a unique, complete snapshot. A failed save leaves the authoring copy available.</summary>
        public ResearchSavedDraft SaveAs(string draftsRoot, string name)
        {
            name = name?.Trim();
            if (string.IsNullOrEmpty(name) || name.Length > 120 || name.Any(char.IsControl))
                throw new ArgumentException("Enter a draft name of 1–120 characters without control characters.", nameof(name));

            byte[] bytes = IsModified ? Serialize(_scenario, includeProvenance: true) : _savedBytes ?? _sourceBytes;
            string sha256 = Digest(bytes);
            var lineage = (JObject)_lineage.DeepClone();
            lineage["name"] = name;
            lineage["draft_sha256"] = sha256;
            byte[] lineageBytes = Serialize(lineage, includeProvenance: false);
            // Check both outputs against the same bounded input reader used by Open before publication.
            ValidateScenario(ParseObject(bytes, isScenario: true));
            ParseObject(lineageBytes, isScenario: false);

            string root = Path.GetFullPath(draftsRoot);
            Directory.CreateDirectory(root);
            string identity = Guid.NewGuid().ToString("N");
            string staging = Path.Combine(root, ".staging-" + identity);
            string destination = Path.Combine(root, "draft-" + identity);
            Directory.CreateDirectory(staging);
            try
            {
                WriteNew(Path.Combine(staging, ScenarioName), bytes);
                WriteNew(Path.Combine(staging, LineageName), lineageBytes);
                Directory.Move(staging, destination);
            }
            catch
            {
                TryRemoveStaging(staging);
                throw;
            }

            Saved = new ResearchSavedDraft(name, Path.Combine(destination, ScenarioName),
                Path.Combine(destination, LineageName), sha256);
            _savedBytes = bytes;
            IsModified = false;
            return Saved;
        }

        byte[] Serialize(JObject document, bool includeProvenance)
        {
            if (includeProvenance)
            {
                var copy = (JObject)document.DeepClone();
                var provenance = new JObject();
                foreach (var record in _provenance.OrderBy(entry => entry.Key, StringComparer.Ordinal))
                    provenance.Add(record.Key, record.Value.DeepClone());
                copy["provenance"] = provenance;
                document = copy;
            }
            return Utf8.GetBytes(document.ToString(Formatting.Indented).Replace("\r\n", "\n") + "\n");
        }

        static void WriteNew(string path, byte[] bytes)
        {
            using var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None);
            file.Write(bytes, 0, bytes.Length);
            file.Flush(flushToDisk: true);
        }

        static void TryRemoveStaging(string staging)
        {
            try { Directory.Delete(staging, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }

        public ResearchDraftInitial ReadInitial() =>
            new ResearchDraftInitial((double?)Initial[Reserve], (Initial[Rates] as JArray)?.Values<double>(),
                (int?)Initial[Depth], (double?)Initial[Absorptance]);

        public void SetInitial(ResearchDraftInitial value)
        {
            RequireEditable();
            if (value == null) throw new ArgumentNullException(nameof(value));
            if (value.SubdivisionDepth.HasValue && value.SubdivisionDepth != SubdivisionDepth &&
                value.SubdivisionDepth != 1 && value.SubdivisionDepth != 4 && value.SubdivisionDepth != 5)
                throw Invalid("/initial/" + Depth, "choose authoring depth 1, 4 or 5");
            var authored = new JObject();
            AddIfSet(authored, Reserve, value.ReserveCh2OMg);
            if (value.RelativeGrowthRatesPerDay != null) authored[Rates] = new JArray(value.RelativeGrowthRatesPerDay);
            AddIfSet(authored, Depth, value.SubdivisionDepth);
            AddIfSet(authored, Absorptance, value.ParAbsorptance);
            ValidateInitial(authored);
            foreach (string field in InitialFields.Where(field => field != "light_mode"))
                Replace(Initial, field, authored[field], "/initial/" + field);
        }

        static void AddIfSet<T>(JObject authored, string field, T? value) where T : struct
        {
            if (value.HasValue) authored[field] = new JValue(value.Value);
        }

        public ResearchDraftDay ReadDay(int dat)
        {
            CheckRange(dat, dat);
            var day = (JObject)Days[dat - 1];
            return new ResearchDraftDay(dat, (double)day[Temperature],
                ((JArray)day["intervals"]).Cast<JObject>().Select(ReadInterval),
                ((JArray)day["events"]).Cast<JObject>().Select(item =>
                    new ResearchDraftEvent(Text(item["kind"]), (long)item["organ_id"])));
        }

        static ResearchDraftInterval ReadInterval(JObject item) =>
            new ResearchDraftInterval((double)item["start_hour"], (double)item["end_hour"],
                (item["beams"] as JArray)?.Cast<JObject>().Select(ReadBeam) ?? Enumerable.Empty<ResearchDraftBeam>());

        static ResearchDraftBeam ReadBeam(JObject item)
        {
            var direction = (JArray)item["toward_light"];
            return new ResearchDraftBeam((double)direction[0], (double)direction[1], (double)direction[2],
                (double)item[BeamPar]);
        }

        public void ApplyForcing(int firstDay, int lastDay, double? meanTemperatureC,
            IEnumerable<ResearchDraftInterval> intervals)
        {
            RequireEditable();
            CheckRange(firstDay, lastDay);
            var authored = intervals == null ? null : new JArray(intervals.Select(WriteInterval));
            string firstPointer = DayPath(firstDay);
            if (meanTemperatureC.HasValue)
                Number(new JValue(meanTemperatureC.Value), firstPointer + "/" + Temperature);
            if (authored != null) ValidateIntervals(authored, firstPointer + "/intervals", GeometryLight);

            for (int day = firstDay; day <= lastDay; day++)
            {
                var target = (JObject)Days[day - 1];
                string path = DayPath(day);
                if (meanTemperatureC.HasValue)
                    Replace(target, Temperature, new JValue(meanTemperatureC.Value), path + "/" + Temperature);
                if (authored != null)
                    Replace(target, "intervals", authored.DeepClone(), path + "/intervals");
            }
        }

        static JObject WriteInterval(ResearchDraftInterval interval)
        {
            if (interval == null) throw Invalid("/intervals", "an interval is missing");
            var beams = new JArray();
            foreach (var beam in interval.Beams)
            {
                if (beam == null) throw Invalid("/beams", "a beam is missing");
                beams.Add(new JObject
                {
                    ["toward_light"] = new JArray(beam.X, beam.Y, beam.Z),
                    [BeamPar] = beam.NormalPar
                });
            }
            return new JObject
            {
                ["start_hour"] = interval.StartHour,
                ["end_hour"] = interval.EndHour,
                ["beams"] = beams
            };
        }

        public void SetEvents(int day, IEnumerable<ResearchDraftEvent> events)
        {
            RequireEditable();
            CheckRange(day, day);
            if (events == null) throw new ArgumentNullException(nameof(events));
            var authored = new JArray(events.Select(item => item == null ? (JToken)JValue.CreateNull()
                : new JObject { ["kind"] = item.Kind, ["organ_id"] = item.OrganId }));
            string pointer = DayPath(day) + "/events";
            ValidateEvents(authored, pointer);
            Replace((JObject)Days[day - 1], "events", authored, pointer);
        }

        public ResearchDraftProvenance ProvenanceAt(string pointer)
        {
            if (string.IsNullOrEmpty(pointer) || pointer[0] != '/')
                throw new ArgumentException("Enter an absolute scenario JSON Pointer.", nameof(pointer));
            if (AtPointer(_scenario, pointer) == null)
            {
                if (pointer.StartsWith("/initial/", StringComparison.Ordinal) &&
                    InitialFields.Contains(pointer.Substring("/initial/".Length)))
                    return new ResearchDraftProvenance(
                        "W4_FULL_PLANT_CONTRACT.md named transplant and reference optics", "D", Units(pointer),
                        "Native default resolved from twiggy35-inventory-v1.");
                return null;
            }
            JObject record = FindProvenance(pointer);
            return record == null ? null : new ResearchDraftProvenance(Text(record["origin"]),
                Text(record["confidence"]), Text(record["units"]), Text(record["description"]));
        }

        public bool MatchesCommittedPrefix(ResearchRun run, int eventDay)
        {
            if (run == null || IsReadOnly || eventDay < 1 || eventDay > Horizon ||
                run.Metadata.Format != ResearchRunImporter.PlantFormat || run.Metadata.ModelProfile != PlantProfile ||
                run.Metadata.ProfileVersion != ProfileVersion || run.Metadata.ParameterSet != NativeParameterSet ||
                run.Metadata.CommittedDay < eventDay - 1)
                return false;

            try { ResearchExecution.CheckBuild(JObject.Parse(run.Metadata.BuildIdentity), controlled: false); }
            catch (Exception error) when (error is JsonException || error is InvalidDataException || error is ArgumentException)
            { return false; }

            JObject embedded = run.EmbeddedScenario;
            if (!(embedded?["initial"] is JObject otherInitial) || !(embedded["days"] is JArray otherDays) ||
                otherDays.Count < eventDay - 1)
                return false;
            foreach (string field in InitialFields)
                if (!Equivalent(ResolvedInitial(Initial, field), ResolvedInitial(otherInitial, field))) return false;
            for (int index = 0; index < eventDay - 1; index++)
                if (!Equivalent(Days[index], otherDays[index])) return false;
            return true;
        }

        static JToken ResolvedInitial(JObject initial, string field)
        {
            if (initial[field] != null) return initial[field];
            switch (field)
            {
                case Reserve: return new JValue(0.0);
                case Rates: return new JArray(0, 0, 0, 0, 0);
                case "light_mode": return new JValue(GeometryLight);
                case Depth: return new JValue(1);
                case Absorptance: return new JValue(1.0);
                default: throw new ArgumentOutOfRangeException(nameof(field));
            }
        }

        // Reconcile structural edits against a snapshot of the old pointers. Array rows that survive
        // a move keep their descendants' evidence. Changed scalar fields receive explicit design records.
        void Replace(JObject parent, string name, JToken value, string pointer, string transferSha256 = null)
        {
            JToken original = parent[name];
            if (Equivalent(original, value)) return;

            var oldRecords = _provenance.Where(entry => Under(entry.Key, pointer))
                .ToDictionary(entry => entry.Key, entry => entry.Value, StringComparer.Ordinal);
            foreach (string key in oldRecords.Keys) _provenance.Remove(key);
            Reconcile(original, value, pointer, pointer, oldRecords, transferSha256);
            if (value == null) parent.Property(name)?.Remove();
            else parent[name] = value;
            IsModified = true;
        }

        void Reconcile(JToken previous, JToken next, string oldPath, string path,
            Dictionary<string, JObject> oldRecords, string transferSha256)
        {
            if (Equivalent(previous, next))
            {
                foreach (var record in oldRecords)
                    if (Under(record.Key, oldPath))
                        _provenance[path + record.Key.Substring(oldPath.Length)] = record.Value;
                if (oldPath != path)
                    LogChange(path, oldPath, "move", transferSha256);
                return;
            }

            if (previous != null && next != null &&
                (next is JObject || next is JArray) && oldRecords.TryGetValue(oldPath, out var aggregate))
                _provenance[path] = aggregate;

            if (next is JObject nextObject)
            {
                var oldObject = previous as JObject;
                foreach (var property in nextObject.Properties())
                {
                    string segment = "/" + Escape(property.Name);
                    Reconcile(oldObject?[property.Name], property.Value, oldPath + segment, path + segment,
                        oldRecords, transferSha256);
                }
                return;
            }

            if (next is JArray nextArray)
            {
                var oldArray = previous as JArray;
                int[] mapping = ArrayMapping(oldArray, nextArray, path);
                for (int i = 0; i < nextArray.Count; i++)
                {
                    int oldIndex = mapping[i];
                    string source = oldPath + "/" + Index(oldIndex >= 0 ? oldIndex : i);
                    Reconcile(oldIndex >= 0 ? oldArray[oldIndex] : null, nextArray[i], source, path + "/" + Index(i),
                        oldRecords, transferSha256);
                }
                if ((oldArray?.Count ?? 0) > mapping.Count(index => index >= 0))
                {
                    var retained = new HashSet<int>(mapping);
                    for (int i = 0; i < oldArray.Count; i++)
                        if (!retained.Contains(i))
                            LogChange(path, oldPath + "/" + Index(i), "remove-row", transferSha256);
                }
                return;
            }

            if (next != null)
            {
                _provenance[path] = new JObject
                {
                    ["origin"] = transferSha256 == null ? "Research draft editor" : "Explicit transfer from a frozen controlled preset",
                    ["confidence"] = "D",
                    ["units"] = Units(path),
                    ["description"] = previous == null ? $"Set {ScalarText(next)} explicitly."
                        : $"Changed from {ScalarText(previous)} to {ScalarText(next)}."
                };
            }
            LogChange(path, previous == null ? null : oldPath, next == null ? "omit" : "set", transferSha256);
        }

        static int[] ArrayMapping(JArray previous, JArray next, string path)
        {
            int[] mapping = Enumerable.Repeat(-1, next.Count).ToArray();
            if (previous == null) return mapping;
            bool rows = path.EndsWith("/events", StringComparison.Ordinal) ||
                path.EndsWith("/intervals", StringComparison.Ordinal) || path.EndsWith("/beams", StringComparison.Ordinal);
            if (!rows)
            {
                for (int i = 0; i < Math.Min(previous.Count, next.Count); i++) mapping[i] = i;
                return mapping;
            }

            var used = new bool[previous.Count];
            for (int i = 0; i < Math.Min(previous.Count, next.Count); i++)
                if (Equivalent(previous[i], next[i]))
                {
                    mapping[i] = i;
                    used[i] = true;
                }

            for (int i = 0; i < next.Count; i++)
            {
                if (mapping[i] >= 0) continue;
                for (int j = 0; j < previous.Count; j++)
                    if (!used[j] && Equivalent(previous[j], next[i]))
                    {
                        mapping[i] = j;
                        used[j] = true;
                        break;
                    }
            }

            // After exact moves, prefer a surviving row sharing fields even if a different row
            // was inserted or removed in the same edit. Equal matches favor the nearer old row.
            for (int i = 0; i < next.Count; i++)
            {
                if (mapping[i] >= 0 || !(next[i] is JObject revised)) continue;
                int best = -1;
                int bestScore = 0;
                for (int j = 0; j < previous.Count; j++)
                {
                    if (used[j] || !(previous[j] is JObject old)) continue;
                    int score = revised.Properties().Count(field => Equivalent(field.Value, old[field.Name]));
                    if (score > bestScore ||
                        (score == bestScore && best >= 0 && Math.Abs(i - j) < Math.Abs(i - best)))
                    {
                        best = j;
                        bestScore = score;
                    }
                }
                if (best >= 0)
                {
                    mapping[i] = best;
                    used[best] = true;
                }
            }

            if (previous.Count == next.Count)
            {
                // A replacement may retain unchanged fields. Match remaining rows in their original order.
                var unmatched = new Queue<int>(Enumerable.Range(0, previous.Count).Where(i => !used[i]));
                for (int i = 0; i < mapping.Length; i++)
                    if (mapping[i] < 0) mapping[i] = unmatched.Dequeue();
            }
            return mapping;
        }

        void LogChange(string path, string oldPath, string action, string transferSha256)
        {
            bool transferred = transferSha256 != null;
            var record = new JObject
            {
                ["action"] = action,
                ["pointer"] = path,
                ["units"] = Units(path),
                ["source_pointer"] = transferred ? path : oldPath
            };
            if (transferred) record["source_sha256"] = transferSha256;
            ((JArray)_lineage["changes"]).Add(record);
        }

        internal void TransferFrom(ResearchScenarioDraft preset, bool transferDepth, bool transferTemperature,
            bool transferLight, bool transferManagement)
        {
            RequireEditable();
            if (!preset.IsControlled || preset.Horizon != Horizon)
                throw Invalid("/days", "transfer requires a controlled preset with the same forcing horizon");
            if (transferDepth)
                TransferField(Initial, preset.Initial, Depth, "/initial/" + Depth, preset);
            for (int index = 0; index < Horizon; index++)
            {
                var target = (JObject)Days[index];
                var source = (JObject)preset.Days[index];
                string path = DayPath(index + 1);
                if (transferTemperature) TransferField(target, source, Temperature, path + "/" + Temperature, preset);
                if (transferLight) TransferField(target, source, "intervals", path + "/intervals", preset);
                if (transferManagement) TransferField(target, source, "events", path + "/events", preset);
            }
        }

        void TransferField(JObject target, JObject source, string name, string pointer, ResearchScenarioDraft preset)
        {
            ((JArray)_lineage["transfers"]).Add(new JObject
            {
                ["case_id"] = preset.CaseId,
                ["depth"] = preset.SubdivisionDepth,
                ["source_sha256"] = preset.SourceSha256,
                ["source_pointer"] = pointer,
                ["pointer"] = pointer,
                ["units"] = Units(pointer)
            });
            Replace(target, name, source[name].DeepClone(), pointer, preset.SourceSha256);
            IsModified = true;
        }

        JObject FindProvenance(string pointer)
        {
            while (pointer.Length > 0)
            {
                if (_provenance.TryGetValue(pointer, out var record)) return record;
                pointer = pointer.Substring(0, pointer.LastIndexOf('/'));
            }
            return null;
        }

        static bool Under(string field, string path) =>
            field == path || field.StartsWith(path + "/", StringComparison.Ordinal);

        static string Escape(string segment) => segment.Replace("~", "~0").Replace("/", "~1");

        static string ScalarText(JToken token) => token.Type == JTokenType.Float
            ? token.Value<double>().ToString("R", CultureInfo.InvariantCulture)
            : token.ToString(Formatting.None);

        static JToken AtPointer(JObject root, string pointer)
        {
            JToken value = root;
            foreach (string raw in pointer.Substring(1).Split('/'))
            {
                for (int i = 0; i < raw.Length; i++)
                    if (raw[i] == '~' && (i + 1 == raw.Length || (raw[i + 1] != '0' && raw[i + 1] != '1')))
                        return null;
                string segment = raw.Replace("~1", "/").Replace("~0", "~");
                if (value is JObject obj) value = obj[segment];
                else if (value is JArray rows && int.TryParse(segment, NumberStyles.None, CultureInfo.InvariantCulture,
                    out int index) && index >= 0 && index < rows.Count && Index(index) == segment)
                    value = rows[index];
                else return null;
            }
            return value;
        }

        static string Units(string path)
        {
            if (path == "/initial/" + Reserve) return "mg CH2O";
            if (Under(path, "/initial/" + Rates)) return "day^-1";
            if (path == "/initial/light_mode") return "dimensionless discriminator";
            if (path == "/initial/" + Depth) return "integer depth";
            if (path == "/initial/" + Absorptance) return "dimensionless fraction";
            if (path.Contains("/toward_light")) return "dimensionless direction vector";
            switch (path.Substring(path.LastIndexOf('/') + 1))
            {
                case Temperature: return "deg C";
                case "start_hour":
                case "end_hour": return "h";
                case BeamPar: return "umol photons m^-2 s^-1 on the normal plane";
                case "organ_id": return "stable organ ID";
                case "kind": return "opening event discriminator";
                case "intervals": return "hours and unit-coded beam records";
                case "events": return "ordered opening events and stable organ IDs";
                default: return "unit-coded fields";
            }
        }

        static bool Equivalent(JToken left, JToken right)
        {
            if (left == null || right == null) return left == right;
            if (left is JObject leftObject && right is JObject rightObject)
                return leftObject.Count == rightObject.Count &&
                    leftObject.Properties().All(field => Equivalent(field.Value, rightObject[field.Name]));
            if (left is JArray leftArray && right is JArray rightArray)
            {
                if (leftArray.Count != rightArray.Count) return false;
                for (int i = 0; i < leftArray.Count; i++)
                    if (!Equivalent(leftArray[i], rightArray[i])) return false;
                return true;
            }
            if (IsNumber(left) && IsNumber(right) && (left.Type == JTokenType.Float || right.Type == JTokenType.Float))
                return left.Value<double>().Equals(right.Value<double>());
            return JToken.DeepEquals(left, right);
        }

        internal static byte[] ReadBytes(string path)
        {
            using var input = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            long length = input.Length;
            if (length > ResearchExecutionScenario.MaximumBytes)
                throw Invalid("/file", "research input exceeds the 32 MiB scenario limit");
            using var buffer = new MemoryStream((int)length);
            var part = new byte[64 * 1024];
            int count;
            while ((count = input.Read(part, 0, part.Length)) != 0)
            {
                if (buffer.Length + count > ResearchExecutionScenario.MaximumBytes)
                    throw Invalid("/file", "research input exceeds the 32 MiB scenario limit");
                buffer.Write(part, 0, count);
            }
            return buffer.ToArray();
        }

        internal static string Digest(byte[] bytes)
        {
            using var stream = new MemoryStream(bytes, writable: false);
            return ResearchExecutionRuntime.Digest(stream);
        }

        static bool IsSha256(string text) => text?.Length == 64 &&
            text.All(ch => (ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f'));

        internal static JObject ParseObject(byte[] bytes, bool isScenario)
        {
            if (bytes.Length > ResearchExecutionScenario.MaximumBytes)
                throw Invalid("/file", "research input exceeds the 32 MiB scenario limit");
            try
            {
                using var stream = new MemoryStream(bytes, writable: false);
                using var text = new StreamReader(stream, new UTF8Encoding(true, true), false);
                using var json = new ResearchJson(new ResearchJsonText(text, CancellationToken.None), CancellationToken.None);
                if (!json.Read()) throw Invalid("/", "expected a UTF-8 JSON object");
                var result = new JObject();
                json.ObjectProperties(name =>
                {
                    bool records = isScenario ? name == "days" : name == "changes" || name == "transfers";
                    if (records)
                    {
                        var rows = new JArray();
                        json.ArrayItems(isScenario ? ResearchRunImporter.MaximumDays : 100_000, _ => rows.Add(json.Record()));
                        result.Add(name, rows);
                    }
                    else result.Add(name, json.Token(name));
                });
                if (json.Read()) throw Invalid("/", "unexpected trailing content after JSON object");
                return result;
            }
            catch (Exception error) when (error is JsonException || error is DecoderFallbackException)
            {
                throw new InvalidDataException("Expected strict UTF-8 research JSON. " + error.Message, error);
            }
        }

        static void ValidateScenario(JObject root)
        {
            string format = Text(root["format"]);
            bool controlled = format == ResearchExecutionScenario.ControlledFormat;
            if (!controlled && format != ResearchExecutionScenario.PlantFormat)
                throw Invalid("/format", "choose a W4 whole-plant or controlled scenario");

            string[] plantFields = { "format", "model_profile", "parameter_set", "initial", "days", "provenance" };
            Fields(root, "", controlled
                ? plantFields.Concat(new[] { "case_id", "demand_rule", "source_rule" }).ToArray()
                : plantFields);
            var profile = Object(root["model_profile"], "/model_profile", "id", "version");
            string expectedProfile = controlled ? "twiggy-red-controlled-comparison" : PlantProfile;
            if (Text(profile["id"]) != expectedProfile || Integer(profile["version"], "/model_profile/version") != 1)
                throw Invalid("/model_profile", "requires the matching Twiggy Red v1 profile");
            if (Text(root["parameter_set"]) != NativeParameterSet)
                throw Invalid("/parameter_set", "requires " + NativeParameterSet);

            if (!(root["initial"] is JObject initial)) throw Invalid("/initial", "expected an object");
            foreach (var field in initial.Properties())
                if (!InitialFields.Contains(field.Name))
                    throw Invalid("/initial/" + Escape(field.Name), "unknown field");
            if (controlled) Fields(initial, "/initial", InitialFields);
            ValidateInitial(initial);
            string lightMode = Text(initial["light_mode"]) ?? GeometryLight;

            var days = Array(root["days"], "/days");
            if (controlled && (days.Count != 80 || lightMode != GeometryLight ||
                !new[] { 1, 4, 5 }.Contains((int)initial[Depth]) ||
                string.IsNullOrEmpty(Text(root["case_id"])) ||
                string.IsNullOrEmpty(Text(root["demand_rule"])) || string.IsNullOrEmpty(Text(root["source_rule"]))))
                throw Invalid("/format", "controlled scenarios require selectors, 80 days, and geometry depth 1, 4 or 5");
            for (int i = 0; i < days.Count; i++)
            {
                string path = DayPath(i + 1);
                var day = Object(days[i], path, "day", Temperature, "events", "intervals");
                if (Integer(day["day"], path + "/day") != i + 1)
                    throw Invalid(path + "/day", "DATs must be consecutive from 1");
                Number(day[Temperature], path + "/" + Temperature);
                ValidateEvents(Array(day["events"], path + "/events"), path + "/events");
                ValidateIntervals(Array(day["intervals"], path + "/intervals"), path + "/intervals", lightMode);
            }

            ValidateProvenance(root, initial, days);
        }

        static void ValidateInitial(JObject initial)
        {
            if (initial[Reserve] != null && Number(initial[Reserve], "/initial/" + Reserve) < 0)
                throw Invalid("/initial/" + Reserve, "expected nonnegative reserve in mg CH2O");
            if (initial[Rates] != null)
            {
                string path = "/initial/" + Rates;
                var rates = Array(initial[Rates], path);
                if (rates.Count != 5) throw Invalid(path, "expected five chronological rates");
                for (int i = 0; i < rates.Count; i++)
                    if (Number(rates[i], path + "/" + Index(i)) < 0)
                        throw Invalid(path + "/" + Index(i), "expected nonnegative growth rate in day^-1");
            }
            if (initial["light_mode"] != null && Text(initial["light_mode"]) != GeometryLight &&
                Text(initial["light_mode"]) != "prescribed-absorbed")
                throw Invalid("/initial/light_mode", "unsupported light mode");
            if (initial[Depth] != null && Integer(initial[Depth], "/initial/" + Depth) > 8)
                throw Invalid("/initial/" + Depth, "expected a native integer depth from 0 through 8");
            if (initial[Absorptance] != null)
            {
                double absorptance = Number(initial[Absorptance], "/initial/" + Absorptance);
                if (absorptance < 0 || absorptance > 1)
                    throw Invalid("/initial/" + Absorptance, "expected an absorptance fraction within 0–1");
            }
        }

        static void ValidateEvents(JArray events, string pointer)
        {
            for (int i = 0; i < events.Count; i++)
            {
                string path = pointer + "/" + Index(i);
                var row = Object(events[i], path, "kind", "organ_id");
                if (!EventKinds.Contains(Text(row["kind"])))
                    throw Invalid(path + "/kind", "use prune_leaf, thin_fruit or harvest_ripe_fruit");
                if (Integer(row["organ_id"], path + "/organ_id") == 0)
                    throw Invalid(path + "/organ_id", "expected a positive stable organ ID");
            }
        }

        static void ValidateIntervals(JArray intervals, string pointer, string mode)
        {
            double previousEnd = 0;
            bool geometry = mode == GeometryLight;
            string opticalRows = geometry ? "beams" : "patches";
            for (int i = 0; i < intervals.Count; i++)
            {
                string path = pointer + "/" + Index(i);
                var interval = Object(intervals[i], path, "start_hour", "end_hour", opticalRows);
                double start = Number(interval["start_hour"], path + "/start_hour");
                double end = Number(interval["end_hour"], path + "/end_hour");
                if (start < previousEnd)
                    throw Invalid(path + "/start_hour", "intervals must start at zero or later and stay ordered without overlap");
                if (end <= start || end > 24)
                    throw Invalid(path + "/end_hour", "interval end must follow its start and stay within 24 hours");
                previousEnd = end;

                string rowsPath = path + "/" + opticalRows;
                var rows = Array(interval[opticalRows], rowsPath);
                for (int j = 0; j < rows.Count; j++)
                {
                    string rowPath = rowsPath + "/" + Index(j);
                    if (geometry) ValidateBeam(rows[j], rowPath);
                    else ValidatePatch(rows[j], rowPath);
                }
            }
        }

        static void ValidateBeam(JToken token, string path)
        {
            var beam = Object(token, path, "toward_light", BeamPar);
            string toward = path + "/toward_light";
            var vector = Array(beam["toward_light"], toward);
            if (vector.Count != 3) throw Invalid(toward, "expected three direction components");
            double x = Number(vector[0], toward + "/0");
            double y = Number(vector[1], toward + "/1");
            double z = Number(vector[2], toward + "/2");
            if (x == 0 && y == 0 && z == 0) throw Invalid(toward, "expected a nonzero direction");
            if (Number(beam[BeamPar], path + "/" + BeamPar) < 0)
                throw Invalid(path + "/" + BeamPar, "expected nonnegative normal-plane PAR");
        }

        static void ValidatePatch(JToken token, string path)
        {
            string[] ids = { "leaf_id", "patch_id", "facet_id", "child_path" };
            const string area = "active_area_m2";
            const string par = "absorbed_par_umol_photons_m2_s";
            var patch = Object(token, path, ids.Concat(new[] { area, par }).ToArray());
            foreach (string field in ids) Integer(patch[field], path + "/" + field);
            Number(patch[area], path + "/" + area);
            Number(patch[par], path + "/" + par);
        }

        static void ValidateProvenance(JObject scenario, JObject initial, JArray days)
        {
            if (!(scenario["provenance"] is JObject provenance))
                throw Invalid("/provenance", "expected an object");
            foreach (var field in provenance.Properties())
            {
                string path = "/provenance/" + Escape(field.Name);
                if (!field.Name.StartsWith("/", StringComparison.Ordinal) || AtPointer(scenario, field.Name) == null)
                    throw Invalid(path, "provenance pointer must address a scenario field");
                var record = Object(field.Value, path, "origin", "confidence", "units", "description");
                foreach (string attribute in new[] { "origin", "confidence", "units", "description" })
                    if (string.IsNullOrWhiteSpace(Text(record[attribute])))
                        throw Invalid(path + "/" + attribute, "expected nonempty provenance text");
                string confidence = Text(record["confidence"]);
                if (!(new[] { "M", "E", "D", "?", "[M]", "[E]", "[D]", "[?]" }).Contains(confidence))
                    throw Invalid(path + "/confidence", "unknown provenance confidence");
            }

            RequireResolvedProvenance(initial, "/initial", provenance, null);
            RequireResolvedProvenance(days, "/days", provenance, null);
        }

        static void RequireResolvedProvenance(JToken node, string path, JObject provenance, string inherited)
        {
            string confidence = Text(provenance[path]?["confidence"]) ?? inherited;
            if (IsNumber(node) && (confidence == null || confidence == "?" || confidence == "[?]"))
                throw Invalid(path, "numeric input requires resolved native provenance");
            if (node is JObject obj)
                foreach (var field in obj.Properties())
                    RequireResolvedProvenance(field.Value, path + "/" + Escape(field.Name), provenance, confidence);
            if (node is JArray rows)
                for (int i = 0; i < rows.Count; i++)
                    RequireResolvedProvenance(rows[i], path + "/" + Index(i), provenance, confidence);
        }

        static JObject Object(JToken token, string path, params string[] fields)
        {
            if (!(token is JObject obj)) throw Invalid(path, "expected an object");
            Fields(obj, path, fields);
            return obj;
        }

        static void Fields(JObject obj, string path, string[] fields)
        {
            foreach (string name in fields)
                if (obj[name] == null) throw Invalid(path + "/" + name, "required field is missing");
            foreach (var field in obj.Properties())
                if (!fields.Contains(field.Name)) throw Invalid(path + "/" + Escape(field.Name), "unknown native field");
        }

        static JArray Array(JToken token, string path) =>
            token as JArray ?? throw Invalid(path, "expected an array");

        static bool IsNumber(JToken token) => token?.Type == JTokenType.Float || token?.Type == JTokenType.Integer;

        static double Number(JToken token, string path)
        {
            if (!IsNumber(token)) throw Invalid(path, "expected a finite number");
            double number = token.Value<double>();
            if (double.IsNaN(number) || double.IsInfinity(number)) throw Invalid(path, "expected a finite number");
            return number;
        }

        static long Integer(JToken token, string path)
        {
            if (token?.Type == JTokenType.Integer &&
                uint.TryParse(token.ToString(Formatting.None), NumberStyles.None, CultureInfo.InvariantCulture, out uint value))
                return value;
            throw Invalid(path, "expected an unsigned 32-bit integer");
        }

        void RequireEditable()
        {
            if (IsReadOnly)
                throw new InvalidOperationException("The selected scenario is read-only. Start a separate whole-plant draft to edit it.");
        }

        void CheckRange(int firstDay, int lastDay)
        {
            if (firstDay < 1 || lastDay < firstDay || lastDay > Horizon)
                throw new ArgumentOutOfRangeException(nameof(firstDay), $"Choose an ordered DAT range within 1–{Horizon}.");
        }

        static string DayPath(int day) => "/days/" + Index(day - 1);
        static string Index(int index) => index.ToString(CultureInfo.InvariantCulture);
        static string Text(JToken token) => token?.Type == JTokenType.String ? (string)token : null;

        static InvalidDataException Invalid(string pointer, string explanation)
        {
            const string dayPrefix = "/days/";
            if (pointer.StartsWith(dayPrefix, StringComparison.Ordinal))
            {
                string index = pointer.Substring(dayPrefix.Length).Split('/')[0];
                if (int.TryParse(index, NumberStyles.None, CultureInfo.InvariantCulture, out int zeroBased))
                    return new InvalidDataException($"DAT {zeroBased + 1} ({pointer}): {explanation}.");
            }
            return new InvalidDataException($"{pointer}: {explanation}.");
        }
    }
}
