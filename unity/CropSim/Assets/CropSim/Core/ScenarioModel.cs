using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    public enum ScenarioForcing { Constant, DailyWeather, DailyTemperature, CsvWeather, Seasonal }

    /// <summary>Editable scenario inputs. The original document supplies fields outside the editor's controls.</summary>
    public sealed partial class ScenarioModel
    {
        public const int MaximumDay = 5000;
        public const string Par = "par_mj_m2_day", GlobalRadiation = "radiation_mj_m2_day";
        public const string Water = "water_stress", Nitrogen = "nitrogen_stress";
        static readonly string[] Crops = { "tomato", "maize", "potato" };
        static readonly string[] TomatoOptions = { "growth_habit", "side_shoot_removal", "leaf_removal", "topping", "truss_limit", "harvest" };
        static readonly string[] PotatoOptions = { "propagule", "maturity_class" };
        static readonly string[] OrganGroups = { "shoot", "leaves", "inflorescence", "fruit", "storage", "roots" };
        static readonly string[] ForcingNumbers = { "temperature", Par, GlobalRadiation, "ground_area_m2", Water, Nitrogen, "amplitude", "peak_day" };
        static readonly string[] ScheduleFields = { "mode", "daily_weather", "daily_temperature", "weather_file", "weather_hash", "amplitude", "peak_day" };
        static readonly string[] WeatherColumns = { "day", "temperature", Par, GlobalRadiation, Water, Nitrogen, "date" };
        static readonly string[] Profiles = { "botanical", "fractal-anchored", "reduced-dm" };
        static readonly string[] Variants = { "B", "F", "S" };
        static readonly Regex PointerPattern = new Regex(@"\A(/([^~/]|~[01])*)+\z");
        static readonly Regex IdPattern = new Regex(@"\A[A-Za-z0-9][A-Za-z0-9._-]*\z");
        static readonly Regex PhysicalPagePattern = new Regex(@"\A[A-Za-z0-9]+(-[A-Za-z0-9]+)*:p[1-9][0-9]*(-[1-9][0-9]*)?\z");
        static readonly Regex JsonLexeme = new Regex(@"\G[ \t\r\n]*(?<token>""(?:[^""\\\x00-\x1f]|\\(?:[""\\/bfnrt]|u[0-9a-fA-F]{4}))*""|[{}\[\]:,]|(?:null|true|false|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)(?=[ \t\r\n,\]}]|\z))");
        static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;
        readonly JObject _spec;
        readonly string _templateDirectory;

        ScenarioModel(JObject spec, string templateDirectory)
        {
            _spec = spec;
            _templateDirectory = templateDirectory;
            Validate();
        }

        public static ScenarioModel Create(string template, string paramset = null, string profile = "botanical", ulong seed = 42)
        {
            var spec = new JObject
            {
                ["run_spec_version"] = 1, ["template"] = template,
                ["model_profile"] = new JObject { ["id"] = profile, ["version"] = ProfileVersion(profile) }, ["seed"] = seed
            };
            if (!string.IsNullOrEmpty(paramset)) spec["paramset"] = paramset;
            return new ScenarioModel(spec, null);
        }

        public static ScenarioModel Parse(string json, string templateDirectory = null)
        {
            if (json == null) throw new ArgumentNullException(nameof(json));
            ValidateJsonLexemes(json);
            try
            {
                using (var reader = new JsonTextReader(new StringReader(json)) { DateParseHandling = DateParseHandling.None })
                {
                    var spec = JObject.Load(reader, new JsonLoadSettings { DuplicatePropertyNameHandling = DuplicatePropertyNameHandling.Error });
                    if (reader.Read()) throw new FormatException("Unexpected content after the scenario object.");
                    return new ScenarioModel(spec, templateDirectory);
                }
            }
            catch (JsonException cause) { throw new FormatException("Invalid scenario JSON. " + cause.Message, cause); }
        }

        static void ValidateJsonLexemes(string json)
        {
            // Json.NET also reads comments, unquoted keys, hexadecimal/octal numbers and trailing commas.
            char previous = '\0';
            for (int position = 0; position < json.Length;)
            {
                var match = JsonLexeme.Match(json, position);
                if (!match.Success)
                {
                    while (position < json.Length && " \t\r\n".Contains(json[position])) position++;
                    if (position == json.Length) return;
                    throw new FormatException("Invalid JSON token near character " + (position + 1) + ".");
                }
                char token = json[match.Groups["token"].Index];
                if (previous == ',' && (token == '}' || token == ']')) throw new FormatException("JSON does not allow trailing commas.");
                previous = token;
                position += match.Length;
            }
        }

        public static ScenarioModel LoadFile(string path)
        {
            string fullPath = Path.GetFullPath(path);
            return Parse(File.ReadAllText(fullPath), Path.GetDirectoryName(fullPath));
        }

        public string ToJson() => _spec.ToString(Formatting.Indented);

        public void SaveFile(string path)
        {
            Validate();
            string fullPath = Path.GetFullPath(path);
            var copy = (JObject)_spec.DeepClone();
            if (!Path.IsPathRooted(Template) && !string.Equals(_templateDirectory, Path.GetDirectoryName(fullPath), StringComparison.Ordinal))
            {
                copy["template"] = Path.GetRelativePath(Path.GetDirectoryName(fullPath), ResolveTemplate());
                string folder = Path.GetDirectoryName(fullPath);
                if (copy["hourly_weather_file"]?.Type == JTokenType.String && !Path.IsPathRooted(copy.Value<string>("hourly_weather_file")))
                    copy["hourly_weather_file"] = Path.GetRelativePath(folder, ResolveAgainst(copy.Value<string>("hourly_weather_file")));
                if (copy["daily_field_weather_file"]?.Type == JTokenType.String && !Path.IsPathRooted(copy.Value<string>("daily_field_weather_file")))
                    copy["daily_field_weather_file"] = Path.GetRelativePath(folder, ResolveAgainst(copy.Value<string>("daily_field_weather_file")));
                if (copy["yield"]?["params"]?.Type == JTokenType.String && !Path.IsPathRooted(copy["yield"].Value<string>("params")))
                    copy["yield"]["params"] = Path.GetRelativePath(folder, ResolveAgainst(copy["yield"].Value<string>("params")));
                if (copy["yield"]?["soil"]?.Type == JTokenType.String && !Path.IsPathRooted(copy["yield"].Value<string>("soil")))
                    copy["yield"]["soil"] = Path.GetRelativePath(folder, ResolveAgainst(copy["yield"].Value<string>("soil")));
            }
            string temporary = fullPath + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                File.WriteAllText(temporary, copy.ToString(Formatting.Indented));
                if (File.Exists(fullPath)) File.Replace(temporary, fullPath, null);
                else File.Move(temporary, fullPath);
            }
            finally { if (File.Exists(temporary)) File.Delete(temporary); }
        }

        string ResolveAgainst(string path) => Path.IsPathRooted(path) ? path : Path.GetFullPath(Path.Combine(_templateDirectory ?? Directory.GetCurrentDirectory(), path));

        void ResolveSidecars(JObject copy)
        {
            if (copy["hourly_weather_file"]?.Type == JTokenType.String) copy["hourly_weather_file"] = ResolveAgainst(copy.Value<string>("hourly_weather_file"));
            if (copy["daily_field_weather_file"]?.Type == JTokenType.String) copy["daily_field_weather_file"] = ResolveAgainst(copy.Value<string>("daily_field_weather_file"));
            if (copy["yield"]?["params"]?.Type == JTokenType.String) copy["yield"]["params"] = ResolveAgainst(copy["yield"].Value<string>("params"));
            if (copy["yield"]?["soil"]?.Type == JTokenType.String) copy["yield"]["soil"] = ResolveAgainst(copy["yield"].Value<string>("soil"));
        }

        string ResolveTemplate() => Path.GetFullPath(Path.Combine(_templateDirectory ?? Directory.GetCurrentDirectory(), Template));

        public ScenarioRunRequest PrepareRun(int? requestedDay = null)
        {
            Validate();
            if (requestedDay.HasValue && (requestedDay < 0 || requestedDay > MaximumDay))
                throw new FormatException("Requested day must be an integer from 0 to 5000.");
            var copy = (JObject)_spec.DeepClone();
            copy["template"] = ResolveTemplate();
            ResolveSidecars(copy);
            return new ScenarioRunRequest(copy.ToString(Formatting.None), requestedDay);
        }

        public string Template => _spec.Value<string>("template");
        public int RunSpecVersion => _spec.Value<int>("run_spec_version");
        public string Crop => Crops.FirstOrDefault(crop => string.Equals(crop, Path.GetFileNameWithoutExtension(Template), StringComparison.OrdinalIgnoreCase));
        public string Paramset => _spec.Value<string>("paramset") ?? "";
        public string Profile => _spec["model_profile"]?.Value<string>("id") ?? Profiles[Array.IndexOf(Variants, _spec.Value<string>("variant") ?? "B")];
        public ulong Seed => _spec["seed"] == null ? 42UL : ulong.Parse(_spec["seed"].ToString(Formatting.None), Invariant);
        public string Id => _spec["scenario_info"]?.Value<string>("id") ?? "";
        public string Label => _spec["scenario_info"]?.Value<string>("label") ?? "";
        public bool UsesRadiation
        {
            get
            {
                string inherited = ProjectVariant(Profile);
                var groups = (JObject)_spec["variants"];
                return (groups?.Properties().Any(choice => choice.Value.Value<string>() == "S") ?? false)
                    || (inherited == "S" && (groups?.Count ?? 0) < OrganGroups.Length);
            }
        }
        public string GroupSelections => (_spec["variants"] as JObject)?.Properties().Any() == true
            ? string.Join(", ", ((JObject)_spec["variants"]).Properties().Select(p => p.Name + " " + p.Value)) : "";
        public string AdditionalInputs => string.Join(", ", new[] { "clock", "overrides", "memory_budget_bytes", "fractal_mode" }.Where(_spec.ContainsKey));

        public IReadOnlyList<string> Evidence => (_spec["scenario_info"]?["evidence"] as JArray ?? new JArray()).Select(entry =>
        {
            string source = entry["src"] == null ? "" : " " + entry["src"];
            if (entry["physical_page"] != null) source += " p. " + entry["physical_page"];
            if (entry["unit"] != null) source += " · " + entry["unit"];
            if (entry["scope"] != null) source += " · " + entry["scope"];
            return "[" + entry["conf"] + "] " + entry["path"] + " · " + entry["note"] + source;
        }).ToArray();

        JObject EnvironmentSpec => _spec["environment"] as JObject;
        public ScenarioForcing Forcing
        {
            get
            {
                if (EnvironmentSpec?["daily_weather"] != null) return ScenarioForcing.DailyWeather;
                if (EnvironmentSpec?["daily_temperature"] != null) return ScenarioForcing.DailyTemperature;
                if (EnvironmentSpec?.Value<string>("mode") == "weather_file") return ScenarioForcing.CsvWeather;
                if (EnvironmentSpec?.Value<string>("mode") == "synthetic_season") return ScenarioForcing.Seasonal;
                return ScenarioForcing.Constant;
            }
        }
        public string WeatherFile => EnvironmentSpec?.Value<string>("weather_file") ?? "";
        public int? ScheduleDays => (EnvironmentSpec?["daily_weather"] as JArray ?? EnvironmentSpec?["daily_temperature"] as JArray)?.Count;
        public int? MaximumDays => (int?)_spec["max_days"];
        public int? ManagementDay => (int?)_spec["management"]?["termination_day"];
        public int? FirstHarvestDay => (int?)_spec["management"]?["first_harvest_day"];
        public string NumberText(string field) => EnvironmentSpec?[field]?.ToString(Formatting.None) ?? "";
        public string CropOption(string field) => _spec["scenario"]?[field]?.ToString(Formatting.None).Trim('"') ?? "";

        public void SetCrop(string dataDirectory, string crop)
        {
            if (!Crops.Contains(crop)) throw new ArgumentException("Unknown crop.", nameof(crop));
            if (Crop == crop) return;
            if (ScheduledEvents.Count != 0)
                throw new FormatException("Remove the draft's scheduled events before changing crops.");
            if (_spec.ContainsKey("overrides") || _spec.ContainsKey("clock"))
                throw new FormatException("This scenario has explicit crop overrides or a leaf clock. Remove those inputs in the source JSON before changing crop.");
            Set("template", Path.GetFullPath(Path.Combine(dataDirectory, "crops", crop, crop + ".yaml")));
            Set("paramset", null);
            Set("scenario", null);
        }

        public void SetParamset(string paramset) => Set("paramset", string.IsNullOrEmpty(paramset) ? null : new JValue(paramset));
        public void SetSeed(string seed)
        {
            if (!ulong.TryParse(seed.Trim(), NumberStyles.None, Invariant, out ulong value))
                throw new FormatException("Seed must be an integer from 0 to 18446744073709551615.");
            Set("seed", new JValue(value));
        }

        public bool IsCoupledYield => _spec["yield"] != null;

        public void SetProfile(string profile)
        {
            if (profile == Profile) return;
            string variant = ProjectVariant(profile);
            if (IsYieldProfile(profile) && !IsCoupledYield)
                throw new FormatException("Select the Y profile in the application bar to load the coupled greenhouse scenario.");
            if (IsYieldProfile(profile) && !YieldProfileFitsCrop(profile, Crop))
                throw new FormatException("The yield profile " + profile + " does not fit the " + (Crop ?? "custom") + " template.");
            Set("model_profile", new JObject { ["id"] = profile, ["version"] = ProfileVersion(profile) });
            if (_spec.ContainsKey("variant")) Set("variant", variant);
            if (!IsYieldProfile(profile))
            {
                // Leaving Y: its hourly forcing and yield block belong to the coupled profiles only.
                _spec.Remove("yield");
                _spec.Remove("hourly_weather_file");
                _spec.Remove("daily_field_weather_file");
                if (_spec["scenario_info"]?["evidence"] is JArray evidence)
                    foreach (var stale in evidence.Where(e => { string path = e["path"]?.ToString() ?? ""; return path.StartsWith("/yield") || path.StartsWith("/hourly_weather_file") || path.StartsWith("/daily_field_weather_file"); }).ToList()) stale.Remove();
            }
        }

        /// <summary>Replaces the hourly greenhouse forcing of a coupled yield draft (path relative to the scenario file, or absolute).</summary>
        public void SetHourlyWeather(string path)
        {
            if (!IsCoupledYield) throw new FormatException("Hourly forcing applies to the coupled yield profiles only.");
            Set("hourly_weather_file", new JValue(path));
        }

        public void SetIdentity(string id, string label)
        {
            if (!IsValidId(id))
                throw new FormatException("Scenario ID must start with a letter or digit and use only letters, digits, dot, underscore or hyphen.");
            var info = GetOrCreate("scenario_info");
            info["id"] = id;
            if (string.IsNullOrWhiteSpace(label)) info.Remove("label");
            else info["label"] = label;
        }

        public void SetCropOption(string field, string input)
        {
            if (!Options.Contains(field)) throw new FormatException("This crop does not support " + field + ".");
            JToken value = null;
            if (!string.IsNullOrEmpty(input))
            {
                if (field == "truss_limit") value = ReadDay(input, 1, 40, "Truss limit") ?? throw new FormatException("Enter a truss limit from 1 to 40.");
                else if (field == "leaf_removal" || field == "side_shoot_removal" || field == "topping")
                {
                    if (input != "true" && input != "false") throw new FormatException("Expected true or false.");
                    value = new JValue(input == "true");
                }
                else value = new JValue(input);
                ValidateOption(field, value);
            }
            SetIn("scenario", field, value);
        }

        public void SetMaximumDays(string input) => Set("max_days", ReadDay(input, 1, MaximumDay, "Safety day"));
        public void SetManagementDay(string input) => SetIn("management", "termination_day", ReadDay(input, 0, MaximumDay, "Management termination day"));
        public void SetFirstHarvestDay(string input) => SetIn("management", "first_harvest_day", ReadDay(input, 0, MaximumDay, "First harvest day"));
        public static int? ReadRequestedDay(string input) => (int?)ReadDay(input, 0, MaximumDay, "Requested day");

        public void SetNumber(string field, string input)
        {
            var token = string.IsNullOrWhiteSpace(input) ? null : ReadNumber(input);
            if (token != null) ValidateNumber(field, token);
            SetIn("environment", field, token);
        }

        public void SetForcing(ScenarioForcing forcing)
        {
            if (forcing == Forcing) return;
            foreach (string field in ScheduleFields) SetIn("environment", field, null);
            switch (forcing)
            {
                case ScenarioForcing.Constant: SetIn("environment", "mode", "constant"); break;
                case ScenarioForcing.DailyWeather:
                    SetIn("environment", "mode", "weather_file");
                    SetIn("environment", "daily_weather", new JArray(new JObject { ["day"] = 1, ["temperature"] = InitialTemperature() }));
                    break;
                case ScenarioForcing.DailyTemperature: SetIn("environment", "daily_temperature", new JArray(InitialTemperature())); break;
                case ScenarioForcing.CsvWeather: SetIn("environment", "mode", "weather_file"); break;
                case ScenarioForcing.Seasonal: SetIn("environment", "mode", "synthetic_season"); break;
                default: throw new ArgumentOutOfRangeException(nameof(forcing));
            }
        }

        JToken InitialTemperature() => EnvironmentSpec?["temperature"]?.DeepClone() ?? new JValue(20);
        public void SetWeatherFile(string input) => SetIn("environment", "weather_file", string.IsNullOrWhiteSpace(input) ? null : new JValue(input.Trim()));

        public string ScheduleText() => Forcing == ScenarioForcing.DailyWeather
            ? string.Join("\n", ((JArray)EnvironmentSpec["daily_weather"]).Select(row => string.Join("\t", WeatherColumns.Select(column => row[column]?.ToString(Formatting.None) ?? ""))))
            : string.Join("\n", ((JArray)EnvironmentSpec["daily_temperature"]).Select(value => value.ToString(Formatting.None)));

        public void SetScheduleText(string input)
        {
            if (Forcing != ScenarioForcing.DailyWeather && Forcing != ScenarioForcing.DailyTemperature)
                throw new InvalidOperationException("Select an inline schedule first.");
            var lines = input.Split('\n').Select(line => line.TrimEnd('\r')).Where(line => !string.IsNullOrWhiteSpace(line)).ToArray();
            if (lines.Length == 0 || lines.Length > MaximumDay) throw new FormatException("Provide 1 to 5000 daily rows.");
            var rows = new JArray();
            for (int i = 0; i < lines.Length; i++)
            {
                try { rows.Add(Forcing == ScenarioForcing.DailyWeather ? ReadWeatherRow(lines[i], i + 1) : ReadTemperatureRow(lines[i])); }
                catch (FormatException cause) { throw new FormatException("Schedule row " + (i + 1) + ". " + cause.Message, cause); }
            }
            string field = Forcing == ScenarioForcing.DailyTemperature ? "daily_temperature" : "daily_weather";
            var old = (JArray)EnvironmentSpec[field];
            if (JToken.DeepEquals(old, rows)) return;
            string path = "/environment/" + field;
            var evidence = EditValue(EnvironmentSpec, field, path, rows);
            for (int i = 0; i < rows.Count; i++)
            {
                JToken previous = i < old.Count ? old[i] : null;
                if (JToken.DeepEquals(previous, rows[i])) continue;
                string rowPath = path + "/" + i;
                if (previous is JObject oldRow && rows[i] is JObject newRow)
                {
                    foreach (var column in newRow.Properties())
                        if (!JToken.DeepEquals(oldRow[column.Name], column.Value)) AddEvidence(evidence, rowPath + "/" + column.Name, "User-prescribed weather value.");
                    if (oldRow.Properties().Any(column => newRow[column.Name] == null)) AddEvidence(evidence, rowPath, "Removed weather values use native fallbacks.");
                }
                else AddEvidence(evidence, rowPath, "User-prescribed daily forcing.");
            }
            if (Forcing == ScenarioForcing.DailyWeather) SetIn("environment", "weather_hash", null);
        }

        static JToken ReadTemperatureRow(string line)
        {
            var temperature = ReadNumber(line);
            ValidateNumber("temperature", temperature);
            return temperature;
        }

        static JObject ReadWeatherRow(string line, int day)
        {
            string[] cells = line.Split('\t');
            if (cells.Length < 2 || cells.Length > WeatherColumns.Length)
                throw new FormatException("Use tab-separated columns beginning with day and temperature.");
            if ((int?)ReadDay(cells[0], 1, MaximumDay, "Day") != day)
                throw new FormatException("Expected consecutive day " + day + ", starting at day 1.");
            var row = new JObject { ["day"] = day, ["temperature"] = ReadTemperatureRow(cells[1]) };
            for (int i = 2; i < Math.Min(cells.Length, 6); i++)
            {
                if (string.IsNullOrWhiteSpace(cells[i])) continue;
                var value = ReadNumber(cells[i]);
                ValidateNumber(WeatherColumns[i], value);
                row[WeatherColumns[i]] = value;
            }
            if (cells.Length == 7 && cells[6].Length != 0)
            {
                string date = cells[6];
                if (date.StartsWith("\"", StringComparison.Ordinal))
                {
                    try { date = JsonConvert.DeserializeObject<string>(date, new JsonSerializerSettings { DateParseHandling = DateParseHandling.None }); }
                    catch (JsonException cause) { throw new FormatException("Invalid quoted date label.", cause); }
                }
                row["date"] = date;
            }
            return row;
        }

        internal void ApplyPreset(string label, double temperature, double par, double water, double nitrogen)
        {
            SetForcing(ScenarioForcing.Constant);
            SetIn("environment", "temperature", temperature, label + " exploratory daily mean (°C).", true);
            SetIn("environment", Par, par, label + " exploratory PAR (MJ m⁻² d⁻¹).", true);
            SetIn("environment", Water, water, label + " exploratory water multiplier (0–1).", true);
            SetIn("environment", Nitrogen, nitrogen, label + " exploratory nitrogen multiplier (0–1).", true);
        }

        JObject GetOrCreate(string key) => _spec[key] as JObject ?? (JObject)(_spec[key] = new JObject());
        void Set(string key, JToken value) => Edit(_spec, key, "/" + key, value, "User-selected scenario input.");
        void SetIn(string parent, string key, JToken value, string note = "User-prescribed scenario input.", bool replaceEvidence = false)
        {
            var container = _spec[parent] as JObject;
            if (container == null && value == null) return;
            Edit(container ?? GetOrCreate(parent), key, "/" + parent + "/" + key, value, note, replaceEvidence);
        }

        void Edit(JObject container, string key, string path, JToken value, string note, bool replaceEvidence = false)
        {
            if (!replaceEvidence && JToken.DeepEquals(container[key], value)) return;
            var evidence = EditValue(container, key, path, value);
            if (value != null) AddEvidence(evidence, path, note);
        }

        JArray EditValue(JObject container, string key, string path, JToken value)
        {
            var info = GetOrCreate("scenario_info");
            if (info["id"] == null) info["id"] = "custom-scenario";
            var evidence = info["evidence"] as JArray ?? (JArray)(info["evidence"] = new JArray());
            foreach (var entry in evidence.ToArray())
            {
                string target = entry.Value<string>("path");
                if (target == path || path.StartsWith(target + "/", StringComparison.Ordinal)) entry.Remove();
                else if (target.StartsWith(path + "/", StringComparison.Ordinal))
                {
                    string suffix = target.Substring(path.Length + 1);
                    if (!JToken.DeepEquals(PointerTarget(container[key], suffix), PointerTarget(value, suffix))) entry.Remove();
                }
            }
            if (value == null) container.Remove(key);
            else container[key] = value;
            return evidence;
        }

        static void AddEvidence(JArray evidence, string path, string note) => evidence.Add(new JObject { ["path"] = path, ["conf"] = "D", ["note"] = note });

        string[] Options => Crop == "tomato" ? TomatoOptions : Crop == "potato" ? PotatoOptions : Array.Empty<string>();

        public const string YieldBotanical = "yield-vanthoor-botanical", YieldFractal = "yield-vanthoor-fractal";
        /// <summary>Model version for new scenarios (track E4, 2026-12-04): F, B and S run version 2; yield profiles stay at version 1. Saved version 1 scenarios still load and run unchanged.</summary>
        public static int ProfileVersion(string profile) => Array.IndexOf(Profiles, profile) >= 0 || IsFieldYieldProfile(profile) ? 2 : 1;
        /// <summary>WOFOST 7.2 potato and maize coupled to the version 2 botanical architecture (track C6b); they run model version 2.</summary>
        public const string YieldPotato = "yield-wofost-potato-architecture", YieldMaize = "yield-wofost-maize-architecture";
        /// <summary>Vanthoor profiles belong to the tomato template, the WOFOST profiles to their own crop (the core rejects other pairs).</summary>
        public static bool YieldProfileFitsCrop(string profile, string crop) =>
            profile == YieldPotato ? crop == "potato" : profile == YieldMaize ? crop == "maize" : (profile == YieldBotanical || profile == YieldFractal) && crop == "tomato";
        public static bool IsFieldYieldProfile(string profile) => profile == YieldPotato || profile == YieldMaize;
        public static bool IsYieldProfile(string profile) => profile == YieldBotanical || profile == YieldFractal || IsFieldYieldProfile(profile);

        static string ProjectVariant(string profile)
        {
            // The coupled yield profiles take their architecture from B or F; S is deliberately not combined with Y.
            if (profile == YieldBotanical || IsFieldYieldProfile(profile)) return "B";
            if (profile == YieldFractal) return "F";
            int index = Array.IndexOf(Profiles, profile);
            if (index == -1) throw new FormatException("Unknown curated model profile: " + profile + ".");
            return Variants[index];
        }

        static JToken ReadDay(string text, int min, int max, string name)
        {
            if (string.IsNullOrWhiteSpace(text)) return null;
            if (!int.TryParse(text.Trim(), NumberStyles.None, Invariant, out int value) || value < min || value > max)
                throw new FormatException(name + " must be an integer from " + min + " to " + max + ".");
            return new JValue(value);
        }

        static JToken ReadNumber(string text)
        {
            text = text.Trim();
            if (long.TryParse(text, NumberStyles.AllowLeadingSign, Invariant, out long integer)) return new JValue(integer);
            if (ulong.TryParse(text, NumberStyles.None, Invariant, out ulong unsigned)) return new JValue(unsigned);
            if (double.TryParse(text, NumberStyles.Float, Invariant, out double value) && !double.IsNaN(value) && !double.IsInfinity(value))
                return new JValue(value);
            throw new FormatException("Expected a finite decimal number. Use a dot as the decimal separator.");
        }

        static void ValidateNumber(string field, JToken token)
        {
            if (token.Type != JTokenType.Float && token.Type != JTokenType.Integer) throw new FormatException(field + " must be numeric.");
            double value = double.Parse(token.ToString(Formatting.None), NumberStyles.Float, Invariant);
            bool valid;
            switch (field)
            {
                case "temperature": valid = value >= -30 && value <= 60; break;
                case Par: case GlobalRadiation: valid = value >= 0; break;
                case Water: case Nitrogen: valid = value >= 0 && value <= 1; break;
                case "ground_area_m2": valid = value > 0; break;
                case "peak_day": valid = value >= 0 && value <= 365; break;
                case "amplitude": valid = true; break;
                default: throw new ArgumentException("Unknown forcing field: " + field, nameof(field));
            }
            if (!valid || double.IsNaN(value) || double.IsInfinity(value)) throw new FormatException(field + " is outside its valid range.");
        }

        static void ValidateOption(string field, JToken value)
        {
            switch (field)
            {
                case "growth_habit": OneOf(value, field, "indeterminate", "determinate"); break;
                case "harvest": OneOf(value, field, "remove_ripe", "keep_ripe"); break;
                case "propagule": OneOf(value, field, "seed_tuber", "true_seed"); break;
                case "maturity_class": OneOf(value, field, "mid", "early_determinate", "late_indeterminate"); break;
                case "truss_limit": Integer(value, field, 1, 40); break;
                default:
                    if (value.Type != JTokenType.Boolean) throw new FormatException(field + " must be Boolean.");
                    break;
            }
        }

        static void OneOf(JToken value, string path, params string[] choices)
        {
            if (value.Type != JTokenType.String || !choices.Contains(value.Value<string>())) throw new FormatException(path + " has an unsupported value.");
        }

        static int Integer(JToken token, string path, int min, int max)
        {
            if (token.Type == JTokenType.Integer && int.TryParse(token.ToString(Formatting.None), NumberStyles.None, Invariant, out int value) && value >= min && value <= max) return value;
            throw new FormatException(path + " must be an integer from " + min + " to " + max + ".");
        }

        static JObject Object(JToken token, string path) => token as JObject ?? throw new FormatException(path + " must be an object.");
        internal static bool IsValidId(string id) => id != null && IdPattern.IsMatch(id);
        static void Fields(JObject obj, string path, params string[] permitted)
        {
            foreach (var field in obj.Properties())
                if (!permitted.Contains(field.Name)) throw new FormatException("Unsupported scenario field " + path + "/" + field.Name + ".");
        }

        static ulong Unsigned(JToken token, string path, ulong minimum)
        {
            if (token?.Type == JTokenType.Integer && ulong.TryParse(token.ToString(Formatting.None), NumberStyles.None, Invariant, out ulong value) && value >= minimum) return value;
            throw new FormatException(path + " must be an unsigned 64-bit integer of at least " + minimum + ".");
        }

        static void Text(JToken token, string path, bool optional = false)
        {
            if (token?.Type != JTokenType.String || (!optional && token.Value<string>().Length == 0))
                throw new FormatException(path + " must be " + (optional ? "a string." : "a nonempty string."));
        }

        void Validate()
        {
            if (_spec["run_spec_version"] == null) throw new FormatException("The editor requires scenario JSON with run_spec_version set to 1 or 2.");
            Integer(_spec["run_spec_version"], "/run_spec_version", 1, 2);
            foreach (var value in _spec.Descendants().OfType<JValue>())
                if (value.Type == JTokenType.Undefined || value.Type == JTokenType.Float && value.Value is double number && (double.IsNaN(number) || double.IsInfinity(number)))
                    throw new FormatException("Invalid JSON value at " + value.Path + ".");
            Fields(_spec, "", "run_spec_version", "template", "paramset", "model_profile", "variant", "variants", "seed", "memory_budget_bytes",
                "max_days", "fractal_mode", "clock", "scenario", "overrides", "scenario_info", "management", "environment",
                "hourly_weather_file", "daily_field_weather_file", "yield");
            Text(_spec["template"], "/template");
            if (_spec["paramset"] != null) Text(_spec["paramset"], "/paramset", true);
            if (_spec["seed"] != null) Unsigned(_spec["seed"], "/seed", 0);
            if (_spec["memory_budget_bytes"] != null) Unsigned(_spec["memory_budget_bytes"], "/memory_budget_bytes", 1024);
            if (_spec["fractal_mode"] != null) OneOf(_spec["fractal_mode"], "/fractal_mode", "anchored");
            if (_spec["clock"] != null) OneOf(_spec["clock"], "/clock", "tomato_log_rate", "thermal_time_base4", "maize_apsim_bilinear", "potato_linear_base0", "fixed_daily_rate");
            if (_spec["variant"] != null) OneOf(_spec["variant"], "/variant", Variants);
            if (_spec["model_profile"] != null)
            {
                var profile = Object(_spec["model_profile"], "/model_profile");
                Fields(profile, "/model_profile", "id", "version");
                Text(profile["id"], "/model_profile/id");
                Integer(profile["version"] ?? JValue.CreateNull(), "/model_profile/version", 1, 2);
                string variant = ProjectVariant(profile.Value<string>("id"));
                if (_spec["variant"] != null && variant != _spec.Value<string>("variant")) throw new FormatException("/variant must agree with /model_profile.");
            }
            if (_spec["variants"] != null)
            {
                var variants = Object(_spec["variants"], "/variants");
                Fields(variants, "/variants", OrganGroups);
                foreach (var group in variants.Properties())
                    OneOf(group.Value, "/variants/" + group.Name, Variants);
            }
            if (_spec["max_days"] != null) Integer(_spec["max_days"], "/max_days", 1, MaximumDay);
            if (_spec["management"] != null) ValidateManagement(Object(_spec["management"], "/management"));
            if (_spec["scenario"] != null)
            {
                var scenario = Object(_spec["scenario"], "/scenario");
                Fields(scenario, "/scenario", TomatoOptions.Concat(PotatoOptions).ToArray());
                foreach (var option in scenario.Properties()) ValidateOption(option.Name, option.Value);
            }
            if (_spec["overrides"] != null) ValidateOverrides(Object(_spec["overrides"], "/overrides"));
            if (_spec["environment"] != null) ValidateEnvironment(Object(_spec["environment"], "/environment"));
            if (_spec["scenario_info"] != null) ValidateEvidence(Object(_spec["scenario_info"], "/scenario_info"));
            if (_spec["hourly_weather_file"] != null) Text(_spec["hourly_weather_file"], "/hourly_weather_file");
            if (_spec["daily_field_weather_file"] != null) Text(_spec["daily_field_weather_file"], "/daily_field_weather_file");
            // The field-crop yield profiles (C6b) read daily field weather; the tomato profiles read hourly greenhouse weather.
            bool forcingPresent = IsFieldYieldProfile(Profile) ? _spec["daily_field_weather_file"] != null : _spec["hourly_weather_file"] != null;
            if (_spec["yield"] != null)
            {
                var yield = Object(_spec["yield"], "/yield");
                if (yield["coupling"] != null) OneOf(yield["coupling"], "/yield/coupling", "architecture");
                if (yield["params"] != null) Text(yield["params"], "/yield/params");
                if (!IsYieldProfile(Profile)) throw new FormatException("/yield requires a yield profile (yield-vanthoor or yield-wofost).");
                if (!forcingPresent) throw new FormatException(IsFieldYieldProfile(Profile) ? "/yield requires /daily_field_weather_file for the WOFOST profiles." : "/yield requires /hourly_weather_file.");
            }
            else if (IsYieldProfile(Profile)) throw new FormatException("The yield profiles need a /yield block and /hourly_weather_file.");
        }

        static void ValidateEnvironment(JObject env)
        {
            Fields(env, "/environment", ScheduleFields.Concat(ForcingNumbers).ToArray());
            if (env["mode"] != null) OneOf(env["mode"], "/environment/mode", "constant", "chamber", "synthetic_season", "weather_file");
            foreach (string key in ForcingNumbers)
                if (env[key] != null) ValidateNumber(key, env[key]);
            string mode = env.Value<string>("mode") ?? "constant";
            if (mode == "synthetic_season")
            {
                double mean = env.Value<double?>("temperature") ?? 20;
                double amplitude = Math.Abs(env.Value<double?>("amplitude") ?? 8);
                if (mean - amplitude < -30 || mean + amplitude > 60) throw new FormatException("The seasonal cycle must stay within −30 to 60 °C.");
            }
            else if (env["amplitude"] != null || env["peak_day"] != null) throw new FormatException("Amplitude and phase day require seasonal forcing.");
            if (mode == "weather_file")
            {
                if (env["weather_file"] != null) Text(env["weather_file"], "/environment/weather_file");
                if (env["daily_weather"] == null && env["weather_file"] == null) throw new FormatException("Provide a weather CSV path or embedded rows.");
            }
            else if (env["daily_weather"] != null || env["weather_file"] != null) throw new FormatException("Weather rows and CSV paths require weather_file mode.");
            if (env["weather_hash"] != null)
            {
                if (env["daily_weather"] == null) throw new FormatException("A weather hash requires embedded weather rows.");
                if (!(env["weather_hash"] is JArray hash) || hash.Count != 16) throw new FormatException("A weather hash must contain 16 bytes.");
                foreach (var octet in hash) Integer(octet, "Weather hash byte", 0, 255);
            }
            if (env["daily_temperature"] != null)
            {
                if (mode != "constant" && mode != "chamber") throw new FormatException("Daily temperatures cannot be combined with seasonal or weather forcing.");
                foreach (var temperature in CheckSchedule(env["daily_temperature"])) ValidateNumber("temperature", temperature);
            }
            if (env["daily_weather"] == null) return;
            int day = 0;
            foreach (var token in CheckSchedule(env["daily_weather"]))
            {
                var row = Object(token, "/environment/daily_weather/" + day);
                ++day;
                if (row["day"] == null || Integer(row["day"], "Weather day", 1, MaximumDay) != day)
                    throw new FormatException("Weather day must equal " + day + ". Rows start at day 1.");
                if (row["temperature"] == null) throw new FormatException("Daily mean temperature is required for weather day " + day + ".");
                foreach (string key in new[] { "temperature", Par, GlobalRadiation, Water, Nitrogen })
                    if (row[key] != null) ValidateNumber(key, row[key]);
                if (row["date"] != null) Text(row["date"], "Weather date", true);
                Fields(row, "/environment/daily_weather/" + (day - 1), WeatherColumns);
            }
        }

        static JArray CheckSchedule(JToken token)
        {
            if (!(token is JArray rows) || rows.Count < 1 || rows.Count > MaximumDay) throw new FormatException("Provide 1 to 5000 daily rows.");
            return rows;
        }

        void ValidateEvidence(JObject info)
        {
            Fields(info, "/scenario_info", "id", "label", "evidence");
            Text(info["id"], "/scenario_info/id");
            if (!IdPattern.IsMatch(info.Value<string>("id"))) throw new FormatException("Invalid scenario ID.");
            if (info["label"] != null) Text(info["label"], "/scenario_info/label");
            if (info["evidence"] == null) return;
            if (!(info["evidence"] is JArray evidence)) throw new FormatException("Scenario evidence must be an array.");
            foreach (var token in evidence)
            {
                var entry = Object(token, "Scenario evidence entry");
                Fields(entry, "/scenario_info/evidence", "path", "conf", "note", "src", "physical_page", "scope", "unit");
                Text(entry["path"], "Evidence path");
                string path = entry.Value<string>("path");
                if (!EvidenceTargetExists(path)) throw new FormatException("Evidence must reference a supplied scenario input: " + path + ".");
                OneOf(entry["conf"] ?? JValue.CreateNull(), "Evidence flag", "M", "E", "D", "?");
                Text(entry["note"], "Evidence note");
                bool mapped = entry.Value<string>("conf") == "M";
                foreach (string key in new[] { "src", "scope", "unit" })
                    if (mapped || entry[key] != null) Text(entry[key], "Scenario evidence " + key);
                if (mapped || entry["physical_page"] != null) Unsigned(entry["physical_page"], "Physical PDF page", 1);
            }
        }

        static void ValidateOverrides(JObject overrides)
        {
            foreach (var item in overrides.Properties())
            {
                if (!PointerPattern.IsMatch(item.Name)) throw new FormatException("Override keys must be JSON Pointers: " + item.Name + ".");
                var record = Object(item.Value, "/overrides/" + item.Name);
                if (record["v"] == null) throw new FormatException("Override value is required at " + item.Name + ".");
                OneOf(record["conf"] ?? JValue.CreateNull(), "Override evidence flag", "M", "L", "E", "D", "?");
                if (record.Value<string>("conf") != "M") continue;
                Text(record["unit"], "Mapped override unit");
                Text(Object(record["scope"], "Mapped override scope")["v"], "Mapped override scope.v");
                if (!(record["src"] is JArray sources) || sources.Count == 0) throw new FormatException("Mapped overrides require source IDs.");
                if (!(record["rows"] is JArray pages) || pages.Count == 0) throw new FormatException("Mapped overrides require physical PDF pages.");
                foreach (var source in sources) Text(source, "Mapped override source");
                foreach (var page in pages)
                {
                    Text(page, "Mapped override physical page");
                    string reference = page.Value<string>();
                    if (!PhysicalPagePattern.IsMatch(reference) || !sources.Any(source => source.Value<string>() == reference.Split(':')[0]))
                        throw new FormatException("Mapped override pages must name a source from src and its physical page, such as source-id:p7.");
                }
            }
        }

        bool EvidenceTargetExists(string pointer)
        {
            if (!PointerPattern.IsMatch(pointer)) return false;
            if (pointer == "/scenario_info" || pointer.StartsWith("/scenario_info/", StringComparison.Ordinal) || pointer == "/memory_budget_bytes") return false;
            return PointerTarget(_spec, pointer.Substring(1)) != null;
        }

        static JToken PointerTarget(JToken current, string path)
        {
            foreach (string part in path.Split('/'))
            {
                if (current is JObject obj) current = obj[part.Replace("~1", "/").Replace("~0", "~")];
                else if (current is JArray rows && int.TryParse(part, NumberStyles.None, Invariant, out int i) && i < rows.Count && part == i.ToString(Invariant)) current = rows[i];
                else return null;
            }
            return current;
        }
    }
}
