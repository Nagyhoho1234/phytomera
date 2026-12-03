using System;
using System.Globalization;
using System.IO;
using System.Text;
using System.Threading;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    internal sealed class ResearchExecutionScenario
    {
        internal const string PlantFormat = "cropsim-w4-plant-scenario-1";
        internal const string ControlledFormat = "cropsim-w4-controlled-scenario-1";
        internal const int MaximumBytes = 32 * 1024 * 1024;
        internal const int MaximumDay = 80;
        const string ParameterSet = "twiggy35-inventory-v1";

        internal string OutputFormat { get; }
        internal string InputSha256 { get; }
        internal int Depth { get; }
        internal int Horizon { get; }
        internal string CaseId { get; }
        internal string LightMode { get; }
        readonly JObject _expectedScenario;

        ResearchExecutionScenario(bool controlled, string hash, int depth, int horizon, string caseId, string lightMode,
            JObject expectedScenario)
        {
            OutputFormat = controlled ? ResearchRunImporter.ControlledFormat : ResearchRunImporter.PlantFormat;
            InputSha256 = hash;
            Depth = depth;
            Horizon = horizon;
            CaseId = caseId;
            LightMode = lightMode;
            _expectedScenario = expectedScenario;
        }

        internal static int ReadRequestedDay(string text)
        {
            if (!int.TryParse(text?.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out int day)
                || day > MaximumDay)
                throw new ArgumentException($"Enter a target DAT from 0 through {MaximumDay}.");
            return day;
        }

        internal static ResearchExecutionScenario Stage(string source, string destination, int requestedDay,
            CancellationToken cancellationToken)
        {
            using var input = new FileStream(source, FileMode.Open, FileAccess.Read, FileShare.Read);
            using var staged = new FileStream(destination, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None);
            var buffer = new byte[64 * 1024];
            int total = 0;
            while (true)
            {
                cancellationToken.ThrowIfCancellationRequested();
                int count = input.Read(buffer, 0, buffer.Length);
                if (count == 0) break;
                total += count;
                if (total > MaximumBytes)
                    throw new InvalidDataException("The scenario JSON exceeds the 32 MiB input limit.");
                staged.Write(buffer, 0, count);
            }
            staged.Position = 0;
            string hash = ResearchExecutionRuntime.Digest(staged);
            staged.Position = 0;
            cancellationToken.ThrowIfCancellationRequested();
            JObject root;
            try
            {
                using var text = new StreamReader(staged, new UTF8Encoding(true, true), false, buffer.Length, leaveOpen: true);
                using var json = new ResearchJson(new ResearchJsonText(text, cancellationToken), cancellationToken);
                root = new JObject();
                if (!json.Read()) throw new InvalidDataException("The selected research scenario is empty.");
                json.ObjectProperties(name =>
                {
                    if (name != "days")
                    {
                        root.Add(name, json.Token(name));
                        return;
                    }
                    var days = new JArray();
                    json.ArrayItems(ResearchRunImporter.MaximumDays, _ => days.Add(json.Record()));
                    root.Add(name, days);
                });
                if (json.Read()) throw new InvalidDataException("Unexpected content after the scenario JSON object.");
            }
            catch (Exception error) when (error is JsonException || error is DecoderFallbackException)
            {
                throw new InvalidDataException("The scenario must be a UTF-8 JSON object. " + error.Message, error);
            }
            cancellationToken.ThrowIfCancellationRequested();
            string format = Text(root["format"]);
            bool controlled = format == ControlledFormat;
            if (!controlled && format != PlantFormat)
                throw new InvalidDataException("Choose a W4 whole-plant or controlled scenario JSON file.");
            string profile = controlled ? "twiggy-red-controlled-comparison" : "twiggy-red-determinate-inventory";
            if (!(root["model_profile"] is JObject model) || Text(model["id"]) != profile
                || !Integer(model["version"], out int version) || version != 1
                || Text(root["parameter_set"]) != ParameterSet)
                throw new InvalidDataException("The scenario requires the matching Twiggy Red v1 profile and parameter set.");
            if (!(root["initial"] is JObject initial) || !(root["provenance"] is JObject)
                || !(root["days"] is JArray forcing))
                throw new InvalidDataException("The scenario requires initial conditions, provenance and an array of forcing days.");
            if (requestedDay < 0 || requestedDay > MaximumDay || requestedDay > forcing.Count)
                throw new ArgumentException($"Choose a target DAT between 0 and {Math.Min(forcing.Count, MaximumDay)}.");
            string caseId = null;
            int depth = 1;
            if ((controlled || initial["subdivision_depth"] != null)
                && (!Integer(initial["subdivision_depth"], out depth) || depth < 0 || depth > 8))
                throw new InvalidDataException("The scenario subdivision depth must be an integer from 0 through 8.");
            string lightMode = Text(initial["light_mode"]);
            if (initial["light_mode"] == null) lightMode = "geometry-resolved-direct";
            if (lightMode != "geometry-resolved-direct" && lightMode != "prescribed-absorbed")
                throw new InvalidDataException("Select a supported light mode in the scenario.");
            if (controlled)
            {
                caseId = Text(root["case_id"]);
                if (forcing.Count != 80 || (depth != 1 && depth != 4 && depth != 5)
                    || lightMode != "geometry-resolved-direct" || string.IsNullOrWhiteSpace(caseId))
                    throw new InvalidDataException("A controlled scenario requires its case ID, 80 forcing days, and optical depth 1, 4 or 5.");
            }
            else
            {
                var provenance = (JObject)root["provenance"];
                // The pinned plant serializer fills missing opening fields and records their native provenance.
                AddProducerDefault(initial, provenance, "reserve_ch2o_mg", 0.0, "mg CH2O");
                AddProducerDefault(initial, provenance, "relative_growth_rates_per_day", new JArray(0, 0, 0, 0, 0), "day^-1");
                AddProducerDefault(initial, provenance, "light_mode", lightMode, "dimensionless discriminator");
                AddProducerDefault(initial, provenance, "subdivision_depth", depth, "integer depth");
                AddProducerDefault(initial, provenance, "par_absorptance", 1.0, "dimensionless fraction");
            }
            return new ResearchExecutionScenario(controlled, hash, depth, forcing.Count, caseId, lightMode, root);
        }

        static void AddProducerDefault(JObject initial, JObject provenance, string field, JToken value, string units)
        {
            if (initial[field] != null) return;
            initial[field] = value;
            provenance["/initial/" + field] = new JObject
            {
                ["origin"] = "W4_FULL_PLANT_CONTRACT.md named transplant and reference optics",
                ["confidence"] = "D",
                ["units"] = units,
                ["description"] = "Resolved from twiggy35-inventory-v1."
            };
        }

        internal void CheckEmbeddedScenario(JObject actual, CancellationToken cancellationToken) =>
            Compare(_expectedScenario, actual, cancellationToken);

        internal static void Compare(JToken expected, JToken actual, CancellationToken cancellationToken,
            bool normalizeNumbers = true)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (expected is JObject expectedObject && actual is JObject actualObject && expectedObject.Count == actualObject.Count)
            {
                foreach (var field in expectedObject.Properties())
                    Compare(field.Value, actualObject[field.Name], cancellationToken, normalizeNumbers);
                return;
            }
            if (expected is JArray expectedArray && actual is JArray actualArray && expectedArray.Count == actualArray.Count)
            {
                for (int i = 0; i < expectedArray.Count; i++)
                    Compare(expectedArray[i], actualArray[i], cancellationToken, normalizeNumbers);
                return;
            }
            if (expected is JValue expectedValue && actual is JValue actualValue)
            {
                // Native doubles can be emitted with a fractional part when the user supplied an integer literal.
                if (normalizeNumbers && IsNumber(expected) && IsNumber(actual) &&
                    (expected.Type == JTokenType.Float || actual.Type == JTokenType.Float))
                {
                    if (expected.Value<double>().Equals(actual.Value<double>())) return;
                }
                else if (normalizeNumbers ? JToken.DeepEquals(expected, actual)
                    : expected.Type == actual.Type && ExactScalar(expectedValue.Value, actualValue.Value)) return;
            }
            throw new InvalidDataException("The native bundle's embedded scenario differs at " +
                (string.IsNullOrEmpty(expected.Path) ? "the root" : expected.Path) + ".");
        }

        static bool ExactScalar(object expected, object actual) => expected is double a && actual is double b
            ? BitConverter.DoubleToInt64Bits(a) == BitConverter.DoubleToInt64Bits(b)
            : Equals(expected, actual);

        static bool IsNumber(JToken value) => value.Type == JTokenType.Integer || value.Type == JTokenType.Float;

        static string Text(JToken token) => token?.Type == JTokenType.String ? (string)token : null;

        static bool Integer(JToken token, out int value)
        {
            value = 0;
            return token?.Type == JTokenType.Integer && int.TryParse(token.ToString(), NumberStyles.AllowLeadingSign,
                CultureInfo.InvariantCulture, out value);
        }
    }
}
