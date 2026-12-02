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
                    Paragraph(x, Labels.Get("report", report.Language), true);
                    Paragraph(x, Labels.Get("evidence", report.Language));
                    Paragraph(x, Labels.Get("crop", report.Language) + ": " + report.Crop + "; variant " + report.Variant + "; seed " + report.Seed);
                    Paragraph(x, Labels.Get("lifecycle", report.Language) + ": " + report.Lifecycle);
                    Paragraph(x, report.Provenance);
                    string[] keys = report.Days.SelectMany(d => d.Metrics.Keys).Distinct().OrderBy(k => k, StringComparer.Ordinal).ToArray();
                    x.WriteStartElement("w", "tbl", W);
                    x.WriteStartElement("w", "tblPr", W); x.WriteStartElement("w", "tblW", W); x.WriteAttributeString("w", "w", W, "0"); x.WriteAttributeString("w", "type", W, "auto"); x.WriteEndElement(); x.WriteEndElement();
                    x.WriteStartElement("w", "tblGrid", W);
                    for (int i = 0; i < keys.Length + 2; i++) { x.WriteStartElement("w", "gridCol", W); x.WriteAttributeString("w", "w", W, (14000 / (keys.Length + 2)).ToString(CultureInfo.InvariantCulture)); x.WriteEndElement(); }
                    x.WriteEndElement();
                    Row(x, new[] { Labels.Get("day", report.Language), "stage" }.Concat(keys).ToArray(), true);
                    foreach (var day in report.Days)
                        Row(x, new[] { day.Day.ToString(CultureInfo.InvariantCulture), day.Stage }.Concat(keys.Select(k => day.Metrics.TryGetValue(k, out double v) ? v.ToString("G8", CultureInfo.InvariantCulture) : "")).ToArray(), false);
                    x.WriteEndElement();
                    x.WriteStartElement("w", "sectPr", W); x.WriteStartElement("w", "pgSz", W); x.WriteAttributeString("w", "w", W, "16838"); x.WriteAttributeString("w", "h", W, "11906"); x.WriteAttributeString("w", "orient", W, "landscape"); x.WriteEndElement(); x.WriteEndElement();
                    x.WriteEndElement(); x.WriteEndElement(); x.WriteEndDocument();
                }
            }
        }
        static void Row(XmlWriter x, string[] cells, bool header)
        {
            x.WriteStartElement("w", "tr", W);
            if (header) { x.WriteStartElement("w", "trPr", W); x.WriteStartElement("w", "tblHeader", W); x.WriteEndElement(); x.WriteEndElement(); }
            foreach (string cell in cells) { x.WriteStartElement("w", "tc", W); Paragraph(x, cell, header); x.WriteEndElement(); }
            x.WriteEndElement();
        }
        static void Paragraph(XmlWriter x, string text, bool bold = false)
        {
            x.WriteStartElement("w", "p", W); x.WriteStartElement("w", "r", W);
            if (bold) { x.WriteStartElement("w", "rPr", W); x.WriteStartElement("w", "b", W); x.WriteEndElement(); x.WriteEndElement(); }
            x.WriteStartElement("w", "t", W); x.WriteAttributeString("xml", "space", "http://www.w3.org/XML/1998/namespace", "preserve"); x.WriteString(text ?? ""); x.WriteEndElement(); x.WriteEndElement(); x.WriteEndElement();
        }
        static void Text(ZipArchive zip, string name, string text)
        {
            using (var writer = new StreamWriter(zip.CreateEntry(name).Open(), new UTF8Encoding(false))) writer.Write(text);
        }
    }
}
