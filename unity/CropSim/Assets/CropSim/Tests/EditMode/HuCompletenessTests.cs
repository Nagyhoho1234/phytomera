using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using CropSim.Core;
using NUnit.Framework;
using UnityEngine;

namespace CropSim.Tests
{
    /// <summary>
    /// Every user-visible English string in the panels must have a Hungarian form. The test reads the panel sources,
    /// takes each string literal that reads as text, requires UiText to change it in Hungarian, and requires that no
    /// English word of the original is left in the result (units, symbols and identifiers excepted).
    /// </summary>
    public sealed class HuCompletenessTests
    {
        static readonly string[] Files =
        {
            "Runtime/AppShell.cs", "Runtime/ComparisonPanel.cs", "Runtime/OrganInspectorPanel.cs", "Runtime/ScenarioEditorPanel.cs",
            "Runtime/ScenarioEventsPanel.cs", "Runtime/SimulationController.cs", "Runtime/SimulationController.Shell.cs", "Runtime/YieldPanel.cs",
            "Runtime/ResearchPanel.cs", "Runtime/ResearchDraftEditor.cs", "Runtime/ResearchDraftEditor.Rows.cs", "Runtime/ResearchContinuationPanel.cs",
            "Runtime/ResearchExecutionPanel.cs", "Runtime/ResearchPlantView.cs", "Core/ComparisonModel.cs", "Core/ComparisonReportWriter.cs", "Core/ResearchRun.cs", "Core/ScenarioModel.cs", "Core/ScenarioEvents.cs", "Core/ResearchCheckpoint.cs", "Core/ResearchCheckpointPrefix.cs", "Core/ResearchControlledCatalog.cs", "Core/ResearchExecution.cs", "Core/ResearchExecutionProcess.cs", "Core/ResearchExecutionRuntime.cs", "Core/ResearchExecutionScenario.cs", "Core/ResearchExecutionWindowsProcess.cs"
        };
        // Not scanned, on purpose: RunData (carries its own en/hu pairs), the report writers (DOCX has its own language path) and the
        // parsers of stored files (ResearchRunImporter, ResearchRunRecords, ResearchScenarioDraft, OrganInspectionModel and similar), whose
        // messages are diagnostics for malformed files rather than interface text.
        // Lines that are not shown to the user, or that carry their own Hungarian text beside the English.
        static readonly string[] SkipLine =
        {
            "Debug.", "LogError", "Console.", "Arg(", "Path.Combine", "GetComponent", "[Test", "Assert.", "// ", "///",
            "using ", "-research", "-language", "Environment.", "JsonProperty", "T(\"", "== \"hu\"", "Labels.Get", "LabelHu", "hu ?",
            "?? \"", "lines.Add(", "Regex(", "(?:", "\\G", "Decimal(value.Value.X)", "InvariantCulture", "GetAxis", "SetName", "ArgumentException(\"Language"
        };
        static readonly Regex Literal = new Regex("\"((?:[^\"\\\\]|\\\\.)*)\"", RegexOptions.Compiled);
        static readonly Regex UiConstruct = new Regex(@"(text = |Note\(|new (Button|Label|Toggle|DropdownField|TextField|SliderInt|Foldout|Picker)\(|tooltip = |Section\(|Field\(|Choice\(|Number\(|CropChoice\()", RegexOptions.Compiled);

        // Identifiers, units and symbols that stay as they are.
        static readonly HashSet<string> Allowed = new HashSet<string> { "CropSim", "Twiggy Red", "SHA-256", "uint64", "DOCX", "TSV", "JSON", "CSV", "DAT", "GiB", "MiB", "gDM", "· LAI", "Language / Nyelv", "--hash-every-day --out", "msvc 19.51.36263.0" };
        static readonly HashSet<string> EnglishOk = new HashSet<string>
        {
            "gpu", "export", "dat", "tls", "par", "lai", "sha", "csv", "json", "docx", "tsv", "uint", "gdm", "twiggy", "red", "mg", "kg", "mjm",
            "fiction", "pdf", "nvenc", "mp4", "csrun", "gzip", "gib", "mib", "png", "terminal", "ascii"
        };
        // Sentences that name English column or field identifiers on purpose.
        static readonly string[] NamesIdentifiers = { "Use an absolute CSV path" };

        static string Source(string relative) => File.ReadAllText(Path.Combine(Application.dataPath, "CropSim", relative), Encoding.UTF8);

        public static IEnumerable<string> Candidates()
        {
            foreach (string file in Files)
            {
                foreach (string line in Source(file).Split('\n'))
                {
                    string trimmed = line.Trim();
                    if (trimmed.StartsWith("//") || SkipLine.Any(skip => trimmed.Contains(skip))) continue;
                    bool ui = UiConstruct.IsMatch(trimmed) || trimmed.Contains("throw new") || trimmed.Contains("Message") || trimmed.Contains("status");
                    foreach (Match match in Literal.Matches(line))
                    {
                        if (line.Substring(0, match.Index).TrimEnd().EndsWith("name =") || line.Substring(0, match.Index).TrimEnd().EndsWith("name:")) continue;
                        string text = match.Groups[1].Value.Replace("\\n", "\n").Replace("\\\"", "\"");
                        if (!Regex.IsMatch(text, "[A-Za-z]{3,}") || Allowed.Contains(text.Trim())) continue;
                        if (Regex.IsMatch(text.Trim(), @"^[a-z0-9_\-\./]+$") || text.Contains("\\t")) continue;
                        if (text.Contains(" ") || ui) yield return file + ": " + text;
                    }
                }
            }
        }

        static string TextOf(string candidate) => candidate.Substring(candidate.IndexOf(": ", StringComparison.Ordinal) + 2);

        static IEnumerable<string> EnglishLeft(string english, string hungarian)
        {
            var source = new HashSet<string>(Regex.Matches(english, "[A-Za-z]{3,}").Cast<Match>().Select(m => m.Value.ToLowerInvariant()));
            foreach (string token in hungarian.Split((char[])null, StringSplitOptions.RemoveEmptyEntries))
            {
                if (Regex.IsMatch(token, @"[._/\\0-9{}\[\]<>=]")) continue;
                string word = token.Trim('.', ',', ';', ':', '(', ')', '\'', '"', '·', '–', '—', '?', '!', '+').ToLowerInvariant();
                if (word.Length >= 3 && source.Contains(word) && !EnglishOk.Contains(word)) yield return word;
            }
        }

        [Test]
        public void EveryVisiblePanelStringHasHungarianText()
        {
            var missing = new List<string>();
            foreach (string candidate in Candidates().Distinct())
            {
                string text = TextOf(candidate);
                if (UiText.Translate(text, "hu") == text) missing.Add(candidate);
            }
            File.WriteAllLines(Path.Combine(Path.GetTempPath(), "cropsim_hu_missing.txt"), missing, Encoding.UTF8);
            Assert.That(missing, Is.Empty, missing.Count + " strings lack Hungarian text; first: " + string.Join(" | ", missing.Take(5)));
        }

        [Test]
        public void NoEnglishWordsAreLeftInTranslatedStrings()
        {
            var leftovers = new List<string>();
            foreach (string candidate in Candidates().Distinct())
            {
                string text = TextOf(candidate);
                if (NamesIdentifiers.Any(text.StartsWith)) continue;
                string[] left = EnglishLeft(text, UiText.Translate(text, "hu")).Distinct().ToArray();
                if (left.Length != 0) leftovers.Add(candidate + " => " + string.Join(",", left));
            }
            Assert.That(leftovers, Is.Empty, leftovers.Count + " strings keep English words; first: " + string.Join(" | ", leftovers.Take(5)));
        }

        [Test]
        public void TranslationKeepsEnglishForEnglishAndNumbersIntact()
        {
            Assert.AreEqual("Run A", UiText.Translate("Run A", "en"));
            string hu = UiText.Translate("Birth day 12", "hu");
            StringAssert.Contains("12", hu);
            StringAssert.DoesNotContain("Birth", hu);
        }

        [Test]
        public void EveryComparisonMetricAndAlignmentLabelIsTranslated()
        {
            foreach (string metric in new[]
            {
                "height_m", "leaf_area_m2", "biomass_g", "dry_biomass_g", "carbon_g", "harvest_g", "harvest_dry_g", "temperature_degC",
                "yield_fw_har_g_plant", "yield_fw_har_kg_m2", "yield_dm_har_g_plant", "yield_dm_har_g_m2", "yield_standing_fruit_dm_g_plant",
                "yield_lai", "yield_leaf_area_y_m2_plant", "yield_leaf_area_display_m2_plant", "yield_leaf_area_unplaced_m2_plant", "yield_fruit_count",
                "yield_display_harvest_dm_g_plant", "leaf_count", "organ_count", "stem_dry_g"
            })
            {
                string label = ComparisonModel.MetricLabel(metric);
                Assert.AreNotEqual(label, UiText.Translate(label, "hu"), metric + " label is not translated by the tree localizer");
                Assert.AreNotEqual(label, ShellText.Metric(metric, "hu"), metric + " has no Hungarian label");
            }
            foreach (ComparisonAlignment alignment in Enum.GetValues(typeof(ComparisonAlignment)))
            {
                string label = ComparisonModel.AlignmentLabel(alignment);
                Assert.AreNotEqual(label, UiText.Translate(label, "hu"));
            }
        }

        [Test]
        public void TranslationIsIdempotent()
        {
            foreach (string english in new[] { "Selected run", "Aligned day", "Compare runs A and B", "Cumulative harvested yield (g fresh mass per plant)", "Calendar day from initialization" })
            {
                string hu = UiText.Translate(english, "hu");
                Assert.AreNotEqual(english, hu);
                Assert.AreEqual(hu, UiText.Translate(hu, "hu"), "translation must be idempotent");
            }
        }
    }
}
