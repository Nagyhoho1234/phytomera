using System;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Xml;

namespace CropSim.Core
{
    /// <summary>Portable OPC/DOCX writer: compatible with Unity .NET Standard 2.1 and .NET 8.</summary>
    public static class ReportWriter
    {
        const string W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";
        public static void WriteDocx(string path, RunReport report)
        {
            if (report == null) throw new ArgumentNullException(nameof(report));
            if (report.Days.Count == 0) throw new ArgumentException("Cannot export an empty simulation.");
            Labels.Get("report", report.Language);
            WriteDocument(path, x =>
            {
                Paragraph(x, Labels.Get("report", report.Language), true);
                Paragraph(x, Labels.Get("evidence", report.Language));
                Paragraph(x, Labels.Get("crop", report.Language) + ": " + report.Crop + "; variant " + report.Variant + "; seed " + report.Seed);
                Paragraph(x, Labels.Get("lifecycle", report.Language) + ": " + report.Lifecycle);
                Paragraph(x, string.IsNullOrEmpty(report.ProvenanceSummary) ? report.Provenance : report.ProvenanceSummary);
                string[] keys = report.Days.SelectMany(d => d.Metrics.Keys).Distinct().OrderBy(k => k, StringComparer.Ordinal).ToArray();
                bool hu = report.Language == "hu";
                Paragraph(x, hu ? "A napi mutatók összesítése" : "Summary of daily metrics", true);
                Paragraph(x, hu ? "A friss biomassza és betakarított tömeg egysége g friss tömeg. A szárazanyag egysége gDM."
                    : "Fresh biomass and fresh harvest are in grams of fresh mass. Dry-matter metrics are in gDM.");
                StartTable(x, 6);
                Row(x, hu ? new[] { "Mutató", "N", "Minimum", "Maximum", "Átlag", "Utolsó érték" } : new[] { "Metric", "N", "Minimum", "Maximum", "Mean", "Final value" }, true);
                foreach (string key in keys)
                {
                    var values = report.Days.Where(d => d.Metrics.ContainsKey(key)).Select(d => d.Metrics[key]).ToArray(); var stats = new SeriesStats(values);
                    Row(x, new[] { key.Replace('_', ' '), stats.Count.ToString(CultureInfo.InvariantCulture), Number(stats.Min), Number(stats.Max), Number(stats.Mean), Number(values.Last()) }, false);
                }
                x.WriteEndElement();
                Paragraph(x, hu ? "Kiválasztott napi mutatók" : "Selected daily metrics", true);
                Paragraph(x, hu ? "A teljes napi táblázat a metrics.tsv fájlban, a források és becslések a provenance.json fájlban találhatók." : "The complete daily table is in metrics.tsv. Sources, estimated coefficients and model limits are in provenance.json.");
                string[] selected = new[] { "height_m", "leaf_area_m2", "leaf_count", "biomass_g", "harvest_g", "thermal_time_degC_day", "yield_leaf_area_unplaced_m2_plant" }.Where(keys.Contains).ToArray();
                StartTable(x, selected.Length + 1);
                Row(x, new[] { Labels.Get("day", report.Language) }.Concat(selected.Select(k => k.Replace('_', ' '))).ToArray(), true);
                foreach (var day in report.Days)
                    Row(x, new[] { day.Day.ToString(CultureInfo.InvariantCulture) }.Concat(selected.Select(k => day.Metrics.TryGetValue(k, out double v) ? Number(v) : "")).ToArray(), false);
                x.WriteEndElement();
            });
        }

        internal static void WriteDocument(string path, Action<XmlWriter> body)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
            using (var file = File.Create(path))
            using (var zip = new ZipArchive(file, ZipArchiveMode.Create))
            {
                Text(zip, "[Content_Types].xml", "<?xml version=\"1.0\" encoding=\"utf-8\"?><Types xmlns=\"http://schemas.openxmlformats.org/package/2006/content-types\"><Default Extension=\"rels\" ContentType=\"application/vnd.openxmlformats-package.relationships+xml\"/><Default Extension=\"xml\" ContentType=\"application/xml\"/><Override PartName=\"/word/document.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml\"/></Types>");
                Text(zip, "_rels/.rels", "<?xml version=\"1.0\" encoding=\"utf-8\"?><Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\"><Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument\" Target=\"word/document.xml\"/></Relationships>");
                var entry = zip.CreateEntry("word/document.xml");
                using (var stream = entry.Open())
                using (var x = XmlWriter.Create(stream, new XmlWriterSettings { Encoding = new UTF8Encoding(false), Indent = true }))
                {
                    x.WriteStartDocument(); x.WriteStartElement("w", "document", W); x.WriteStartElement("w", "body", W);
                    body(x);
                    x.WriteStartElement("w", "sectPr", W); x.WriteStartElement("w", "pgSz", W); Attr(x, "w", "15840"); Attr(x, "h", "12240"); Attr(x, "orient", "landscape"); x.WriteEndElement();
                    x.WriteStartElement("w", "pgMar", W); foreach (string side in new[] { "top", "right", "bottom", "left" }) Attr(x, side, "720"); x.WriteEndElement(); x.WriteEndElement();
                    x.WriteEndElement(); x.WriteEndElement(); x.WriteEndDocument();
                }
            }
        }
        static string Number(double value) => value.ToString("G6", CultureInfo.InvariantCulture);
        static void Attr(XmlWriter x, string name, string value) => x.WriteAttributeString("w", name, W, value);
        internal static void StartTable(XmlWriter x, int columns)
        {
            x.WriteStartElement("w", "tbl", W); x.WriteStartElement("w", "tblPr", W);
            x.WriteStartElement("w", "tblW", W); Attr(x, "w", "14400"); Attr(x, "type", "dxa"); x.WriteEndElement();
            x.WriteStartElement("w", "tblBorders", W);
            foreach (string edge in new[] { "top", "left", "bottom", "right", "insideH", "insideV" }) { x.WriteStartElement("w", edge, W); Attr(x, "val", "single"); Attr(x, "sz", "4"); Attr(x, "color", "D9D9D9"); x.WriteEndElement(); }
            x.WriteEndElement(); x.WriteStartElement("w", "tblCellMar", W);
            foreach (string edge in new[] { "top", "left", "bottom", "right" }) { x.WriteStartElement("w", edge, W); Attr(x, "w", "90"); Attr(x, "type", "dxa"); x.WriteEndElement(); }
            x.WriteEndElement(); x.WriteEndElement(); x.WriteStartElement("w", "tblGrid", W);
            for (int i = 0; i < columns; i++) { x.WriteStartElement("w", "gridCol", W); Attr(x, "w", (14400 / columns).ToString(CultureInfo.InvariantCulture)); x.WriteEndElement(); } x.WriteEndElement();
        }
        internal static void Row(XmlWriter x, string[] cells, bool header)
        {
            x.WriteStartElement("w", "tr", W);
            if (header) { x.WriteStartElement("w", "trPr", W); x.WriteStartElement("w", "tblHeader", W); x.WriteEndElement(); x.WriteEndElement(); }
            foreach (string cell in cells) { x.WriteStartElement("w", "tc", W); x.WriteStartElement("w", "tcPr", W); if (header) { x.WriteStartElement("w", "shd", W); Attr(x, "val", "clear"); Attr(x, "fill", "E8EDF2"); x.WriteEndElement(); } x.WriteStartElement("w", "vAlign", W); Attr(x, "val", "center"); x.WriteEndElement(); x.WriteEndElement(); Paragraph(x, cell, header); x.WriteEndElement(); }
            x.WriteEndElement();
        }
        internal static void Paragraph(XmlWriter x, string text, bool bold = false)
        {
            x.WriteStartElement("w", "p", W); x.WriteStartElement("w", "pPr", W); x.WriteStartElement("w", "spacing", W); Attr(x, "after", "80"); x.WriteEndElement(); x.WriteEndElement(); x.WriteStartElement("w", "r", W);
            x.WriteStartElement("w", "rPr", W); x.WriteStartElement("w", "rFonts", W); Attr(x, "ascii", "Calibri"); Attr(x, "hAnsi", "Calibri"); x.WriteEndElement();
            if (bold) { x.WriteStartElement("w", "b", W); x.WriteEndElement(); }
            x.WriteStartElement("w", "sz", W); Attr(x, "val", "20"); x.WriteEndElement(); x.WriteEndElement();
            x.WriteStartElement("w", "t", W); x.WriteAttributeString("xml", "space", "http://www.w3.org/XML/1998/namespace", "preserve"); x.WriteString(text ?? ""); x.WriteEndElement(); x.WriteEndElement(); x.WriteEndElement();
        }
        static void Text(ZipArchive zip, string name, string text)
        {
            using (var writer = new StreamWriter(zip.CreateEntry(name).Open(), new UTF8Encoding(false))) writer.Write(text);
        }
    }
}
