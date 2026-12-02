// WP-05 spike S4. Engine-free, C# 9, netstandard2.1-compatible. Shared by spikes\dotnet_docx (linked file)
// and spikes\unity_docx\DocxSpike (copy under Assets\Scripts; keep both in sync, see RESULTS.md).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using DocumentFormat.OpenXml;
using DocumentFormat.OpenXml.Packaging;
using DocumentFormat.OpenXml.Validation;
using DocumentFormat.OpenXml.Wordprocessing;
using DW = DocumentFormat.OpenXml.Drawing.Wordprocessing;
using A = DocumentFormat.OpenXml.Drawing;
using PIC = DocumentFormat.OpenXml.Drawing.Pictures;

namespace CropSimSpike
{
    public sealed class DocxBuildResult
    {
        public double BuildMs;
        public double ValidateMs;
        public int ValidationErrors;
        public List<string> ErrorMessages = new List<string>();
        public long FileBytes;
    }

    public static class SpikeDocx
    {
        public const string HuSample = "őűáéíóöüú ŐŰ"; // őűáéíóöüú ŐŰ

        /// <summary>Formats 1234.5 and a fixed date with hu-HU and en-GB. Used for the document and the log.</summary>
        public static List<string> CultureLines()
        {
            var lines = new List<string>();
            var date = new DateTime(2026, 12, 2, 14, 5, 9, DateTimeKind.Unspecified);
            foreach (var name in new[] { "hu-HU", "en-GB" })
            {
                CultureInfo ci;
                try { ci = new CultureInfo(name); }
                catch (Exception e) { lines.Add(name + " culture unavailable: " + e.GetType().Name); continue; }
                string num = (1234.5).ToString("N1", ci);
                string cur = (1234.5).ToString("F2", ci);
                string dshort = date.ToString("d", ci);
                string dlong = date.ToString("D", ci);
                string dtime = date.ToString("g", ci);
                string month = ci.DateTimeFormat.GetMonthName(12);
                lines.Add(name + " number N1: " + num + " | F2: " + cur + " | date d: " + dshort + " | D: " + dlong + " | g: " + dtime + " | month: " + month);
                lines.Add(name + " codepoints N1: " + string.Join(" ", num.Select(c => ((int)c).ToString("X4"))));
            }
            return lines;
        }

        public static DocxBuildResult BuildAndValidate(string path, IList<string> cultureLines)
        {
            var r = new DocxBuildResult();
            var sw = Stopwatch.StartNew();
            Build(path, cultureLines);
            r.BuildMs = sw.Elapsed.TotalMilliseconds;
            r.FileBytes = new FileInfo(path).Length;
            sw.Restart();
            r.ErrorMessages = Validate(path);
            r.ValidateMs = sw.Elapsed.TotalMilliseconds;
            r.ValidationErrors = r.ErrorMessages.Count;
            return r;
        }

        public static List<string> Validate(string path)
        {
            var msgs = new List<string>();
            using (var doc = WordprocessingDocument.Open(path, false))
            {
                var validator = new OpenXmlValidator(FileFormatVersions.Office2019);
                foreach (var e in validator.Validate(doc))
                    msgs.Add(e.ErrorType + " | " + e.Description + " | " + (e.Path != null ? e.Path.XPath : "") + " | " + (e.Part != null ? e.Part.Uri.ToString() : ""));
            }
            return msgs;
        }

        public static void Build(string path, IList<string> cultureLines)
        {
            string dir = Path.GetDirectoryName(Path.GetFullPath(path));
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
            if (File.Exists(path)) File.Delete(path);

            using (var doc = WordprocessingDocument.Create(path, WordprocessingDocumentType.Document))
            {
                var main = doc.AddMainDocumentPart();
                main.Document = new Document();
                var body = new Body();
                main.Document.Append(body);

                AddStyles(main);
                string headerId = AddHeaderFooter(main, out string footerId);

                // Title + metadata
                body.Append(Para("CropSim DOCX spike / CropSim DOCX próba", "Title", "en-GB"));
                body.Append(Para("Simulated data, no real observations.", null, "en-GB"));
                body.Append(Para("Szimulált adatok, nem valós megfigyelések.", null, "hu-HU"));

                body.Append(Para("1. English section", "Heading1", "en-GB"));
                body.Append(Para("This paragraph is written in English. Tomato (Solanum lycopersicum) is the flagship crop; the report includes a stage table, a chart and provenance.", null, "en-GB"));
                body.Append(Para("1.1 Subsection", "Heading2", "en-GB"));
                body.Append(Para("Second level heading with ordinary body text.", null, "en-GB"));

                body.Append(Para("2. Magyar fejezet", "Heading1", "hu-HU"));
                body.Append(Para("Ez a bekezdés magyarul íródott: " + HuSample + ". A paradicsom a fő növény; a jelentés fenológiai táblázatot, ábrát és származási adatokat tartalmaz.", null, "hu-HU"));
                body.Append(Para("2.1 Alfejezet", "Heading2", "hu-HU"));
                body.Append(Para("Újabb szintű címsor, üzemi szöveggel: árvíztűrő tükörfúrógép.", null, "hu-HU"));

                body.Append(Para("3. Culture formatting / Kulturális formázás", "Heading1", "en-GB"));
                foreach (var line in cultureLines) body.Append(Para(line, null, "en-GB"));

                body.Append(Para("4. Table / Táblázat", "Heading1", "en-GB"));
                body.Append(BuildTable());

                body.Append(Para("5. Image / Ábra", "Heading1", "en-GB"));
                byte[] png = PngFactory.CreateChart(1200, 800);
                body.Append(ImagePara(main, png, 1200, 800));
                body.Append(Para("Figure 1. Generated 1200 x 800 PNG / 1. ábra. Kóddal generált PNG.", "Caption", "en-GB"));

                body.Append(new SectionProperties(
                    new HeaderReference { Type = HeaderFooterValues.Default, Id = headerId },
                    new FooterReference { Type = HeaderFooterValues.Default, Id = footerId },
                    new PageSize { Width = 11906U, Height = 16838U },
                    new PageMargin { Top = 1417, Right = 1417, Bottom = 1417, Left = 1417, Header = 708U, Footer = 708U, Gutter = 0U }));

                doc.PackageProperties.Title = "CropSim DOCX spike";
                doc.PackageProperties.Creator = "CropSim";
                doc.PackageProperties.Created = new DateTime(2026, 12, 2, 12, 0, 0, DateTimeKind.Utc);
                doc.PackageProperties.Modified = doc.PackageProperties.Created;
                doc.PackageProperties.Language = "hu-HU";
                main.Document.Save();
            }
        }

        // ---- building blocks -------------------------------------------------------------

        static Paragraph Para(string text, string style, string lang)
        {
            var rp = new RunProperties(new Languages { Val = lang });
            var p = new Paragraph();
            if (style != null) p.Append(new ParagraphProperties(new ParagraphStyleId { Val = style }));
            p.Append(new Run(rp, new Text(text) { Space = SpaceProcessingModeValues.Preserve }));
            return p;
        }

        static Table BuildTable()
        {
            var table = new Table();
            table.Append(new TableProperties(
                new TableStyle { Val = "TableGrid" },
                new TableWidth { Width = "5000", Type = TableWidthUnitValues.Pct },
                new TableLook { Val = "04A0", FirstRow = true, LastRow = false, FirstColumn = true, LastColumn = false, NoHorizontalBand = false, NoVerticalBand = true }));
            var grid = new TableGrid();
            for (int c = 0; c < 6; c++) grid.Append(new GridColumn { Width = "1500" });
            table.Append(grid);

            string[] headers = { "Day / Nap", "Stage / Fenológia", "Height / Magasság (cm)", "LAI", "Biomass / Biomász (g)", "Note / Megjegyzés" };
            var hr = new TableRow(new TableRowProperties(new TableHeader(), new CantSplit()));
            foreach (var h in headers) hr.Append(Cell(h, true, "en-GB"));
            table.Append(hr);

            var hu = new CultureInfo("hu-HU");
            for (int i = 1; i <= 50; i++)
            {
                var tr = new TableRow(new TableRowProperties(new CantSplit()));
                double height = 2.0 + i * 1.9;
                double lai = 0.05 * i * i / 25.0;
                double bm = 0.5 * i * Math.Sqrt(i);
                tr.Append(Cell(i.ToString(CultureInfo.InvariantCulture), false, "en-GB"));
                tr.Append(Cell(i < 15 ? "vegetative / változás" : i < 35 ? "flowering / virágzás" : "fruit / termés", false, "hu-HU"));
                tr.Append(Cell(height.ToString("N1", hu), false, "hu-HU"));
                tr.Append(Cell(lai.ToString("N2", hu), false, "hu-HU"));
                tr.Append(Cell(bm.ToString("N1", hu), false, "hu-HU"));
                tr.Append(Cell(i % 7 == 0 ? HuSample : "-", false, "hu-HU"));
                table.Append(tr);
            }
            return table;
        }

        static TableCell Cell(string text, bool header, string lang)
        {
            var rp = new RunProperties();
            if (header) rp.Append(new Bold());
            rp.Append(new Languages { Val = lang });
            var tc = new TableCell(new TableCellProperties(new TableCellWidth { Width = "1500", Type = TableWidthUnitValues.Dxa }));
            tc.Append(new Paragraph(new Run(rp, new Text(text) { Space = SpaceProcessingModeValues.Preserve })));
            return tc;
        }

        static string AddHeaderFooter(MainDocumentPart main, out string footerId)
        {
            var hp = main.AddNewPart<HeaderPart>();
            hp.Header = new Header(new Paragraph(
                new ParagraphProperties(new ParagraphStyleId { Val = "Header" }),
                new Run(new Text("CropSim spike S4 / CropSim próba S4 - simulated data / szimulált adatok"))));
            hp.Header.Save();

            var fp = main.AddNewPart<FooterPart>();
            var para = new Paragraph(new ParagraphProperties(new ParagraphStyleId { Val = "Footer" }, new Justification { Val = JustificationValues.Center }));
            para.Append(new Run(new Text("Page / Oldal ") { Space = SpaceProcessingModeValues.Preserve }));
            para.Append(Field("PAGE", "1"));
            para.Append(new Run(new Text(" / ") { Space = SpaceProcessingModeValues.Preserve }));
            para.Append(Field("NUMPAGES", "1"));
            fp.Footer = new Footer(para);
            fp.Footer.Save();
            footerId = main.GetIdOfPart(fp);
            return main.GetIdOfPart(hp);
        }

        static SimpleField Field(string instr, string cached)
        {
            return new SimpleField(new Run(new Text(cached))) { Instruction = instr };
        }

        static void AddStyles(MainDocumentPart main)
        {
            var sp = main.AddNewPart<StyleDefinitionsPart>();
            var styles = new Styles(
                new DocDefaults(
                    new RunPropertiesDefault(new RunPropertiesBaseStyle(
                        new RunFonts { Ascii = "Calibri", HighAnsi = "Calibri", EastAsia = "Calibri", ComplexScript = "Calibri" },
                        new FontSize { Val = "22" }, new FontSizeComplexScript { Val = "22" },
                        new Languages { Val = "en-GB", EastAsia = "en-US", Bidi = "ar-SA" })),
                    new ParagraphPropertiesDefault(new ParagraphPropertiesBaseStyle(new SpacingBetweenLines { After = "120", Line = "264", LineRule = LineSpacingRuleValues.Auto }))),
                new Style(new StyleName { Val = "Normal" }, new PrimaryStyle()) { Type = StyleValues.Paragraph, StyleId = "Normal", Default = true },
                new Style(new StyleName { Val = "Default Paragraph Font" }, new UIPriority { Val = 1 }, new SemiHidden(), new UnhideWhenUsed())
                { Type = StyleValues.Character, StyleId = "DefaultParagraphFont", Default = true },
                new Style(new StyleName { Val = "Normal Table" }, new UIPriority { Val = 99 }, new SemiHidden(), new UnhideWhenUsed(),
                    new StyleTableProperties(new TableIndentation { Width = 0, Type = TableWidthUnitValues.Dxa },
                        new TableCellMarginDefault(new TopMargin { Width = "0", Type = TableWidthUnitValues.Dxa }, new TableCellLeftMargin { Width = 108, Type = TableWidthValues.Dxa },
                            new BottomMargin { Width = "0", Type = TableWidthUnitValues.Dxa }, new TableCellRightMargin { Width = 108, Type = TableWidthValues.Dxa })))
                { Type = StyleValues.Table, StyleId = "TableNormal", Default = true },
                HeadingStyle("Heading1", "heading 1", 0, "32", "1F3864", "360", "120"),
                HeadingStyle("Heading2", "heading 2", 1, "26", "2F5496", "240", "80"),
                new Style(new StyleName { Val = "Title" }, new BasedOn { Val = "Normal" }, new NextParagraphStyle { Val = "Normal" }, new PrimaryStyle(),
                    new StyleParagraphProperties(new SpacingBetweenLines { After = "240" }),
                    new StyleRunProperties(new Bold(), new FontSize { Val = "44" }, new FontSizeComplexScript { Val = "44" }))
                { Type = StyleValues.Paragraph, StyleId = "Title" },
                new Style(new StyleName { Val = "caption" }, new BasedOn { Val = "Normal" }, new NextParagraphStyle { Val = "Normal" }, new PrimaryStyle(),
                    new StyleRunProperties(new Italic(), new FontSize { Val = "18" }, new FontSizeComplexScript { Val = "18" }))
                { Type = StyleValues.Paragraph, StyleId = "Caption" },
                new Style(new StyleName { Val = "header" }, new BasedOn { Val = "Normal" }, new UIPriority { Val = 99 },
                    new StyleRunProperties(new Color { Val = "595959" }, new FontSize { Val = "18" }))
                { Type = StyleValues.Paragraph, StyleId = "Header" },
                new Style(new StyleName { Val = "footer" }, new BasedOn { Val = "Normal" }, new UIPriority { Val = 99 },
                    new StyleRunProperties(new Color { Val = "595959" }, new FontSize { Val = "18" }))
                { Type = StyleValues.Paragraph, StyleId = "Footer" },
                new Style(new StyleName { Val = "Table Grid" }, new BasedOn { Val = "TableNormal" }, new UIPriority { Val = 39 },
                    new StyleTableProperties(new TableBorders(
                        new TopBorder { Val = BorderValues.Single, Size = 4, Space = 0, Color = "808080" },
                        new LeftBorder { Val = BorderValues.Single, Size = 4, Space = 0, Color = "808080" },
                        new BottomBorder { Val = BorderValues.Single, Size = 4, Space = 0, Color = "808080" },
                        new RightBorder { Val = BorderValues.Single, Size = 4, Space = 0, Color = "808080" },
                        new InsideHorizontalBorder { Val = BorderValues.Single, Size = 4, Space = 0, Color = "808080" },
                        new InsideVerticalBorder { Val = BorderValues.Single, Size = 4, Space = 0, Color = "808080" })))
                { Type = StyleValues.Table, StyleId = "TableGrid" });
            sp.Styles = styles;
            sp.Styles.Save();
        }

        static Style HeadingStyle(string id, string name, int outline, string size, string color, string before, string after)
        {
            return new Style(
                new StyleName { Val = name }, new BasedOn { Val = "Normal" }, new NextParagraphStyle { Val = "Normal" }, new PrimaryStyle(),
                new StyleParagraphProperties(new KeepNext(), new KeepLines(), new SpacingBetweenLines { Before = before, After = after }, new OutlineLevel { Val = outline }),
                new StyleRunProperties(new Bold(), new Color { Val = color }, new FontSize { Val = size }, new FontSizeComplexScript { Val = size }))
            { Type = StyleValues.Paragraph, StyleId = id };
        }

        static Paragraph ImagePara(MainDocumentPart main, byte[] png, int wpx, int hpx)
        {
            var ip = main.AddImagePart(ImagePartType.Png);
            using (var ms = new MemoryStream(png)) ip.FeedData(ms);
            string rid = main.GetIdOfPart(ip);
            // 150 dpi equivalent: 1200 px = 8 in -> 7315200 EMU; 800 px = 5.333 in -> 4876800 EMU
            long cx = (long)wpx * 6096, cy = (long)hpx * 6096;
            var drawing = new Drawing(new DW.Inline(
                new DW.Extent { Cx = cx, Cy = cy },
                new DW.EffectExtent { LeftEdge = 0, TopEdge = 0, RightEdge = 0, BottomEdge = 0 },
                new DW.DocProperties { Id = 1U, Name = "Picture 1", Description = "Generated chart" },
                new DW.NonVisualGraphicFrameDrawingProperties(new A.GraphicFrameLocks { NoChangeAspect = true }),
                new A.Graphic(new A.GraphicData(
                    new PIC.Picture(
                        new PIC.NonVisualPictureProperties(new PIC.NonVisualDrawingProperties { Id = 0U, Name = "chart.png" }, new PIC.NonVisualPictureDrawingProperties()),
                        new PIC.BlipFill(new A.Blip { Embed = rid }, new A.Stretch(new A.FillRectangle())),
                        new PIC.ShapeProperties(new A.Transform2D(new A.Offset { X = 0L, Y = 0L }, new A.Extents { Cx = cx, Cy = cy }),
                            new A.PresetGeometry(new A.AdjustValueList()) { Preset = A.ShapeTypeValues.Rectangle })))
                { Uri = "http://schemas.openxmlformats.org/drawingml/2006/picture" }))
            { DistanceFromTop = 0U, DistanceFromBottom = 0U, DistanceFromLeft = 0U, DistanceFromRight = 0U });
            return new Paragraph(new ParagraphProperties(new Justification { Val = JustificationValues.Center }), new Run(drawing));
        }
    }

    /// <summary>Minimal PNG writer (RGB 8-bit, zlib via DeflateStream) so no image library is needed.</summary>
    public static class PngFactory
    {
        public static byte[] CreateChart(int w, int h)
        {
            var px = new byte[w * h * 3];
            for (int i = 0; i < px.Length; i += 3) { px[i] = 255; px[i + 1] = 255; px[i + 2] = 255; }
            int left = 80, right = w - 40, top = 40, bottom = h - 80;
            // grid and axes
            for (int g = 0; g <= 10; g++)
            {
                int x = left + (right - left) * g / 10, y = top + (bottom - top) * g / 10;
                Line(px, w, x, top, x, bottom, 220, 220, 220);
                Line(px, w, left, y, right, y, 220, 220, 220);
            }
            Line(px, w, left, bottom, right, bottom, 0, 0, 0);
            Line(px, w, left, top, left, bottom, 0, 0, 0);
            // two logistic growth curves
            int px0 = -1, py0 = -1, qx0 = -1, qy0 = -1;
            for (int x = left; x <= right; x++)
            {
                double t = (double)(x - left) / (right - left);
                double a = 1.0 / (1.0 + Math.Exp(-10 * (t - 0.45)));
                double b = 0.8 / (1.0 + Math.Exp(-8 * (t - 0.6)));
                int ya = bottom - (int)(a * (bottom - top)), yb = bottom - (int)(b * (bottom - top));
                if (px0 >= 0) { Line(px, w, px0, py0, x, ya, 200, 30, 30); Line(px, w, px0, py0 + 1, x, ya + 1, 200, 30, 30); Line(px, w, qx0, qy0, x, yb, 30, 80, 200); Line(px, w, qx0, qy0 + 1, x, yb + 1, 30, 80, 200); }
                px0 = x; py0 = ya; qx0 = x; qy0 = yb;
            }
            return Encode(px, w, h);
        }

        static void Line(byte[] px, int w, int x0, int y0, int x1, int y1, byte r, byte g, byte b)
        {
            int dx = Math.Abs(x1 - x0), sx = x0 < x1 ? 1 : -1, dy = -Math.Abs(y1 - y0), sy = y0 < y1 ? 1 : -1, err = dx + dy;
            int h = px.Length / 3 / w;
            while (true)
            {
                if (x0 >= 0 && x0 < w && y0 >= 0 && y0 < h) { int i = (y0 * w + x0) * 3; px[i] = r; px[i + 1] = g; px[i + 2] = b; }
                if (x0 == x1 && y0 == y1) break;
                int e2 = 2 * err;
                if (e2 >= dy) { err += dy; x0 += sx; }
                if (e2 <= dx) { err += dx; y0 += sy; }
            }
        }

        static byte[] Encode(byte[] px, int w, int h)
        {
            var raw = new byte[(w * 3 + 1) * h];
            for (int y = 0; y < h; y++) { raw[y * (w * 3 + 1)] = 0; Buffer.BlockCopy(px, y * w * 3, raw, y * (w * 3 + 1) + 1, w * 3); }
            byte[] z;
            using (var ms = new MemoryStream())
            {
                ms.WriteByte(0x78); ms.WriteByte(0x9C);
                using (var ds = new DeflateStream(ms, CompressionLevel.Optimal, true)) ds.Write(raw, 0, raw.Length);
                uint ad = Adler32(raw);
                ms.WriteByte((byte)(ad >> 24)); ms.WriteByte((byte)(ad >> 16)); ms.WriteByte((byte)(ad >> 8)); ms.WriteByte((byte)ad);
                z = ms.ToArray();
            }
            using (var o = new MemoryStream())
            {
                o.Write(new byte[] { 0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A }, 0, 8);
                var ihdr = new byte[13];
                Be(ihdr, 0, (uint)w); Be(ihdr, 4, (uint)h); ihdr[8] = 8; ihdr[9] = 2;
                Chunk(o, "IHDR", ihdr); Chunk(o, "IDAT", z); Chunk(o, "IEND", new byte[0]);
                return o.ToArray();
            }
        }

        static void Be(byte[] b, int o, uint v) { b[o] = (byte)(v >> 24); b[o + 1] = (byte)(v >> 16); b[o + 2] = (byte)(v >> 8); b[o + 3] = (byte)v; }

        static void Chunk(Stream s, string type, byte[] data)
        {
            var len = new byte[4]; Be(len, 0, (uint)data.Length); s.Write(len, 0, 4);
            var td = new byte[4 + data.Length];
            Encoding.ASCII.GetBytes(type, 0, 4, td, 0); Buffer.BlockCopy(data, 0, td, 4, data.Length);
            s.Write(td, 0, td.Length);
            var crc = new byte[4]; Be(crc, 0, Crc32(td)); s.Write(crc, 0, 4);
        }

        static uint[] table;
        static uint Crc32(byte[] d)
        {
            if (table == null)
            {
                var t = new uint[256];
                for (uint n = 0; n < 256; n++) { uint c = n; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320u ^ (c >> 1) : c >> 1; t[n] = c; }
                table = t;
            }
            uint crc = 0xFFFFFFFFu;
            foreach (var b in d) crc = table[(crc ^ b) & 0xFF] ^ (crc >> 8);
            return crc ^ 0xFFFFFFFFu;
        }

        static uint Adler32(byte[] d)
        {
            uint a = 1, b = 0;
            foreach (var x in d) { a = (a + x) % 65521; b = (b + a) % 65521; }
            return (b << 16) | a;
        }
    }
}
