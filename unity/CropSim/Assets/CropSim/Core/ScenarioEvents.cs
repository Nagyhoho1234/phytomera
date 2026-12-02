using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    public enum ScenarioEventPhase { StartOfDay, EndOfDay }
    public enum ScenarioEventAction { Top, Prune, Harvest }

    /// <summary>A submitted event. Organ targets carry an exact stable ID from the native graph.</summary>
    public sealed class ScenarioEvent
    {
        public string Id { get; }
        public int Day { get; }
        public ScenarioEventPhase Phase { get; }
        public ScenarioEventAction Action { get; }
        public uint? OrganId { get; }
        public string TargetKind => OrganId.HasValue ? "organ" : "primary_shoot";
        public string TargetLabel => OrganId.HasValue ? "Organ " + OrganId.Value.ToString(CultureInfo.InvariantCulture) : "Primary shoot";

        public ScenarioEvent(string id, int day, ScenarioEventPhase phase, ScenarioEventAction action, uint? organId = null)
        {
            if (!ScenarioModel.IsValidId(id)) throw new FormatException("Event ID must start with an ASCII letter or digit and use only letters, digits, dot, underscore or hyphen.");
            if (day < 1 || day > ScenarioModel.MaximumDay) throw new FormatException("Event day must be an integer from 1 to 5000.");
            if (phase != ScenarioEventPhase.StartOfDay && phase != ScenarioEventPhase.EndOfDay) throw new FormatException("Choose a supported event phase.");
            switch (action)
            {
                case ScenarioEventAction.Top:
                    if (phase != ScenarioEventPhase.StartOfDay || organId.HasValue)
                        throw new FormatException("Topping requires the primary shoot at the start of day.");
                    break;
                case ScenarioEventAction.Prune:
                    if (!organId.HasValue || organId.Value == 0) throw new FormatException("Pruning requires a positive stable organ ID.");
                    break;
                case ScenarioEventAction.Harvest:
                    if (phase != ScenarioEventPhase.EndOfDay || !organId.HasValue || organId.Value == 0)
                        throw new FormatException("Harvest requires a positive stable fruit organ ID at the end of day.");
                    break;
                default: throw new FormatException("Choose a supported event action.");
            }
            Id = id;
            Day = day;
            Phase = phase;
            Action = action;
            OrganId = organId;
        }

        internal JObject ToJson()
        {
            var target = new JObject { ["kind"] = TargetKind };
            if (OrganId.HasValue) target["id"] = OrganId.Value;
            return new JObject
            {
                ["id"] = Id,
                ["day"] = Day,
                ["phase"] = Phase == ScenarioEventPhase.StartOfDay ? "start_of_day" : "end_of_day",
                ["action"] = Action.ToString().ToLowerInvariant(),
                ["target"] = target
            };
        }
    }

    public readonly struct ScenarioGraphTarget
    {
        internal ScenarioGraphTarget(uint id, string organType)
        {
            Id = id;
            OrganType = organType;
        }

        public uint Id { get; }
        public string OrganType { get; }
        public string Label => Id.ToString(CultureInfo.InvariantCulture) + " · " + OrganType;
    }

    /// <summary>A read-only target preview from one committed native frame and its submitted inputs.</summary>
    public sealed class ScenarioManagementPreview
    {
        readonly string _runInput;
        readonly int _lastStoredDay;
        readonly JObject _snapshot;

        public ScenarioManagementPreview(string runInput, string snapshot, int lastStoredDay)
        {
            _runInput = runInput;
            _snapshot = JObject.Parse(snapshot);
            _lastStoredDay = lastStoredDay;
        }

        public int Day => _snapshot.Value<int>("day");

        public int EventDay(ScenarioModel draft, ScenarioEventPhase phase)
        {
            if (!draft.MatchesPlaybackInput(_runInput)) throw new FormatException("Run this draft before using playback targets. Changed inputs can change organ IDs.");
            if (_snapshot.Value<string>("crop") != "tomato") throw new FormatException("Playback targets require a tomato run.");
            int day = phase == ScenarioEventPhase.StartOfDay ? Day + 1 : Day;
            if (day < 1 || day > _lastStoredDay || phase == ScenarioEventPhase.StartOfDay && _snapshot["lifecycle"]?.Value<bool>("terminal") == true)
                throw new FormatException("Select a stored day with a matching event phase in the run.");
            return day;
        }

        public ScenarioEvent ExploratoryTopping(ScenarioModel draft)
        {
            int day = EventDay(draft, ScenarioEventPhase.StartOfDay);
            if (!LiveOrgans().Any(organ => organ.Value<string>("type") == "stem" && organ.Value<uint>("parent") == 0))
                throw new FormatException("Select a stored tomato day with an emerged primary stem.");
            var ids = new HashSet<string>(draft.ScheduledEvents.Select(entry => entry.Id), StringComparer.Ordinal);
            string baseId = "exploratory-top-" + day.ToString(CultureInfo.InvariantCulture);
            string id = baseId;
            for (int suffix = 2; ids.Contains(id); suffix++) id = baseId + "-" + suffix.ToString(CultureInfo.InvariantCulture);
            return new ScenarioEvent(id, day, ScenarioEventPhase.StartOfDay, ScenarioEventAction.Top);
        }

        public IReadOnlyList<ScenarioGraphTarget> InspectOrgans(ScenarioModel draft, ScenarioEventPhase phase, ScenarioEventAction action)
        {
            EventDay(draft, phase);
            var live = LiveOrgans().ToDictionary(organ => organ.Value<uint>("id"));
            bool Eligible(JObject organ)
            {
                string kind = organ.Value<string>("type");
                if (action == ScenarioEventAction.Prune) return kind == "leaf" || kind == "cotyledon" || kind == "inflorescence";
                return action == ScenarioEventAction.Harvest && phase == ScenarioEventPhase.EndOfDay
                    && kind == "fruit" && organ.Value<double>("maturity") >= 1.0 - 1e-9 && live.ContainsKey(organ.Value<uint>("parent"));
            }
            return live.Values.Where(Eligible).Select(organ => new ScenarioGraphTarget(organ.Value<uint>("id"), organ.Value<string>("type")))
                .OrderBy(target => target.Id).ToArray();
        }

        IEnumerable<JObject> LiveOrgans() => (_snapshot["organs"] as JArray ?? new JArray()).Children<JObject>()
            .Where(organ => !organ.Value<bool>("removed") && !organ.Value<bool>("harvested"));

        public static IReadOnlyList<string> AppliedEvents(JToken snapshotEvents)
        {
            if (!(snapshotEvents is JArray rows)) return Array.Empty<string>();
            return rows.Children<JObject>().Where(entry => entry.Value<string>("kind") == "management").Select(entry =>
            {
                var target = entry["target"] as JObject;
                string targetLabel = target?.Value<string>("kind") == "organ" ? "organ " + target["id"] : "primary shoot";
                string phase = entry.Value<string>("phase") == "start_of_day" ? "start of day" : "end of day";
                return entry.Value<string>("id") + " · " + phase + " · " + entry.Value<string>("action") + " " + targetLabel;
            }).ToArray();
        }
    }

    public sealed partial class ScenarioModel
    {
        const string EventsPointer = "/management/events";

        public IReadOnlyList<ScenarioEvent> ScheduledEvents => ReadEvents(_spec["management"]?["events"]);

        void ValidateManagement(JObject management)
        {
            if (RunSpecVersion == 1) Fields(management, "/management", "termination_day", "first_harvest_day");
            else Fields(management, "/management", "termination_day", "first_harvest_day", "events");
            foreach (string field in new[] { "termination_day", "first_harvest_day" })
                if (management[field] != null) Integer(management[field], "/management/" + field, 0, MaximumDay);
            ValidateSchedule(ReadEvents(management["events"]));
        }

        void ValidateSchedule(IReadOnlyList<ScenarioEvent> events)
        {
            // Template and set resolution may provide an earlier native hard horizon.
            int limit = Math.Min(MaximumDays ?? MaximumDay, ManagementDay > 0 ? ManagementDay.Value : MaximumDay);
            var ids = new HashSet<string>(StringComparer.Ordinal);
            var targets = new HashSet<(int, uint)>();
            bool primaryTop = false;
            foreach (var entry in events)
            {
                if (entry == null) throw new FormatException("Scheduled events must be defined.");
                if (!ids.Add(entry.Id)) throw new FormatException("Duplicate scheduled event ID " + entry.Id + ".");
                if (entry.Day > limit) throw new FormatException("Event " + entry.Id + " falls after the draft's day " + limit + " hard bound.");
                if (entry.OrganId is uint organId && !targets.Add((entry.Day, organId)))
                    throw new FormatException("Only one event may target organ " + organId + " on day " + entry.Day + ".");
                if (entry.Action == ScenarioEventAction.Top)
                {
                    if (primaryTop) throw new FormatException("Schedule only one primary shoot topping.");
                    primaryTop = true;
                }
            }
        }

        static IReadOnlyList<ScenarioEvent> ReadEvents(JToken schedule)
        {
            if (schedule == null) return Array.Empty<ScenarioEvent>();
            if (!(schedule is JArray rows)) throw new FormatException(EventsPointer + " must be an array.");
            return rows.Select((row, index) => ReadEvent(row, EventsPointer + "/" + index)).ToArray();
        }

        static ScenarioEvent ReadEvent(JToken token, string path)
        {
            var obj = Object(token, path);
            Fields(obj, path, "id", "day", "phase", "action", "target");
            Text(obj["id"], path + "/id");
            int day = Integer(obj["day"] ?? JValue.CreateNull(), path + "/day", 1, MaximumDay);
            OneOf(obj["phase"] ?? JValue.CreateNull(), path + "/phase", "start_of_day", "end_of_day");
            var phase = obj.Value<string>("phase") == "start_of_day" ? ScenarioEventPhase.StartOfDay : ScenarioEventPhase.EndOfDay;
            OneOf(obj["action"] ?? JValue.CreateNull(), path + "/action", "top", "prune", "harvest");
            string actionLabel = obj.Value<string>("action");
            var action = actionLabel == "top" ? ScenarioEventAction.Top : actionLabel == "prune" ? ScenarioEventAction.Prune : ScenarioEventAction.Harvest;
            var target = Object(obj["target"], path + "/target");
            OneOf(target["kind"] ?? JValue.CreateNull(), path + "/target/kind", "primary_shoot", "organ");
            uint? organId = null;
            if (target.Value<string>("kind") == "organ")
            {
                Fields(target, path + "/target", "kind", "id");
                ulong id = Unsigned(target["id"], path + "/target/id", 1);
                if (id > uint.MaxValue) throw new FormatException(path + "/target/id must be from 1 to 4294967295.");
                organId = (uint)id;
            }
            else Fields(target, path + "/target", "kind");
            return new ScenarioEvent(obj.Value<string>("id"), day, phase, action, organId);
        }

        /// <summary>Replaces the submitted schedule atomically and preserves provenance by stable event ID.</summary>
        public void SetScheduledEvents(IEnumerable<ScenarioEvent> events)
        {
            if (events == null) throw new ArgumentNullException(nameof(events));
            var incoming = events.ToArray();
            if (incoming.Length > 0 && Crop != null && Crop != "tomato")
                throw new FormatException("Scheduled management is available for tomato.");
            ValidateSchedule(incoming);

            var previous = _spec["management"]?["events"] as JArray;
            if (previous == null && incoming.Length == 0) return;
            var replacement = new JArray(incoming.Select(e => e.ToJson()));
            if (JToken.DeepEquals(previous, replacement)) return;
            if (RunSpecVersion == 1) Set("run_spec_version", 2);

            var existing = previous ?? new JArray();
            var oldById = existing.Children<JObject>().ToDictionary(row => row.Value<string>("id"), StringComparer.Ordinal);
            var newIndices = incoming.Select((entry, index) => (entry, index)).ToDictionary(pair => pair.entry.Id, pair => pair.index, StringComparer.Ordinal);
            var info = GetOrCreate("scenario_info");
            if (info["id"] == null) info["id"] = "custom-scenario";
            var evidence = info["evidence"] as JArray ?? (JArray)(info["evidence"] = new JArray());
            RebaseEventEvidence(evidence, existing, replacement, newIndices);

            GetOrCreate("management")["events"] = replacement;
            for (int i = 0; i < replacement.Count; i++)
            {
                var row = (JObject)replacement[i];
                string path = EventPath(i);
                if (!oldById.TryGetValue(row.Value<string>("id"), out var oldRow))
                    AddEvidence(evidence, path, "Exploratory scheduled management input [D].");
                else
                    foreach (var field in row.Properties())
                        if (!JToken.DeepEquals(oldRow[field.Name], field.Value))
                            AddEvidence(evidence, path + "/" + field.Name, "Editor-selected scheduled management input [D].");
            }
        }

        static void RebaseEventEvidence(JArray evidence, JArray previous, JArray replacement, IReadOnlyDictionary<string, int> newIndices)
        {
            foreach (var entry in evidence.ToArray())
            {
                string path = entry.Value<string>("path");
                if (path == "/management" || path == EventsPointer) { entry.Remove(); continue; }
                if (!path.StartsWith(EventsPointer + "/", StringComparison.Ordinal)) continue;

                string suffix = path.Substring(EventsPointer.Length + 1);
                int slash = suffix.IndexOf('/');
                string first = slash == -1 ? suffix : suffix.Substring(0, slash);
                int index = int.Parse(first, Invariant); // Existing evidence has already passed JSON pointer validation.
                string field = slash == -1 ? null : suffix.Substring(slash + 1);
                var oldEntry = previous[index];
                if (!newIndices.TryGetValue(oldEntry.Value<string>("id"), out int newIndex)) { entry.Remove(); continue; }
                var newEntry = replacement[newIndex];
                var oldValue = field == null ? oldEntry : PointerTarget(oldEntry, field);
                var newValue = field == null ? newEntry : PointerTarget(newEntry, field);
                if (JToken.DeepEquals(oldValue, newValue)) entry["path"] = EventPath(newIndex) + (field == null ? "" : "/" + field);
                else entry.Remove();
            }
        }

        static string EventPath(int index) => EventsPointer + "/" + index.ToString(Invariant);

        internal bool MatchesPlaybackInput(string inputJson)
        {
            if (string.IsNullOrEmpty(inputJson)) return false;
            JObject saved;
            using (var reader = new JsonTextReader(new StringReader(inputJson)) { DateParseHandling = DateParseHandling.None })
                saved = JObject.Load(reader);
            if (saved["run_spec_version"] == null) return false;
            var draft = (JObject)_spec.DeepClone();
            draft["template"] = ResolveTemplate();
            foreach (var spec in new[] { saved, draft })
            {
                spec.Remove("scenario_info");
                spec.Remove("run_spec_version");
                var management = spec["management"] as JObject;
                if (management?["events"] is JArray events && events.Count == 0) management.Remove("events");
                if (management?.Count == 0) spec.Remove("management");
            }
            return JToken.DeepEquals(draft, saved);
        }
    }
}
