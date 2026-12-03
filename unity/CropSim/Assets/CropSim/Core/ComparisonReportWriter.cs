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

        public static void Write(string directory, RunReport a, RunReport b, ComparisonAlignment alignment)
        {
            if (a == null || b == null || a.Days.Count == 0 || b.Days.Count == 0)
                throw new ArgumentException("Two committed runs are needed for a paired report.");
            var frames = ComparisonModel.Align(a, b, alignment);
            var sourceA = ComparisonModel.ParseObject(a.Provenance);
            var sourceB = ComparisonModel.ParseObject(b.Provenance);
            Directory.CreateDirectory(directory);
            File.WriteAllText(Path.Combine(directory, "comparison.tsv"), ComparisonModel.AlignedTsv(a, b, alignment));
            File.WriteAllText(Path.Combine(directory, "provenance-A.json"), a.Provenance);
            File.WriteAllText(Path.Combine(directory, "provenance-B.json"), b.Provenance);
            ReportWriter.WriteDocument(Path.Combine(directory, "comparison.docx"), xml =>
            {
                ReportWriter.Paragraph(xml, "Paired simulation report", true);
                ReportWriter.Paragraph(xml, RunReport.EvidenceStatement);
                ReportWriter.Paragraph(xml, ComparisonModel.AlignmentLabel(alignment) + " · Difference B − A");
                ReportWriter.Paragraph(xml, "A and B refer to separate committed simulations. Empty cells in comparison.tsv identify unavailable days or metrics. Differences use aligned days with both values present.");
                ReportWriter.StartTable(xml, 3);
                ReportWriter.Row(xml, new[] { "Run identity", "A", "B" }, true);
                ReportWriter.Row(xml, new[] { "Crop and model", RunLabel(a, sourceA), RunLabel(b, sourceB) }, false);
                ReportWriter.Row(xml, new[] { "Biological seed", a.Seed.ToString(Invariant), b.Seed.ToString(Invariant) }, false);
                ReportWriter.Row(xml, new[] { "Last committed day and stop", ComparisonModel.EndLabel(a), ComparisonModel.EndLabel(b) }, false);
                ReportWriter.Row(xml, new[] { "Emergence day", Day(a.EmergenceDay), Day(b.EmergenceDay) }, false);
                ReportWriter.Row(xml, new[] { "Final state hash", a.Days.Last().StateHash, b.Days.Last().StateHash }, false);
                ReportWriter.Row(xml, new[] { "Native provenance with source labels", "provenance-A.json", "provenance-B.json" }, false);
                xml.WriteEndElement();

                ReportWriter.Paragraph(xml, "Metrics on overlapping aligned days", true);
                ReportWriter.StartTable(xml, 5);
                ReportWriter.Row(xml, new[] { "Metric", "Paired days", "Mean B − A", "Last paired day", "Last B − A" }, true);
                foreach (string metric in ComparisonModel.Metrics(a, b))
                {
                    var paired = frames.Select(frame => (frame.Day, Delta: frame.Delta(metric))).Where(item => item.Delta.HasValue).ToArray();
                    string[] row = paired.Length == 0 ? new[] { ComparisonModel.MetricLabel(metric), "0", "Unavailable", "Unavailable", "Unavailable" }
                        : new[] { ComparisonModel.MetricLabel(metric), paired.Length.ToString(Invariant), Number(new SeriesStats(paired.Select(item => item.Delta.Value)).Mean), Day(paired.Last().Day), Number(paired.Last().Delta.Value) };
                    ReportWriter.Row(xml, row, false);
                }
                xml.WriteEndElement();

                var differences = ComparisonModel.ExecutedDifferences(a, b);
                if (differences.Count == 0) return;
                ReportWriter.Paragraph(xml, "Scenario input differences", true);
                ReportWriter.Paragraph(xml, "These differences come from committed native inputs and parameter records. The paired manifest stores submitted drafts separately when available.");
                ReportWriter.StartTable(xml, 3);
                ReportWriter.Row(xml, new[] { "Input path", "A", "B" }, true);
                foreach (var row in differences.Take(120)) ReportWriter.Row(xml, new[] { row.Path, Short(row.A), Short(row.B) }, false);
                xml.WriteEndElement();
                if (differences.Count > 120) ReportWriter.Paragraph(xml, (differences.Count - 120).ToString(Invariant) + " further input differences are available in the committed comparison view and the native inputs in the paired manifest.");
            });
        }

        public static string RunLabel(RunReport report, JObject source)
        {
            var resolved = source["resolved_inputs"] as JObject;
            string profile = resolved?["model_profile"]?.Value<string>("id") ?? report.Variant;
            return report.Crop + " · " + (resolved?.Value<string>("paramset") ?? "template set") + " · " + profile;
        }

        static string Number(double value) => value.ToString("G7", Invariant);
        static string Day(int? day) => day.HasValue ? day.Value.ToString(Invariant) : "Unavailable";
        static string Short(string value) => value == null ? "Unavailable" : value.Length <= 240 ? value : value.Substring(0, 237) + "…";
    }
}
