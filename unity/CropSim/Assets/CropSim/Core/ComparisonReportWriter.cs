using System;
using System.Globalization;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    public static class ComparisonReportWriter
    {
        static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;

        /// <summary>Writes comparison.tsv, both provenance files and comparison.docx. The DOCX text follows <paramref name="language"/>
        /// ("en" or "hu"); the TSV, provenance records and numbers are language independent.</summary>
        public static void Write(string directory, RunReport a, RunReport b, ComparisonAlignment alignment, string language = "en")
        {
            if (a == null || b == null || a.Days.Count == 0 || b.Days.Count == 0)
                throw new ArgumentException("Two committed runs are needed for a paired report.");
            string T(string text) => UiText.Translate(text, language);
            string unavailable = T("Unavailable");
            string DayText(int? day) => day.HasValue ? day.Value.ToString(Invariant) : unavailable;
            string ShortText(string value) => value == null ? unavailable : value.Length <= 240 ? value : value.Substring(0, 237) + "…";
            var frames = ComparisonModel.Align(a, b, alignment);
            var sourceA = ComparisonModel.ParseObject(a.Provenance);
            var sourceB = ComparisonModel.ParseObject(b.Provenance);
            Directory.CreateDirectory(directory);
            File.WriteAllText(Path.Combine(directory, "comparison.tsv"), ComparisonModel.AlignedTsv(a, b, alignment));
            File.WriteAllText(Path.Combine(directory, "provenance-A.json"), a.Provenance);
            File.WriteAllText(Path.Combine(directory, "provenance-B.json"), b.Provenance);
            ReportWriter.WriteDocument(Path.Combine(directory, "comparison.docx"), xml =>
            {
                ReportWriter.Paragraph(xml, T("Paired simulation report"), true);
                ReportWriter.Paragraph(xml, T(RunReport.EvidenceStatement));
                ReportWriter.Paragraph(xml, T(ComparisonModel.AlignmentLabel(alignment)) + " · " + T("Difference B − A"));
                ReportWriter.Paragraph(xml, T("A and B refer to separate committed simulations. Empty cells in comparison.tsv identify unavailable days or metrics. Differences use aligned days with both values present."));
                ReportWriter.StartTable(xml, 3);
                ReportWriter.Row(xml, new[] { T("Run identity"), "A", "B" }, true);
                ReportWriter.Row(xml, new[] { T("Crop and model"), T(RunLabel(a, sourceA)), T(RunLabel(b, sourceB)) }, false);
                ReportWriter.Row(xml, new[] { T("Biological seed"), a.Seed.ToString(Invariant), b.Seed.ToString(Invariant) }, false);
                ReportWriter.Row(xml, new[] { T("Last committed day and stop"), T(ComparisonModel.EndLabel(a)), T(ComparisonModel.EndLabel(b)) }, false);
                ReportWriter.Row(xml, new[] { T("Emergence day"), DayText(a.EmergenceDay), DayText(b.EmergenceDay) }, false);
                ReportWriter.Row(xml, new[] { T("Final state hash"), a.Days.Last().StateHash, b.Days.Last().StateHash }, false);
                ReportWriter.Row(xml, new[] { T("Native provenance with source labels"), "provenance-A.json", "provenance-B.json" }, false);
                xml.WriteEndElement();

                ReportWriter.Paragraph(xml, T("Metrics on overlapping aligned days"), true);
                ReportWriter.StartTable(xml, 5);
                ReportWriter.Row(xml, new[] { T("Metric"), T("Paired days"), T("Mean B − A"), T("Last paired day"), T("Last B − A") }, true);
                foreach (string metric in ComparisonModel.Metrics(a, b))
                {
                    var paired = frames.Select(frame => (frame.Day, Delta: frame.Delta(metric))).Where(item => item.Delta.HasValue).ToArray();
                    string label = T(ComparisonModel.MetricLabel(metric));
                    string[] row = paired.Length == 0 ? new[] { label, "0", unavailable, unavailable, unavailable }
                        : new[] { label, paired.Length.ToString(Invariant), Number(new SeriesStats(paired.Select(item => item.Delta.Value)).Mean), DayText(paired.Last().Day), Number(paired.Last().Delta.Value) };
                    ReportWriter.Row(xml, row, false);
                }
                xml.WriteEndElement();

                var differences = ComparisonModel.ExecutedDifferences(a, b);
                if (differences.Count == 0) return;
                ReportWriter.Paragraph(xml, T("Scenario input differences"), true);
                ReportWriter.Paragraph(xml, T("These differences come from committed native inputs and parameter records. The paired manifest stores submitted drafts separately when available."));
                ReportWriter.StartTable(xml, 3);
                ReportWriter.Row(xml, new[] { T("Input path"), "A", "B" }, true);
                foreach (var row in differences.Take(120)) ReportWriter.Row(xml, new[] { row.Path, ShortText(row.A), ShortText(row.B) }, false);
                xml.WriteEndElement();
                if (differences.Count > 120) ReportWriter.Paragraph(xml, (differences.Count - 120).ToString(Invariant) + " " + T("further input differences are available in the committed comparison view and the native inputs in the paired manifest."));
            });
        }

        public static string RunLabel(RunReport report, JObject source)
        {
            var resolved = source["resolved_inputs"] as JObject;
            string profile = resolved?["model_profile"]?.Value<string>("id") ?? report.Variant;
            return report.Crop + " · " + (resolved?.Value<string>("paramset") ?? "template set") + " · " + profile;
        }

        static string Number(double value) => value.ToString("G7", Invariant);
    }
}
