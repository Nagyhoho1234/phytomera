using System.Text;
using CropSim.Core;
using Newtonsoft.Json.Linq;

static class ResearchScenarioDraftTests
{
    static readonly string Repository = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../.."));
    static readonly string Template = Path.Combine(Repository, "examples", "research", "w4_plant_v1.json");

    internal static void Register(Action<string, Action> check)
    {
        check("research draft preserves original bytes and native defaults across a restart", () => WithFiles(directory =>
        {
            var original = TemplateDocument();
            var initial = (JObject)original["initial"]!;
            foreach (var field in initial.Properties().ToArray()) field.Remove();
            string source = Path.Combine(directory, "local.json");
            var bytes = Encoding.UTF8.GetBytes("\r\n" + original.ToString().Replace("\n", "\r\n") + "\r\n");
            File.WriteAllBytes(source, bytes);
            var draft = ResearchScenarioDraft.Open(source);
            Expect(draft.ReadInitial().ReserveCh2OMg == null && draft.ReadInitial().RelativeGrowthRatesPerDay == null &&
                draft.ReadInitial().SubdivisionDepth == null && draft.SubdivisionDepth == 1, "omitted defaults became explicit");

            var snapshot = draft.SaveAs(directory, "Opening, unchanged");
            Expect(File.ReadAllBytes(snapshot.ScenarioPath).SequenceEqual(bytes), "untouched scenario bytes changed");
            var reopened = ResearchScenarioDraft.Open(snapshot.ScenarioPath);
            Expect(reopened.Saved.Sha256 == snapshot.Sha256 && reopened.ReadInitial().ParAbsorptance == null,
                "saved lineage/defaults did not reopen");

            reopened.SetInitial(new ResearchDraftInitial(0, new double[5], 1, 1));
            var explicitSave = reopened.SaveAs(directory, "Opening, explicit defaults");
            var explicitDraft = ResearchScenarioDraft.Open(explicitSave.ScenarioPath);
            Expect(explicitDraft.ReadInitial().ReserveCh2OMg == 0 &&
                explicitDraft.ReadInitial().RelativeGrowthRatesPerDay.SequenceEqual(new double[5]) &&
                explicitDraft.ReadInitial().SubdivisionDepth == 1 && explicitDraft.ReadInitial().ParAbsorptance == 1,
                "explicit values were lost");
            Expect(explicitDraft.ProvenanceAt("/initial/reserve_ch2o_mg").Units == "mg CH2O",
                "explicit value lacks field provenance");
            var repeated = reopened.SaveAs(directory, "Re-saved snapshot");
            Expect(explicitSave.Sha256 == repeated.Sha256, "saving again restored the original bytes");
            Expect(!reopened.IsModified && reopened.Saved.Sha256 == repeated.Sha256, "saved state was not updated");
            Expect(JObject.Parse(File.ReadAllText(repeated.LineagePath)).Value<string>("source_sha256") == snapshot.Sha256,
                "starting source identity changed after reopen");
        }));

        check("research draft retains per-value provenance across forcing range changes and event moves", () =>
            WithFiles(directory =>
        {
            var original = TemplateDocument();
            var first = (JObject)original["days"][0]!;
            first["events"] = new JArray(
                new JObject { ["kind"] = "prune_leaf", ["organ_id"] = 4 },
                new JObject { ["kind"] = "thin_fruit", ["organ_id"] = 34 });
            var provenance = (JObject)original["provenance"]!;
            provenance["/days/0/events/0/organ_id"] = Evidence("leaf fixture", "organ ID");
            provenance["/days/0/events/1"] = Evidence("fruit fixture", "event and organ ID");
            string direction = "/days/0/intervals/0/beams/0/toward_light";
            provenance[direction] = Evidence("beam fixture", "dimensionless");
            string source = Write(directory, original);

            var draft = ResearchScenarioDraft.Open(source);
            var day = draft.ReadDay(1);
            var interval = day.Intervals[0];
            var beam = interval.Beams[0];
            draft.ApplyForcing(1, 2, null, new[]
            {
                new ResearchDraftInterval(interval.StartHour, interval.EndHour,
                    new[] { new ResearchDraftBeam(beam.X, beam.Y, beam.Z, 143.5),
                        new ResearchDraftBeam(1, 0, 0, 20) })
            });
            draft.SetEvents(1, day.Events.Reverse());
            var reopened = ResearchScenarioDraft.Open(draft.SaveAs(directory, "Reordered events").ScenarioPath);
            Expect(reopened.ReadDay(1).Events.Select(item => item.OrganId).SequenceEqual(new long[] { 34, 4 }),
                "ordered events did not round-trip");
            Expect(reopened.ProvenanceAt("/days/0/events/0/organ_id").Origin == "fruit fixture" &&
                reopened.ProvenanceAt("/days/0/events/1/organ_id").Origin == "leaf fixture", "reordered provenance drifted");
            Expect(reopened.ProvenanceAt(direction).Origin == "beam fixture", "unchanged direction provenance was lost");
            for (int dayIndex = 0; dayIndex < 2; dayIndex++)
            {
                Expect(reopened.ReadDay(dayIndex + 1).Intervals[0].Beams[0].NormalPar == 143.5, "range edit missing");
                var evidence = reopened.ProvenanceAt($"/days/{dayIndex}/intervals/0/beams/0/normal_par_umol_photons_m2_s");
                Expect(evidence.Origin == "Research draft editor" && evidence.Description == "Changed from 230 to 143.5.",
                    "new beam value lacks the previous and applied values in its exportable design provenance");
            }
            Expect(reopened.ReadDay(3).Intervals[0].Beams[0].NormalPar == 230, "range edit escaped its bounds");

            reopened.SetEvents(1, new[] { reopened.ReadDay(1).Events[1] });
            var removed = reopened.SaveAs(directory, "One remaining event");
            var native = JObject.Parse(File.ReadAllText(removed.ScenarioPath));
            Expect(native["provenance"]["/days/0/events/1/organ_id"] == null &&
                ResearchScenarioDraft.Open(removed.ScenarioPath).ProvenanceAt("/days/0/events/0/organ_id").Origin == "leaf fixture",
                "deleting an event left a stale pointer");
        }));

        check("research draft anchors edits to the surviving beam when two directions coincide", () => WithFiles(directory =>
        {
            var scenario = TemplateDocument();
            var firstInterval = scenario["days"][0]["intervals"][0];
            var templateBeams = (JArray)firstInterval["beams"];
            var secondBeam = (JObject)templateBeams[0].DeepClone();
            secondBeam["normal_par_umol_photons_m2_s"] = 300;
            templateBeams.Add(secondBeam);
            scenario["days"][1]["intervals"][0]["beams"] = templateBeams.DeepClone();
            string firstPath = "/days/0/intervals/0/beams/0/toward_light";
            string secondPath = "/days/0/intervals/0/beams/1/toward_light";
            scenario["provenance"][firstPath] = Evidence("First observation", "dimensionless");
            scenario["provenance"][secondPath] = Evidence("Surviving observation", "dimensionless");
            scenario["provenance"][firstPath.Replace("/days/0", "/days/1")] = Evidence("Another first observation", "dimensionless");
            scenario["provenance"][secondPath.Replace("/days/0", "/days/1")] = Evidence("Another second observation", "dimensionless");
            var draft = ResearchScenarioDraft.Open(Write(directory, scenario));
            var interval = draft.ReadDay(1).Intervals[0];
            var keep = interval.Beams[1].WithValues(0, 0, 1, 143.5);
            draft.ApplyForcing(1, 2, null, new[] { interval.WithValues(0, 16, new[] { keep }) });
            var saved = ResearchScenarioDraft.Open(draft.SaveAs(directory, "Surviving beam").ScenarioPath);
            const string beamPath = "/days/0/intervals/0/beams/0/";
            Expect(saved.ProvenanceAt(beamPath + "toward_light").Origin == "Surviving observation",
                "deleting an earlier beam moved its evidence to the edited survivor");
            Expect(saved.ProvenanceAt(beamPath + "normal_par_umol_photons_m2_s").Description ==
                "Changed from 300 to 143.5.", "the previous value belongs to a different beam");
            string rangeBeamPath = beamPath.Replace("/days/0", "/days/1");
            Expect(saved.ProvenanceAt(rangeBeamPath + "toward_light/2").Origin == "Research draft editor" &&
                saved.ProvenanceAt(rangeBeamPath + "normal_par_umol_photons_m2_s").Description == "Set 143.5 explicitly.",
                "range application claimed a prior target beam when its destination origin was ambiguous");

            secondBeam["normal_par_umol_photons_m2_s"] = 230;
            var duplicateDraft = ResearchScenarioDraft.Open(Write(directory, scenario));
            var duplicateInterval = duplicateDraft.ReadDay(1).Intervals[0];
            duplicateDraft.ApplyForcing(1, 1, null, new[]
            {
                duplicateInterval.WithValues(0, 16, duplicateInterval.Beams.Reverse())
            });
            Expect(duplicateDraft.IsModified && duplicateDraft.ProvenanceAt(firstPath).Origin == "Surviving observation" &&
                duplicateDraft.ProvenanceAt(secondPath).Origin == "First observation",
                "reordering identical values ignored the explicitly moved source rows");
        }));

        check("research draft keeps native-valid imported depth and validates edits atomically", () => WithFiles(directory =>
        {
            var original = TemplateDocument();
            original["initial"]["subdivision_depth"] = 8;
            var draft = ResearchScenarioDraft.Open(Write(directory, original));
            var initial = draft.ReadInitial();
            draft.SetInitial(new ResearchDraftInitial(12, initial.RelativeGrowthRatesPerDay, initial.SubdivisionDepth, 0.9));
            Expect(draft.SubdivisionDepth == 8, "existing depth was changed");
            Reject<InvalidDataException>(() => draft.SetInitial(new ResearchDraftInitial(22, new double[5], 7, 0.9)));
            var error = Reject<InvalidDataException>(() => draft.ApplyForcing(1, 2, 24,
                new[] { new ResearchDraftInterval(0, 3, new[] { new ResearchDraftBeam(0, 0, 0, 200) }) }));
            Expect(error.Message.Contains("DAT 1") && error.Message.Contains("toward_light"), "missing day and field diagnostic");
            Expect(draft.ReadInitial().ReserveCh2OMg == 12 && draft.ReadDay(1).MeanTemperatureC == 21,
                "invalid range or initial edit was partially applied");

            string obstruction = Path.Combine(directory, "file-instead-of-save-root");
            File.WriteAllText(obstruction, "keep");
            Reject<IOException>(() => draft.SaveAs(obstruction, "Blocked"));
            var saved = draft.SaveAs(directory, "Recovered");
            Expect(File.ReadAllText(obstruction) == "keep" && File.Exists(saved.LineagePath) &&
                !Directory.EnumerateDirectories(directory, ".staging-*").Any(), "failed-save recovery lost a file");
            File.AppendAllText(saved.ScenarioPath, " ");
            Reject<InvalidDataException>(() => ResearchScenarioDraft.Open(saved.ScenarioPath));

            original["days"][0]["day"] = 2;
            Reject<InvalidDataException>(() => ResearchScenarioDraft.Open(Write(directory, original)));
        }));

        check("research draft rejects mutations to prescribed inputs and preserves them byte for byte", () => WithFiles(directory =>
        {
            var root = TemplateDocument();
            root["initial"]["light_mode"] = "prescribed-absorbed";
            root["days"] = new JArray(root["days"][0]);
            var interval = (JObject)root["days"][0]["intervals"][0]!;
            interval.Remove("beams");
            interval["patches"] = new JArray();
            string source = Write(directory, root);
            var draft = ResearchScenarioDraft.Open(source);
            Expect(draft.IsReadOnly && draft.LightMode == "prescribed-absorbed", "prescribed input became editable");
            Reject<InvalidOperationException>(() => draft.SetEvents(1, System.Array.Empty<ResearchDraftEvent>()));
            var snapshot = draft.SaveAs(directory, "Prescribed read-only copy");
            Expect(File.ReadAllBytes(snapshot.ScenarioPath).SequenceEqual(File.ReadAllBytes(source)),
                "prescribed rows were rewritten");
        }));

        check("research controlled catalog pins all entries and transfers only selected whole-plant fields", () =>
            WithFiles(directory =>
        {
            string root = Path.Combine(Repository, "examples", "research", ResearchControlledCatalog.DirectoryName);
            var catalog = ResearchControlledCatalog.Open(root);
            Expect(catalog.Entries.Count == 36 && catalog.Entries.Select(item => item.Sha256).Distinct().Count() == 36,
                "catalog entries are incomplete");
            foreach (var entry in catalog.Entries)
            {
                var preset = catalog.OpenPreset(entry.CaseId, entry.Depth);
                Expect(preset.IsReadOnly && preset.Horizon == 80 && preset.SourceSha256 == entry.Sha256,
                    "preset changed from its frozen manifest");
            }
            var control = catalog.OpenPreset("CTRLPLANT-SHA-D1S1", 5);
            Reject<InvalidOperationException>(() => control.ApplyForcing(1, 1, 22, null));

            var draft = catalog.CreateWholePlantDraft(Template, control.CaseId, 5, false, false, true, false);
            var saved = draft.SaveAs(directory, "Transferred light only");
            var native = JObject.Parse(File.ReadAllText(saved.ScenarioPath));
            Expect(draft.ReadDay(1).Intervals[0].Beams[0].NormalPar == 115 &&
                draft.SubdivisionDepth == 1 && draft.CaseId == null && native["demand_rule"] == null &&
                native["source_rule"] == null && native["case_id"] == null, "whole-plant identity or selected forcing changed");
            var lineage = JObject.Parse(File.ReadAllText(saved.LineagePath));
            var transfer = lineage["transfers"][0];
            Expect((string)transfer["source_sha256"] == control.SourceSha256 &&
                (string)transfer["source_pointer"] == "/days/0/intervals" && !string.IsNullOrEmpty((string)transfer["units"]),
                "transfer omitted source identity, pointer or units");

            string changed = Path.Combine(directory, ResearchControlledCatalog.ManifestName);
            File.Copy(Path.Combine(root, ResearchControlledCatalog.ManifestName), changed);
            File.AppendAllText(changed, " ");
            Reject<InvalidDataException>(() => ResearchControlledCatalog.Open(directory));
        }));

        check("research draft preview compares initialization and ordered forcing and events through the previous close", () =>
            WithFiles(directory =>
        {
            var root = TemplateDocument();
            ((JObject)root["initial"]!).Remove("reserve_ch2o_mg");
            var draft = ResearchScenarioDraft.Open(Write(directory, root));
            var initial = draft.ReadInitial();
            draft.SetInitial(new ResearchDraftInitial(0, initial.RelativeGrowthRatesPerDay, initial.SubdivisionDepth, 1));
            var prefix = Prefix(root, "93eee1d7aa49");
            Expect(draft.MatchesCommittedPrefix(prefix, 2), "equivalent resolved defaults invalidated the prefix");
            draft.SetEvents(2, new[] { new ResearchDraftEvent("prune_leaf", 4) });
            Expect(draft.MatchesCommittedPrefix(prefix, 2), "an opening event invalidated its own prior close");
            draft.SetEvents(1, new[] { new ResearchDraftEvent("prune_leaf", 4) });
            Expect(!draft.MatchesCommittedPrefix(prefix, 2), "earlier management left the preview eligible");
            draft.SetEvents(1, System.Array.Empty<ResearchDraftEvent>());
            Expect(!draft.MatchesCommittedPrefix(Prefix(root, "different-build"), 2), "a different producer matched");
            Expect(!draft.MatchesCommittedPrefix(prefix, 3), "uncommitted prior DAT matched");
            draft.ApplyForcing(1, 1, 20, null);
            Expect(!draft.MatchesCommittedPrefix(prefix, 2), "earlier forcing left the preview eligible");
        }));
    }

    static ResearchRun Prefix(JObject scenario, string revision)
    {
        string build = new JObject
        {
            ["git_hash"] = revision, ["compiler"] = ResearchExecutionRuntime.Compiler, ["build_type"] = "Release",
            ["core_version"] = "0.1.0", ["toolchain"] = "msvc", ["git_dirty"] = false,
            ["abi"] = "0.1", ["cxx_standard"] = 202002L,
            ["features"] = new JObject { ["asan"] = false, ["embree"] = true, ["laszip"] = true, ["tracy"] = false },
            ["schemas"] = new JObject { ["crop_template"] = "0.3" }
        }.ToString();
        var metadata = new ResearchRunMetadata(ResearchRunImporter.PlantFormat, ResearchScenarioDraft.PlantProfile,
            1, ResearchScenarioDraft.NativeParameterSet, null, null, null, null, ResearchScenarioDraft.GeometryLight,
            1, 1, 80, build, null, null, null, "{}", "{}", null, null, null);
        return new ResearchRun(metadata, System.Array.Empty<ResearchDay>(), scenario, 0, 0, false);
    }

    static JObject TemplateDocument() => JObject.Parse(File.ReadAllText(Template));

    static JObject Evidence(string origin, string units) => new JObject
    {
        ["origin"] = origin, ["confidence"] = "M", ["units"] = units, ["description"] = "Fixture evidence."
    };

    static string Write(string directory, JObject root)
    {
        string path = Path.Combine(directory, "local.json");
        File.WriteAllText(path, root.ToString());
        return path;
    }

    static void WithFiles(Action<string> run)
    {
        string directory = Path.Combine(Path.GetTempPath(), "cropsim-draft-tests-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try { run(directory); }
        finally { Directory.Delete(directory, recursive: true); }
    }

    static T Reject<T>(Action action) where T : Exception
    {
        try { action(); }
        catch (T error) { return error; }
        throw new Exception("Expected " + typeof(T).Name);
    }

    static void Expect(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
    }
}
