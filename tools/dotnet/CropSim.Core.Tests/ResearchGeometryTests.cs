using System.IO.Compression;
using CropSim.Core;
using Newtonsoft.Json.Linq;

static class ResearchGeometryTests
{
    internal static void Register(Action<string, Action> check)
    {
        string fixtures = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory,
            "../../../../../../tests/data/single_plant/research"));
        string openingPath = Path.Combine(fixtures, "ctrlplant-ref-d1s1-dat1.csrun.gz");
        var openingRun = new Lazy<ResearchRun>(() => ResearchRunImporter.Load(openingPath));

        check("W4 projection reconstructs the native DAT 0 dimensions and one-sided optics area", () =>
        {
            var run = openingRun.Value;
            var frame = ResearchGeometry.Create(run.Days[0], run.Metadata).ToDictionary(row => row.Organ.Id);
            Require(frame.Count == 9, "Opening geometry matches the complete attached native inventory.");
            Require(frame.Values.All(row => row.Organ.BirthDay == 0 && row.Organ.Attached), "Only issued attached organs are projected.");

            var stem = frame[2];
            Equal(0.012288598565332752, stem.Tip.Y);
            Equal(0.007277267474958133, stem.Radius * 2);
            Equal(0, stem.Tip.X);
            Equal(0, stem.Tip.Z);
            EqualPoint(stem.Tip, frame[5].Origin);
            EqualPoint(frame[5].Tip, frame[8].Origin);

            EqualPoint(stem.Tip, frame[3].Origin);
            EqualPoint(stem.Tip, frame[4].Origin);
            Require(frame[3].Tip.X > 0 && frame[4].Tip.X < 0, "Cotyledons point in opposite directions.");
            Equal(5, Length(frame[3].Tip - frame[3].Origin) / Length(frame[3].BaseRight - frame[3].BaseLeft));
            Equal(1, Length(frame[6].Tip - frame[6].Origin) / Length(frame[6].BaseRight - frame[6].BaseLeft));
            Equal(frame[6].Origin.Y, frame[6].Tip.Y);
            Require(frame[6].Tip.Z > 0 && frame[7].Tip.Z < 0, "Rank one pair uses the native 90° and 270° azimuths.");
            Require(frame[9].Tip.X < 0 && frame[9].Tip.Z < 0, "Rank two uses the native 227° azimuth.");
            Equal(Math.Cos(70 * Math.PI / 180), (frame[9].Tip.Y - frame[9].Origin.Y) / Length(frame[9].Tip - frame[9].Origin));
            Equal(0.001438265285100008, frame.Values.Sum(Area));
        });

        check("W4 geometry uses declared dimensions and checks absent, partial and misplaced dimensions", () =>
        {
            var modified = ReadNative(openingPath);
            modified["snapshots"][0]["organs"][1]["stem_length_m"] = 0.025;
            modified["snapshots"][0]["organs"][2]["intrinsic_lamina_area_m2"] = 0.0002;
            var run = ImportTemporary(modified);
            var frame = ResearchGeometry.Create(run.Days[0], run.Metadata);
            Equal(0.025, frame[1].Tip.Y);
            Equal(0.0002, Area(frame[2]));
            var row = (JObject)modified["snapshots"][0]["organs"][1];
            row.Remove("stem_length_m");
            RejectInvalid(() => ImportTemporary(modified));
            row.Remove("stem_diameter_m");
            row.Remove("intrinsic_lamina_area_m2");
            run = ImportTemporary(modified);
            Require(ResearchGeometry.Create(run.Days[0], run.Metadata) == null, "Missing geometry leaves the inventory displayable.");
            row["stem_length_m"] = -0.025;
            row["stem_diameter_m"] = 0.01;
            row["intrinsic_lamina_area_m2"] = 0;
            RejectInvalid(() => ImportTemporary(modified));
            row["stem_length_m"] = 0.025;
            row["intrinsic_lamina_area_m2"] = 0.0001;
            RejectInvalid(() => ImportTemporary(modified));
        });

        check("W4 geometry requires its frozen native pose convention while inventory stays readable", () =>
        {
            var modified = ReadNative(openingPath);
            var resolved = (JObject)modified["implementation"]["resolved_parameters"];
            var pose = (JObject)resolved["equivalent_leaf_geometry"];
            pose["phyllotaxis_deg"] = 120;
            var run = ImportTemporary(modified);
            Require(!ResearchGeometry.Supports(run.Metadata) && ResearchGeometry.Create(run.Days[0], run.Metadata) == null,
                "Modified pose convention does not silently reuse the frozen pose.");
            Require(run.Days[0].Organs.Count == 9, "The historical inventory remains accessible.");
            resolved.Remove("equivalent_leaf_geometry");
            run = ImportTemporary(modified);
            Require(!ResearchGeometry.Supports(run.Metadata), "A missing pose declaration does not supply a default.");
        });

        string fullPath = Environment.GetEnvironmentVariable("CROPSIM_RESEARCH_GEOMETRY_FULL") ??
            Path.Combine(fixtures, "ctrlplant-ref-d1s1-dat80-depth1.csrun.gz");
        if (File.Exists(fullPath))
            check("W4 full trajectory projects only attached organs and follows all three native branch axes", () =>
            {
                var run = ResearchRunImporter.Load(fullPath);
                Require(run.Metadata.CaseId == "CTRLPLANT-REF-D1S1" && run.Metadata.CommittedDay == 80, "Expected the native REF DAT 80 sample.");
                var native = ReadNative(fullPath);
                for (int day = 0; day <= 80; ++day)
                {
                    var attached = run.Days[day].Organs.Where(organ => organ.Attached);
                    var frame = ResearchGeometry.Create(run.Days[day], run.Metadata);
                    Require(frame.Select(row => row.Organ).SequenceEqual(attached), $"Attached identity sequence at DAT {day}.");
                    foreach (var row in frame.Where(row => row.Organ.AxisId != 0 && row.Organ.Kind == "internode"))
                    {
                        var parent = frame.Single(geometry => geometry.Organ.Id == row.Organ.ParentId);
                        EqualPoint(parent.Tip, row.Origin);
                        var delta = row.Tip - row.Origin;
                        Equal(row.Organ.StemLengthM.Value, Length(delta));
                        Equal(row.Organ.StemLengthM.Value * Math.Sqrt(3) / 2, delta.Y);
                    }
                    if (day < 80) Equal(native["days"][day]["opening_lamina_area_m2"].Value<double>(), frame.Sum(Area));
                }

                var endpoint = ResearchGeometry.Create(run.Days[80], run.Metadata);
                Require(endpoint.Where(row => row.Organ.Kind == "internode").Select(row => row.Organ.AxisId)
                    .Distinct().OrderBy(axis => axis).SequenceEqual(new[] { 0, 1, 2, 7 }), "Native axes 0, 1, 2, and 7 are visible.");
                Require(endpoint.Any(row => row.Organ.Kind == "fruit" && row.Organ.Ripe && row.Radius > 0), "Endpoint has attached ripe geometry.");
            });

        string thinningPath = Environment.GetEnvironmentVariable("CROPSIM_RESEARCH_GEOMETRY_THINNING");
        if (!string.IsNullOrEmpty(thinningPath))
            check("W4 native thinning removes fruit 34 geometry at DAT 28 and scrubs to the attached DAT 27 shape", () =>
            {
                var run = ResearchRunImporter.Load(thinningPath);
                Require(run.Metadata.CaseId == "CTRLPLANT-LOD-D1S1" && run.Metadata.CommittedDay == 80, "Expected the native LOD DAT 80 archive.");
                var before = ResearchGeometry.Create(run.Days[27], run.Metadata);
                var fruit = before.Single(row => row.Organ.Id == 34);
                var truss = before.Single(row => row.Organ.Id == 18);
                Require(fruit.Organ.ParentId == truss.Organ.Id && fruit.Radius > 0, "Fruit 34 attaches to truss 18.");
                EqualPoint(truss.Origin + (truss.Tip - truss.Origin) * 0.25, fruit.Origin);

                var removed = ResearchGeometry.Create(run.Days[28], run.Metadata);
                Require(removed.All(row => row.Organ.Id != 34), "Thinned fruit has no projected shape on removal day.");
                Require(run.Days[28].Organs.Single(row => row.Id == 34).RemovalDay == 28, "Native inventory retains the removal tombstone.");
                Require(removed.Where(row => row.Organ.Kind == "fruit").Select(row => row.Organ.Id)
                    .SequenceEqual(new[] { 41, 42 }), "Only the issued attached sibling fruits remain.");
                Require(removed.Where(row => row.Organ.Kind == "fruit").All(row => row.Radius == 0),
                    "Zero-stock fruit births are retained without visual biomass.");
                var resumed = ResearchGeometry.Create(run.Days[29], run.Metadata);
                Require(resumed.Where(row => row.Organ.Kind == "fruit").All(row => row.Radius > 0), "Later positive stock gives the same issued fruit IDs a shape.");
                var scrubbed = ResearchGeometry.Create(run.Days[27], run.Metadata).Single(row => row.Organ.Id == 34);
                EqualPoint(fruit.Tip, scrubbed.Tip);
                Equal(fruit.Radius, scrubbed.Radius);
            });
    }

    static JObject ReadNative(string path)
    {
        using var file = File.OpenRead(path);
        using var gzip = new GZipStream(file, CompressionMode.Decompress);
        using var text = new StreamReader(gzip);
        return JObject.Parse(text.ReadToEnd());
    }

    static ResearchRun ImportTemporary(JObject root)
    {
        string path = Path.GetTempFileName();
        try
        {
            File.WriteAllText(path, root.ToString(Newtonsoft.Json.Formatting.None));
            return ResearchRunImporter.Load(path);
        }
        finally { File.Delete(path); }
    }

    static void RejectInvalid(Action load)
    {
        try { load(); }
        catch (InvalidDataException) { return; }
        throw new Exception("Expected invalid native geometry to fail the display checks.");
    }

    static double Area(ResearchOrganGeometry geometry)
    {
        var a = geometry.BaseRight - geometry.BaseLeft;
        var b = geometry.TipLeft - geometry.BaseLeft;
        return Length(new ResearchGeometryPoint(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X));
    }

    static double Length(ResearchGeometryPoint point) => Math.Sqrt(point.X * point.X + point.Y * point.Y + point.Z * point.Z);

    static void EqualPoint(ResearchGeometryPoint expected, ResearchGeometryPoint actual)
    {
        Equal(expected.X, actual.X);
        Equal(expected.Y, actual.Y);
        Equal(expected.Z, actual.Z);
    }

    static void Equal(double expected, double actual) =>
        Require(Math.Abs(expected - actual) <= Math.Max(1e-14, Math.Abs(expected) * 2e-12), $"Expected {expected:R} but got {actual:R}.");

    static void Require(bool expected, string message)
    {
        if (!expected) throw new Exception(message);
    }
}
