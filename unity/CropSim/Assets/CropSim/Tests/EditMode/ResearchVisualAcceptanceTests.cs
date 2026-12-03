using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using CropSim.Core;
using CropSim.Native;
using Newtonsoft.Json.Linq;
using NUnit.Framework;

namespace CropSim.Tests
{
    public sealed class ResearchVisualAcceptanceTests
    {
        static string Fixture => Path.Combine(NativePaths.RepoRoot, "tests", "data", "single_plant", "research",
            "ctrlplant-ref-d1s1-dat80-depth1.csrun.gz");

        [Test]
        public void GeometryUsesCommittedReferenceInventoryWhenScrubbed()
        {
            var run = ResearchRunImporter.Load(Fixture);
            Assert.That(run.Metadata.FileSha256, Is.EqualTo("c5d75d24ae15394bf9718b0a2fa11c3193ed8801d20fa63ae0a06290c5fc5c91"));
            Assert.That(run.Metadata.PayloadSha256, Is.EqualTo("b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8"));
            Assert.That(run.Metadata.SubdivisionDepth, Is.EqualTo(1));
            Assert.That(run.Days.Count, Is.EqualTo(81));

            foreach (int dat in new[] { 0, 27, 28, 80, 27 })
            {
                var day = run.Days[dat];
                string stateHash = day.StateHash;
                var attached = day.Organs.Where(o => o.Attached).ToArray();
                var geometry = ResearchGeometry.Create(day, run.Metadata);
                Assert.That(geometry.Select(g => g.Organ.Id), Is.EqualTo(attached.Select(o => o.Id)), $"DAT {dat}");
                Assert.That(geometry.Select(g => g.Organ), Is.EqualTo(attached), $"DAT {dat}");
                Assert.That(geometry.Sum(g => g.Organ.StructuralDmMg), Is.EqualTo(day.AttachedStructuralDmMg).Within(1e-8));
                Assert.That(day.StateHash, Is.EqualTo(stateHash));
                Assert.That(geometry.Any(g => g.Organ.Id == 34), Is.EqualTo(dat >= 27), $"DAT {dat}, control fruit 34");
                if (dat == 80)
                {
                    Assert.That(geometry.Count(g => g.Organ.Kind == "fruit"), Is.EqualTo(64));
                    Assert.That(geometry.Count(g => g.Organ.Kind == "fruit" && g.Organ.Ripe), Is.EqualTo(17));
                    Assert.That(geometry.Where(g => g.Organ.Kind == "fruit").Sum(g => g.Organ.StructuralDmMg),
                        Is.EqualTo(8815.089626660485).Within(1e-8));
                }
            }

            // The optional native acceptance operand is a retained experiment output.
            string loadInput = Environment.GetEnvironmentVariable("CROPSIM_W4_CONTROLLED_FIXTURE");
            if (string.IsNullOrEmpty(loadInput)) return;
            var load = ResearchRunImporter.Load(loadInput);
            Assert.That(load.Metadata.CaseId, Is.EqualTo("CTRLPLANT-LOD-D1S1"));
            foreach (int dat in new[] { 27, 28, 80, 27 })
            {
                var day = load.Days[dat];
                var fruit = day.Organs.Single(o => o.Id == 34);
                var geometry = ResearchGeometry.Create(day, load.Metadata);
                Assert.That(geometry.Any(g => g.Organ.Id == 34), Is.EqualTo(dat == 27), $"DAT {dat}, load fruit 34");
                if (dat == 27)
                {
                    Assert.That(fruit.StructuralDmMg, Is.EqualTo(14.349531557212245).Within(1e-10));
                    continue;
                }
                Assert.That(fruit.Attached, Is.False);
                Assert.That(fruit.RemovalDay, Is.EqualTo(28));
                Assert.That(fruit.ExportedStructuralDmMg, Is.EqualTo(14.349531557212245).Within(1e-10));
            }
            var thinning = load.Days[28].Events[0];
            Assert.That(thinning.Kind, Is.EqualTo("thin_fruit"));
            Assert.That(thinning.OrganId, Is.EqualTo(34));
            Assert.That(thinning.ExportedStructuralDmMg, Is.EqualTo(14.349531557212245).Within(1e-10));
        }

        [Test]
        public void StemGeometryMatchesNativeAllometryAndLaminaAreaMatchesTheNextOpening()
        {
            var run = ResearchRunImporter.Load(Fixture);
            using var source = File.OpenRead(Fixture);
            using var zipped = new GZipStream(source, CompressionMode.Decompress);
            using var text = new StreamReader(zipped);
            var native = JObject.Parse(text.ReadToEnd());
            for (int dat = 0; dat < run.Days.Count; ++dat)
            {
                var geometry = ResearchGeometry.Create(run.Days[dat], run.Metadata).ToDictionary(g => g.Organ.Id);
                var snapshot = native["snapshots"][dat]["organs"];
                foreach (var stem in geometry.Values.Where(g => g.Organ.Kind == "internode"))
                {
                    var organ = stem.Organ;
                    bool basal = organ.AxisId == 0 && organ.Rank <= 5;
                    double mass = organ.StructuralDmMg;
                    var direction = stem.Tip - stem.Origin;
                    double length = (basal ? 0.00507 : 0.01285) * Math.Pow(mass, basal ? 0.24 : 0.21);
                    Assert.That(Length(direction), Is.EqualTo(length).Within(1e-12), $"DAT {dat}, stem {organ.Id}");
                    Assert.That(stem.Radius * 2, Is.EqualTo(0.00485 * Math.Pow(mass, 0.11)).Within(1e-12));
                    Assert.That(Length(direction), Is.EqualTo(snapshot[organ.Id - 1].Value<double>("stem_length_m")).Within(1e-12));
                    Assert.That(stem.Radius * 2, Is.EqualTo(snapshot[organ.Id - 1].Value<double>("stem_diameter_m")).Within(1e-12));
                    if (organ.ParentId == 0)
                        SamePoint(stem.Origin, default);
                    else
                        SamePoint(stem.Origin, geometry[organ.ParentId].Tip);
                    if (organ.AxisId == 0)
                        SamePoint(direction, new ResearchGeometryPoint(0, length, 0));
                    else
                    {
                        double azimuth = (90 + (organ.AxisId - 1) * 137) * Math.PI / 180;
                        SamePoint(direction, new ResearchGeometryPoint(0.5 * length * Math.Cos(azimuth),
                            Math.Sqrt(3) * 0.5 * length, 0.5 * length * Math.Sin(azimuth)));
                    }
                }
                var leafAreas = geometry.Values.Where(g => g.Organ.Kind == "leaf" || g.Organ.Kind == "cotyledon")
                    .ToDictionary(g => g.Organ.Id, g =>
                    {
                        SamePoint(g.Origin, geometry[g.Organ.ParentId].Tip);
                        var width = g.BaseRight - g.BaseLeft;
                        var length = g.TipLeft - g.BaseLeft;
                        double area = CrossMagnitude(width, length);
                        Assert.That(area, Is.EqualTo(snapshot[g.Organ.Id - 1].Value<double>("intrinsic_lamina_area_m2")).Within(1e-12));
                        return area;
                    });
                // Diagnostics at index n describe the next opening after DAT n, after opening management.
                if (dat == run.Metadata.CommittedDay) continue;
                var next = native["days"][dat];
                Assert.That(next.Value<int>("day"), Is.EqualTo(dat + 1));
                var pruned = next["events"].Where(e => e.Value<string>("kind") == "prune_leaf")
                    .Select(e => e.Value<int>("organ_id")).ToHashSet();
                var expected = next["opening_patches"].GroupBy(p => p.Value<int>("leaf_id"))
                    .ToDictionary(g => g.Key, g => g.Sum(p => p.Value<double>("active_area_m2")));
                Assert.That(leafAreas.Where(p => p.Value > 0 && !pruned.Contains(p.Key)).Select(p => p.Key),
                    Is.EquivalentTo(expected.Keys), $"Opening native leaf IDs at DAT {dat + 1}");
                foreach (var pair in expected)
                    Assert.That(leafAreas[pair.Key], Is.EqualTo(pair.Value).Within(1e-12), $"DAT {dat}, leaf {pair.Key}");
            }
        }

        static double Length(ResearchGeometryPoint v) => Math.Sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z);

        static double CrossMagnitude(ResearchGeometryPoint a, ResearchGeometryPoint b) => Length(
            new ResearchGeometryPoint(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X));

        static void SamePoint(ResearchGeometryPoint actual, ResearchGeometryPoint expected) =>
            Assert.That(Length(actual - expected), Is.LessThanOrEqualTo(1e-12));
    }
}
