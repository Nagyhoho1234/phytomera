using System.Globalization;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using CropSim.Core;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

static class ResearchRunTests
{
    internal static void Register(Action<string, Action> check)
    {
        check("W4 playback preserves distinct units, stable organ identities and immutable DAT snapshots", () =>
        {
            var run = Import(Fixture());
            var initial = run.Days[0];
            var prior = run.Days[1];
            var removed = run.Days[2];
            Equal(14d, initial.AttachedStructuralDmMg);
            Equal(17d, prior.AttachedStructuralDmMg);
            Equal(15d, removed.AttachedStructuralDmMg);
            Equal(4d, removed.ReserveCh2OMg);
            Equal(3d, removed.Flux.ExportedStructuralDmMg);
            Equal(1d, removed.Flux.ExportedReserveCh2OMg);
            Equal("prune_leaf", removed.Events.Single().Kind);
            Equal(3, removed.Events.Single().OrganId);
            Equal("birth", prior.Events.Single().Kind);
            Equal(3d, prior.Organs[2].StructuralDmMg);
            Equal(false, removed.Organs[2].Attached);
            Equal(2, removed.Organs[2].RemovalDay);
            Equal(0d, removed.Organs[2].StructuralDmMg);
            Equal(3d, removed.Organs[2].ExportedStructuralDmMg);
            Equal("000102030405060708090a0b0c0d0e0f", initial.StateHash);
            Equal<ResearchDayFlux>(null, initial.Flux);
            Equal(0, initial.Events.Count);
            Equal(run.Metadata.FileSha256, run.Metadata.PayloadSha256);
            Reject<NotSupportedException>(() => ((IList<ResearchDay>)run.Days)[0] = prior);
            Reject<NotSupportedException>(() => ((IList<ResearchOrgan>)prior.Organs)[0] = prior.Organs[1]);
            Reject<NotSupportedException>(() => ((IList<ResearchEvent>)removed.Events)[0] = prior.Events[0]);
        });

        check("W4 comparison uses common committed DAT and preserves blank unavailable flux", () =>
        {
            var left = Import(Prefix(Fixture(), 1));
            var right = Import(Fixture());
            var comparison = ResearchRunComparison.Create(left, right);
            Equal(2, comparison.Days.Count);
            Equal(1, comparison.Days[1].Day);
            Equal(17d, comparison.Days[1].Right.AttachedStructuralDmMg);
            Equal(true, comparison.Differences.Any(difference => difference.StartsWith("Committed day")));
            var row = Row(ResearchRunExport.ComparisonTsv(comparison, 0), "0");
            Equal("0", row["B_minus_A_attached_structure_mgDM"]);
            Equal("", row["B_minus_A_gross_mgCH2O"]);

            var withLargerOpening = Fixture();
            foreach (var snapshot in withLargerOpening["snapshots"])
                snapshot["organs"][0]["structural_dm_mg"] = snapshot["organs"][0]["structural_dm_mg"].Value<double>() + 2.5;
            withLargerOpening["closing_state"] = withLargerOpening["snapshots"].Last.DeepClone();
            var larger = Import(withLargerOpening);
            var priorCulture = CultureInfo.CurrentCulture;
            try
            {
                CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("hu-HU");
                row = Row(ResearchRunExport.ComparisonTsv(ResearchRunComparison.Create(left, larger), 1), "1");
                Equal("2.5", row["B_minus_A_attached_structure_mgDM"]);
                Equal("0", row["B_minus_A_gross_mgCH2O"]);
                Equal("4", Row(ResearchRunExport.DailyTsv(right, 2), "2")["reserve_mgCH2O"]);
            }
            finally
            {
                CultureInfo.CurrentCulture = priorCulture;
            }

            var organTsv = ResearchRunExport.OrganTsv(right, 2);
            Equal(true, organTsv.Contains("computed_file_sha256\t" + right.Metadata.FileSha256));
            Equal(true, organTsv.Contains("2\tprune_leaf\t3\t3\t1"));
            Equal(true, organTsv.Contains("declared_resolved_parameters_json"));
            Reject<ArgumentOutOfRangeException>(() => ResearchRunExport.ComparisonTsv(comparison, 2));
            Reject<ArgumentException>(() => ResearchRunComparison.Create(left, Import(Controlled(0))));
        });

        check("W4 controlled header pins native case and metadata while plant hash may be absent", () =>
        {
            var plant = Fixture();
            plant.Remove("daily_hashes");
            Equal<string>(null, Import(plant).Days[0].StateHash);
            var controlled = Import(Controlled(1, 5));
            Equal("CTRLPLANT-REF-D1S1", controlled.Metadata.CaseId);
            Equal("daily-increment", controlled.Metadata.DemandRule);
            Equal("patch-leaf-response", controlled.Metadata.SourceRule);
            Equal(5, controlled.Metadata.SubdivisionDepth);
            Equal(80, controlled.Metadata.ForcingHorizon);
            Bad(Controlled(0), run => run.Remove("daily_hashes"));
            Bad(Controlled(0), run => run["source_rule"] = "linear-beer-quantum-slope");
            Bad(Controlled(1), run => run["days"][0]["source_rule"] = "linear-beer-quantum-slope");
            Bad(Controlled(0), run => run["subdivision_depth"] = 2);
            Bad(Controlled(0), run => run["case_sha256"] = new string('x', 64));
        });

        check("W4 importer rejects malformed record counts, dates, types and mismatched native declarations", () =>
        {
            Bad(Fixture(), run => run["format"] = "cropsim-run-1");
            Bad(Fixture(), run => run["committed_day"] = 3);
            Bad(Fixture(), run => run["days"][0]["day"] = 2);
            Bad(Fixture(), run => run["snapshots"][1]["day"] = 2);
            Bad(Fixture(), run => run["closing_state"]["reserve_ch2o_mg"] = 222.0);
            Bad(Fixture(), run => run["days"][0]["closing_reserve_ch2o_mg"] = 0);
            Bad(Fixture(), run => run["days"][0]["gross_ch2o_mg"] = "10");
            Bad(Fixture(), run => run["snapshots"][1]["reserve_ch2o_mg"] = -1);
            Bad(Fixture(), run => run["snapshots"][1]["organs"][0]["structural_dm_mg"] = "12");
            Bad(Fixture(), run => run["scenario"]["days"][0]["day"] = 3);
            Bad(Fixture(), run => run["implementation"]["resolved_parameters"]["id"] = "other");
            Bad(Fixture(), run => ((JArray)run["daily_hashes"]).RemoveAt(0));
            Bad(Fixture(), run => run["daily_hashes"][0][0] = 256);
            Bad(Fixture(), run => run["days"][0]["opening_patches"] = 1);
            Bad(Fixture(), run => run["days"][0]["intervals"] = new JObject());
            Bad(Fixture(), run => run["days"][0]["growth"][1]["allocation_ch2o_mg"] = 99);
            Bad(Fixture(), run => run["days"][0]["growth"][1]["organ_id"] = 1);
            Bad(Fixture(), run => run["snapshots"][1]["cumulative"]["allocation_ch2o_mg"] = 3.0);
        });

        check("W4 importer rejects changed organ identity, missing events and mismatched removal amounts", () =>
        {
            Bad(Fixture(), run => run["snapshots"][0]["organs"][2]["id"] = 2);
            Bad(Fixture(), run => run["snapshots"][0]["organs"][2]["parent_id"] = 3);
            Bad(Fixture(), run => run["snapshots"][1]["organs"][2]["slot"] = 5);
            Bad(Fixture(), run => run["days"][0]["events"] = new JArray());
            Bad(Fixture(), run => run["days"][0]["events"][0]["organ_id"] = 5);
            Bad(Fixture(), run => run["days"][0]["events"][0]["kind"] = "fruit_set");
            Bad(Fixture(), run => run["days"][1]["events"] = new JArray());
            Bad(Fixture(), run => run["days"][1]["events"][0]["kind"] = "natural_shedding");
            Bad(Fixture(), run => run["days"][1]["events"][0]["exported_structural_dm_mg"] = 2.9);
            Bad(Fixture(), run => run["days"][1]["events"][0]["exported_reserve_ch2o_mg"] = 2);
            Bad(Fixture(), run =>
            {
                run["snapshots"][2]["organs"][2]["removal_day"] = 1;
                run["closing_state"] = run["snapshots"][2].DeepClone();
            });
        });

        check("W4 importer rejects invalid encodings, truncated input, duplicates and nonfinite diagnostic amounts", () =>
        {
            string json = Fixture().ToString(Formatting.None);
            Reject<InvalidDataException>(() => ImportBytes(Encoding.UTF8.GetBytes(json[..^10])));
            Reject<InvalidDataException>(() => ImportBytes(Encoding.UTF8.GetBytes(json + "{}")));
            Reject<InvalidDataException>(() => ImportBytes(Encoding.Unicode.GetBytes(json)));
            Reject<InvalidDataException>(() => ImportBytes(new byte[] { 0x7b, 0xc3, 0x28, 0x7d }));
            Reject<InvalidDataException>(() => ImportBytes(Encoding.UTF8.GetBytes(json.Replace(
                "\"committed_day\":2", "\"committed_day\":2,\"committed_day\":2"))));
            Reject<InvalidDataException>(() => ImportBytes(Encoding.UTF8.GetBytes(json.Replace(
                "\"opening_patches\":[]", "\"opening_patches\":[{\"gross_ch2o_mg\":1e999}]"))));
        });

        check("W4 JSON rejects extension syntax and duplicate properties throughout the bundle", () =>
        {
            string json = Fixture().ToString(Formatting.None);
            void BadJson(string original, string replacement)
            {
                string mutated = json.Replace(original, replacement);
                if (mutated == json) throw new Exception($"Missing mutation anchor {original}");
                Reject<InvalidDataException>(() => ImportBytes(Encoding.UTF8.GetBytes(mutated)));
            }

            BadJson("\"gross_ch2o_mg\":10.0", "\"gross_ch2o_mg\":18446744073709551616");
            BadJson("\"gross_ch2o_mg\":10.0", "\"gross_ch2o_mg\":" + new string('9', 50));
            BadJson("\"gross_ch2o_mg\":10.0", "\"gross_ch2o_mg\":012");
            BadJson("\"gross_ch2o_mg\":10.0", "\"gross_ch2o_mg\":0xa");
            BadJson("\"gross_ch2o_mg\":10.0", "\"gross_ch2o_mg\":+10");
            BadJson("\"gross_ch2o_mg\":10.0", "\"gross_ch2o_mg\":10.");
            BadJson("\"committed_day\":2", "'committed_day':2");
            BadJson("\"committed_day\":2", "committed_day:2");
            BadJson("\"opening_patches\":[]", "\"opening_patches\":[{true:0}]");
            BadJson("\"opening_patches\":[]", "\"opening_patches\":[{\"id\":1,}]");
            BadJson("\"opening_patches\":[]", "\"opening_patches\":[{\"id\":1},]");
            BadJson("\"opening_patches\":[]", "\"opening_patches\":[{\"id\":1,\"id\":2}]");
            BadJson("\"opening_patches\":[]", "\"opening_patches\":[{\"id\":1,\"\\u0069d\":2}]");
            BadJson("\"opening_patches\":[]", "\"opening_patches\":\u00a0[]");
            BadJson("Synthetic adapter test", "Synthetic\tadapter test");
            BadJson("Synthetic adapter test", "Synthetic\\'adapter test");
            Reject<InvalidDataException>(() => ImportBytes(Encoding.UTF8.GetBytes(json + "\0")));
            Reject<InvalidDataException>(() => ImportBytes(Encoding.UTF8.GetBytes(json[..^1] + ",}")));

            string valid = json.Replace("\"gross_ch2o_mg\":10.0", "\"gross_ch2o_mg\":1.0E+01")
                .Replace("\"opening_patches\":[]", "\"opening_patches\":[{\"note\":\"escaped \\/ quote \\\" unicode \\u03bc\",\"value\":-0.25e-2}]");
            Equal(10d, ImportBytes(Encoding.UTF8.GetBytes(valid)).Days[1].Flux.GrossCh2OMg);
        });

        check("W4 import hashes raw and compressed bytes, verifies gzip integrity and enforces physical bounds", () =>
        {
            byte[] raw = Encoding.UTF8.GetBytes(Fixture().ToString(Formatting.None));
            byte[] packed = Pack(gzip => gzip.Write(raw));
            var run = ImportBytes(packed);
            Equal(Convert.ToHexString(SHA256.HashData(raw)).ToLowerInvariant(), run.Metadata.PayloadSha256);
            Equal(Convert.ToHexString(SHA256.HashData(packed)).ToLowerInvariant(), run.Metadata.FileSha256);
            Equal(15d, run.Days[2].AttachedStructuralDmMg);
            Reject<InvalidDataException>(() => ImportBytes(packed[..^3]));
            Reject<InvalidDataException>(() => ImportBytes(packed[..^8]));
            packed[^8] ^= 80;
            Reject<InvalidDataException>(() => ImportBytes(packed));
            using var cancel = new CancellationTokenSource();
            cancel.Cancel();
            Reject<OperationCanceledException>(() => ResearchRunImporter.Load("not-opened.csrun", cancel.Token));
        });

        check("W4 streaming byte guards count the actual read, including EOF and cancellation", () =>
        {
            byte[] bytes = { 1, 2, 3 };
            byte[] destination = new byte[8];
            using var valid = new ResearchPayloadStream(new MemoryStream(bytes), 3, "decoded", true, default);
            Equal(3, valid.Read(destination, 2, 6));
            Equal(0, valid.Read(destination, 2, 6));
            Equal(3L, valid.BytesRead);
            Equal(0x55bc801du, valid.Crc32);
            Equal(Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant(), valid.CompleteHash());

            using var encoded = PackToStream(gzip => gzip.Write(bytes));
            using var unzipped = new GZipStream(encoded, CompressionMode.Decompress);
            using var oversized = new ResearchPayloadStream(unzipped, 2, "decoded", true, default);
            Reject<InvalidDataException>(() => oversized.Read(destination, 0, destination.Length));
            using var cancel = new CancellationTokenSource();
            using var canceled = new ResearchPayloadStream(new MemoryStream(bytes), 3, "stored", false, cancel.Token);
            Equal(1, canceled.Read(destination, 0, 1));
            cancel.Cancel();
            Reject<OperationCanceledException>(() => canceled.Read(destination, 0, 1));
        });

        check("W4 large native-shaped raw and gzip inputs preserve the committed model and reject late optical corruption", () =>
        {
            string path = Path.GetTempFileName();
            string packedPath = Path.GetTempFileName();
            var fixture = Controlled(2, 4);
            fixture["scenario"]["days"][1]["events"] = Fixture()["scenario"]["days"][1]["events"].DeepClone();
            const string openingPatches = "\"opening_patches\":[";
            string json = fixture.ToString(Formatting.None);
            int position = json.LastIndexOf(openingPatches, StringComparison.Ordinal) + openingPatches.Length;
            byte[] record = Encoding.UTF8.GetBytes("{\"patch_id\":1,\"area\":0.001}," + new string(' ', 1024));
            void WriteBundle(string endOfOptics)
            {
                using var output = File.Create(path);
                output.Write(Encoding.UTF8.GetBytes(json[..position]));
                for (int i = 0; i < 34 * 1024; ++i) output.Write(record);
                output.Write(Encoding.UTF8.GetBytes(endOfOptics + json[position..]));
            }

            try
            {
                WriteBundle("{\"patch_id\":2}");
                using (var original = File.OpenRead(path))
                using (var output = File.Create(packedPath))
                using (var compressor = new GZipStream(output, CompressionLevel.Fastest))
                    original.CopyTo(compressor);
                var raw = ResearchRunImporter.Load(path);
                var packed = ResearchRunImporter.Load(packedPath);
                Equal(4, packed.Metadata.SubdivisionDepth);
                Equal(raw.Metadata.FileSha256, packed.Metadata.PayloadSha256);
                Equal(raw.Metadata.PayloadSha256, packed.Metadata.PayloadSha256);
                Equal(false, packed.Metadata.FileSha256 == packed.Metadata.PayloadSha256);
                Equal(3, packed.Days.Count);
                Equal("prune_leaf", packed.Days[2].Events.Single().Kind);
                Equal(raw.Days[2].StateHash, packed.Days[2].StateHash);
                Equal(15d, packed.Days[2].AttachedStructuralDmMg);
                WriteBundle("{\"patch_id\":2,\"\\u0070atch_id\":3}");
                Reject<InvalidDataException>(() => ResearchRunImporter.Load(path));
            }
            finally
            {
                File.Delete(path);
                File.Delete(packedPath);
            }
        });

        check("W4 optical JSON enforces depth, array, object and lexeme limits while skipping producer data", () =>
        {
            string json = Fixture().ToString(Formatting.None);
            void RejectOptics(string inner) => Reject<InvalidDataException>(() => ImportBytes(Encoding.UTF8.GetBytes(
                json.Replace("\"opening_patches\":[]", "\"opening_patches\":[" + inner + "]"))));
            RejectOptics(new string('[', 40) + "0" + new string(']', 40));
            RejectOptics(string.Concat(Enumerable.Repeat("0,", ResearchJson.MaximumArrayItems)) + "0");
            RejectOptics("{" + string.Join(",", Enumerable.Range(0, 4097).Select(i => $"\"x{i}\":0")) + "}");
            RejectOptics("{" + string.Join(",", Enumerable.Range(0, 33).Select(i => $"\"{new string('x', 16_000)}{i}\":0")) + "}");
            RejectOptics("\"" + new string('x', ResearchJson.MaximumString + 1) + "\"");
            RejectOptics(new string('9', 129));
        });

        check("W4 execution validation receives the entire embedded scenario after a successful import", () =>
        {
            var fixture = Controlled(1, 4);
            fixture["scenario"]["days"][0]["intervals"] = new JArray(new JObject { ["start_hour"] = 4.0 });
            string path = Path.GetTempFileName();
            try
            {
                File.WriteAllText(path, fixture.ToString(Formatting.None));
                bool sawScenario = false;
                ResearchRunImporter.Load(path, default, scenario =>
                {
                    Equal(true, JToken.DeepEquals(fixture["scenario"], scenario));
                    sawScenario = true;
                });
                Equal(true, sawScenario);
                File.AppendAllText(path, "{}");
                Reject<InvalidDataException>(() => ResearchRunImporter.Load(path, default, _ =>
                    throw new Exception("Invalid input surfaced its scenario.")));
            }
            finally
            {
                File.Delete(path);
            }
        });

        check("W4 retained record limits include property names across separately parsed forcing days", () =>
        {
            var fixture = Controlled(0, 4);
            string[] keys = Enumerable.Range(0, 16).Select(i => new string('x', 16_000) + i).ToArray();
            foreach (var day in fixture["scenario"]["days"].Take(33).Cast<JObject>())
                foreach (string key in keys)
                    day.Add(key, 0);
            Reject<InvalidDataException>(() => Import(fixture));
        });

        if (Environment.GetEnvironmentVariable("CROPSIM_W4_DEPTH4_LOD_FIXTURE") is string finePath)
            check("W4 complete accepted depth-4 LOD archive retains playback, geometry and trusted input digests", () =>
            {
                var elapsed = System.Diagnostics.Stopwatch.StartNew();
                var fine = ResearchRunImporter.Load(finePath);
                elapsed.Stop();
                using var process = System.Diagnostics.Process.GetCurrentProcess();
                Equal("bc5631f52381880530131e81ca4882817ec155b2377ad5597aa731dfcf1d490f", fine.Metadata.FileSha256);
                Equal("25e26893f9131c1e6834d5c4022a918cca8c51f50e9fed1ea78104861cc9d4e1", fine.Metadata.PayloadSha256);
                Equal("CTRLPLANT-LOD-D1S1", fine.Metadata.CaseId);
                Equal(4, fine.Metadata.SubdivisionDepth);
                Equal(80, fine.Metadata.CommittedDay);
                Equal(81, fine.Days.Count);
                Equal(true, fine.Days.All(day => day.StateHash.Length == 32));
                Equal(true, fine.Days[27].Organs[33].Attached);
                Equal(false, fine.Days[28].Organs[33].Attached);
                Equal(28, fine.Days[28].Organs[33].RemovalDay);
                Equal(34, fine.Days[28].Events[0].OrganId);
                Equal("thin_fruit", fine.Days[28].Events[0].Kind);
                Near(13.767899332902012, fine.Days[28].Events[0].ExportedStructuralDmMg);
                Near(204.0518935250132, fine.Days[28].Flux.GrossCh2OMg);
                var endpoint = fine.Days[80];
                Near(12106.833607464881, endpoint.AttachedStructuralDmMg);
                Near(8585.235205248353, endpoint.AttachedFruitDmMg);
                Equal(16, endpoint.RipeAttachedFruitCount);
                var geometry = ResearchGeometry.Create(endpoint, fine.Metadata);
                Equal(true, geometry.Select(row => row.Organ.Id).SequenceEqual(endpoint.Organs.Where(o => o.Attached).Select(o => o.Id)));
                Equal(false, geometry.Any(row => row.Organ.Id == 34));
                Console.WriteLine(FormattableString.Invariant(
                    $"Depth-4 import {elapsed.Elapsed.TotalSeconds:F2}s, peak suite working set {process.PeakWorkingSet64} bytes, peak suite private commit {process.PeakPagedMemorySize64} bytes."));
            });

        if (Environment.GetEnvironmentVariable("CROPSIM_W4_PLANT_FIXTURE") is string plantPath)
            check("W4 verified plant fixture parses its complete native inventory", () =>
            {
                var plant = ResearchRunImporter.Load(plantPath);
                Equal(ResearchRunImporter.PlantFormat, plant.Metadata.Format);
                Equal(80, plant.Metadata.CommittedDay);
                Near(165.238888888889, plant.Days[0].AttachedStructuralDmMg);
                Near(12243.137195697127, plant.Days[80].AttachedStructuralDmMg);
                Near(8815.089626660485, plant.Days[80].AttachedFruitDmMg);
                Equal(121, plant.Days[80].Organs.Count);
                Equal(17, plant.Days[80].RipeAttachedFruitCount);
            });

        if (Environment.GetEnvironmentVariable("CROPSIM_W4_CONTROLLED_FIXTURE") is string controlledPath)
            check("W4 independently audited depth-1 load fixture preserves the day-28 thinning", () =>
            {
                var load = ResearchRunImporter.Load(controlledPath);
                Equal(ResearchRunImporter.ControlledFormat, load.Metadata.Format);
                Equal("CTRLPLANT-LOD-D1S1", load.Metadata.CaseId);
                var fruitBefore = load.Days[27].Organs[33];
                var fruitAfter = load.Days[28].Organs[33];
                Equal(34, fruitAfter.Id);
                Equal(18, fruitAfter.ParentId);
                Equal(true, fruitBefore.Attached);
                Equal(false, fruitAfter.Attached);
                Equal(28, fruitAfter.RemovalDay);
                Near(14.349531557212245, fruitAfter.ExportedStructuralDmMg);
                Equal("thin_fruit", load.Days[28].Events[0].Kind);
                Near(14.349531557212245, load.Days[28].Events[0].ExportedStructuralDmMg);
                Equal(0d, load.Days[28].Events[0].ExportedReserveCh2OMg);
            });

        if (Environment.GetEnvironmentVariable("CROPSIM_W4_NATIVE_FIXTURES") is string paths)
            check("W4 retained native raw and archived bundles import within the research limits", () =>
            {
                foreach (string path in paths.Split(Path.PathSeparator))
                {
                    var run = ResearchRunImporter.Load(path);
                    Equal(run.Metadata.CommittedDay + 1, run.Days.Count);
                    Equal(9, run.Days[0].Organs.Count);
                    Near(165.238888888889, run.Days[0].AttachedStructuralDmMg);
                }
            });
    }

    static JObject Fixture()
    {
        var day0 = Snapshot(0, 0, Zero(), Organ(1, 0, "root", 10), Organ(2, 0, "internode", 2),
            Organ(3, 2, "leaf", 2));
        var day1 = Snapshot(1, 5, Ledger(10, 1, 4, 2, 1), Organ(1, 0, "root", 12), Organ(2, 0, "internode", 2),
            Organ(3, 2, "leaf", 3), Organ(4, 2, "internode", 0, birth: 1));
        var day2 = Snapshot(2, 4, Ledger(12, 2, 5, 3, 1, 3, 1), Organ(1, 0, "root", 13), Organ(2, 0, "internode", 2),
            Organ(3, 2, "leaf", 0, removal: 2), Organ(4, 2, "internode", 0, birth: 1));

        return new JObject
        {
            ["format"] = ResearchRunImporter.PlantFormat,
            ["committed_day"] = 2,
            ["snapshots"] = new JArray(day0, day1, day2),
            ["closing_state"] = day2.DeepClone(),
            ["daily_hashes"] = new JArray(Enumerable.Range(0, 3).Select(_ => new JArray(Enumerable.Range(0, 16)))),
            ["days"] = new JArray(
                Diagnostics(1, 0, 5, Ledger(10, 1, 4, 2, 1), Event("birth", 4), Growth(1, 3, 2), Growth(2), Growth(3, 1, 1)),
                Diagnostics(2, 5, 4, Ledger(2, 1, 1, 1, 0, 3, 1), Event("prune_leaf", 3, 3, 1),
                    Growth(1, 1, 1), Growth(2), Growth(3), Growth(4))),
            ["scenario"] = new JObject
            {
                ["format"] = "cropsim-w4-plant-scenario-1", ["parameter_set"] = "twiggy35-inventory-v1",
                ["model_profile"] = new JObject { ["id"] = "twiggy-red-determinate-inventory", ["version"] = 1 },
                ["initial"] = new JObject { ["light_mode"] = "geometry-resolved-direct", ["subdivision_depth"] = 1 },
                ["days"] = new JArray(Forcing(1), Forcing(2, new JObject { ["kind"] = "prune_leaf", ["organ_id"] = 3 })),
                ["provenance"] = new JObject { ["/fixture"] = "Synthetic adapter test" }
            },
            ["implementation"] = new JObject
            {
                ["profile_revision"] = 1,
                ["resolved_parameters"] = new JObject
                {
                    ["id"] = "twiggy35-inventory-v1",
                    ["optics"] = new JObject { ["mode"] = "geometry-resolved-direct", ["subdivision_depth"] = 1 }
                },
                ["build"] = new JObject { ["core_version"] = "test", ["git_hash"] = "fixture", ["compiler"] = "test" }
            }
        };
    }

    static JObject Controlled(int day, int depth = 1)
    {
        var root = Prefix(Fixture(), day);
        root["format"] = ResearchRunImporter.ControlledFormat;
        root["case_id"] = "CTRLPLANT-REF-D1S1";
        root["case_sha256"] = new string('a', 64);
        root["demand_rule"] = "daily-increment";
        root["source_rule"] = "patch-leaf-response";
        root["subdivision_depth"] = depth;
        root["forcing_horizon"] = 80;
        var scenario = root["scenario"];
        scenario["format"] = "cropsim-w4-controlled-scenario-1";
        scenario["model_profile"]["id"] = "twiggy-red-controlled-comparison";
        scenario["case_id"] = root["case_id"].DeepClone();
        scenario["demand_rule"] = root["demand_rule"].DeepClone();
        scenario["source_rule"] = root["source_rule"].DeepClone();
        scenario["initial"]["subdivision_depth"] = depth;
        scenario["days"] = new JArray(Enumerable.Range(1, 80).Select(i => Forcing(i)));
        var implementation = root["implementation"];
        implementation["resolved_parameters"]["optics"]["subdivision_depth"] = depth;
        implementation["hash_policy"] = new JObject
        {
            ["case"] = "sha256-nlohmann-json-compact-utf8-v1", ["biology"] = "xxh3-128-nlohmann-json-compact-le-bytes-v1"
        };
        implementation["base_revision"] = "fixture";
        implementation["base_file_sha256"] = new string('b', 64);
        implementation["resolved_source_parameters"] = new JObject();
        foreach (var diagnostic in root["days"]) diagnostic["source_rule"] = "patch-leaf-response";
        return root;
    }

    static JObject Prefix(JObject root, int day)
    {
        root["committed_day"] = day;
        foreach (var (key, count) in new[] { ("days", day), ("snapshots", day + 1), ("daily_hashes", day + 1) })
        {
            var rows = (JArray)root[key];
            while (rows.Count > count) rows.RemoveAt(rows.Count - 1);
        }
        root["closing_state"] = root["snapshots"].Last.DeepClone();
        return root;
    }

    static JObject Forcing(int day, params JObject[] events) => new()
    {
        ["day"] = day, ["mean_temperature_c"] = 21.0, ["events"] = new JArray(events), ["intervals"] = new JArray()
    };

    static JObject Snapshot(int day, double reserve, JObject ledger, params JObject[] organs) => new()
    {
        ["day"] = day, ["plant_age_degree_days"] = 100.0 + day * 2, ["reserve_ch2o_mg"] = reserve,
        ["organs"] = new JArray(organs), ["trusses"] = new JArray(), ["cumulative"] = ledger,
        ["relative_growth_rates_per_day"] = new JArray(0, 0, 0, 0, 0),
        ["axes"] = new JArray(new[] { 0, 1, 2, 7 }.Select(id =>
            new JObject { ["axis_id"] = id, ["largest_rank"] = id == 0 && day > 0 ? 1 : 0,
                ["attachment_id"] = id == 1 && day > 0 ? 4 : 0 }))
    };

    static JObject Organ(int id, int parent, string kind, double mass, int birth = 0, int? removal = null) => new()
    {
        ["id"] = id, ["parent_id"] = parent, ["axis_id"] = 0, ["rank"] = id == 4 ? 1 : 0,
        ["slot"] = kind == "leaf" ? 1 : 0, ["birth_day"] = birth, ["removal_day"] = removal,
        ["kind"] = kind, ["attached"] = !removal.HasValue, ["ripe"] = false,
        ["age_degree_days"] = 0.0, ["structural_dm_mg"] = mass, ["exported_structural_dm_mg"] = removal.HasValue ? 3.0 : 0.0
    };

    static JObject Diagnostics(int day, double opening, double closing, JObject ledger, JObject appliedEvent, params JObject[] growth) => new()
    {
        ["day"] = day, ["opening_reserve_ch2o_mg"] = opening, ["closing_reserve_ch2o_mg"] = closing,
        ["thermal_increment_degree_days"] = 2.0, ["ledger"] = ledger, ["events"] = new JArray(appliedEvent),
        ["growth"] = new JArray(growth), ["opening_patches"] = new JArray(), ["intervals"] = new JArray(),
        ["gross_ch2o_mg"] = ledger["gross_ch2o_mg"].DeepClone(),
        ["maintenance_requested_ch2o_mg"] = ledger["maintenance_paid_ch2o_mg"].DeepClone(),
        ["maintenance_paid_ch2o_mg"] = ledger["maintenance_paid_ch2o_mg"].DeepClone(),
        ["maintenance_unpaid_ch2o_mg"] = 0.0,
        ["total_allocation_ch2o_mg"] = ledger["allocation_ch2o_mg"].DeepClone()
    };

    static JObject Event(string kind, int id, double structure = 0, double reserve = 0) => new()
    {
        ["kind"] = kind, ["organ_id"] = id, ["exported_structural_dm_mg"] = structure, ["exported_reserve_ch2o_mg"] = reserve
    };

    static JObject Growth(int id, double allocation = 0, double gain = 0) => new()
    {
        ["organ_id"] = id, ["allocation_ch2o_mg"] = allocation, ["structural_gain_dm_mg"] = gain
    };

    static JObject Zero() => Ledger(0, 0, 0, 0, 0);

    static JObject Ledger(double gross, double maintenance, double allocation, double rootGain, double leafGain,
        double exportedLeaf = 0, double exportedReserve = 0) => new()
    {
        ["gross_ch2o_mg"] = gross, ["maintenance_paid_ch2o_mg"] = maintenance,
        ["maintenance_unpaid_ch2o_mg"] = 0.0, ["allocation_ch2o_mg"] = allocation,
        ["structural_gain"] = Structure(rootGain, leafGain), ["harvest"] = Export(0, 0), ["shedding"] = Export(0, 0),
        ["management"] = Export(exportedLeaf, exportedReserve)
    };

    static JObject Export(double leaf, double reserve) => new()
    {
        ["structure"] = Structure(0, leaf), ["reserve_ch2o_mg"] = reserve
    };

    static JObject Structure(double root, double leaf) => new()
    {
        ["root_dm_mg"] = root, ["stem_dm_mg"] = 0.0, ["leaf_dm_mg"] = leaf,
        ["truss_support_dm_mg"] = 0.0, ["fruit_dm_mg"] = 0.0
    };

    static ResearchRun Import(JObject root) => ImportBytes(Encoding.UTF8.GetBytes(root.ToString(Formatting.None)));

    static ResearchRun ImportBytes(byte[] bytes)
    {
        string path = Path.GetTempFileName();
        try
        {
            File.WriteAllBytes(path, bytes);
            return ResearchRunImporter.Load(path);
        }
        finally
        {
            File.Delete(path);
        }
    }

    static byte[] Pack(Action<GZipStream> write)
    {
        using var buffer = PackToStream(write);
        return buffer.ToArray();
    }

    static MemoryStream PackToStream(Action<GZipStream> write)
    {
        var buffer = new MemoryStream();
        using (var gzip = new GZipStream(buffer, CompressionLevel.Fastest, true)) write(gzip);
        buffer.Position = 0;
        return buffer;
    }

    static Dictionary<string, string> Row(string tsv, string dat)
    {
        var rows = tsv.Split('\n');
        var columns = rows.Single(row => row.StartsWith("DAT\t")).Split('\t');
        var fields = rows.Single(row => row.StartsWith(dat + "\t")).Split('\t');
        return columns.Zip(fields).ToDictionary(pair => pair.First, pair => pair.Second);
    }

    static void Bad(JObject root, Action<JObject> mutation)
    {
        mutation(root);
        Reject<InvalidDataException>(() => Import(root));
    }

    static void Equal<T>(T expected, T actual)
    {
        if (!EqualityComparer<T>.Default.Equals(expected, actual))
            throw new Exception($"Expected {expected}, found {actual}");
    }

    static void Near(double expected, double actual)
    {
        if (Math.Abs(expected - actual) > 1e-8)
            throw new Exception($"Expected {expected:R}, found {actual:R}");
    }

    static void Reject<T>(Action action) where T : Exception
    {
        try { action(); }
        catch (T) { return; }
        throw new Exception("Expected " + typeof(T).Name);
    }
}
