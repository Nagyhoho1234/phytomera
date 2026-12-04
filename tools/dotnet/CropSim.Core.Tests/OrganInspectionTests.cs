using CropSim.Core;
using Newtonsoft.Json.Linq;

static class OrganInspectionTests
{
    public static void Register(Action<string, Action> check)
    {
        check("organ inspection keeps uint32 IDs and follows the exact parent graph", Graph);
        check("organ selection survives scrubbing, removal and harvest and resets across runs", Selection);
        check("organ traits, management history and provenance remain distinct", TraitsAndEvents);
        check("organ inspection refuses malformed IDs and nonfinite numbers atomically", InvalidInputs);
        check("organ inspection reads the historical checkpoint without inventing evidence", Historical);
    }

    static void Graph()
    {
        var model = new OrganInspectionModel();
        var truss = Organ(3, 1, "inflorescence", 6);
        var fruit = Organ(uint.MaxValue, 3, "fruit", 9);
        model.Load("tomato-a", Day(10, fruit, truss, Organ(1, 0, "stem", 5), Organ(4, 3, "flower", 9)));
        Assert(model.Select(uint.MaxValue) && model.Selected?.MeshClass == 5 && model.HighlightId == uint.MaxValue);
        Assert(model.Selected.ParentId == 3 && model.Find(3)?.ParentId == 1 && model.Find(3)?.MeshClass == 14);
        Assert(model.Children(3).Select(organ => organ.Id).SequenceEqual(new uint[] { 4, uint.MaxValue }));
        Assert(model.Search("#4294967295", "fruit").Single().Id == uint.MaxValue);
        Assert(model.Search("FLORESCENCE").Single().Id == 3);
        Assert(!model.Search("4294967296").Any() && !model.Search("4294967295", "stem").Any());
        Assert(model.Search(childrenOf: 3, type: "flower").Single().Id == 4);
        model.Load("maize-b", Day(10, Organ(1, 0, "ear", 5), Organ(2, 1, "kernel", 6)), runLabel: "Reference maize");
        Assert(model.SelectedId == null && model.Find(1).MeshClass == 8 && model.Find(2).MeshClass == 7);
        model.Load("potato-c", Day(10, Organ(1, 0, "stolon", 5), Organ(2, 1, "tuber", 6)));
        Assert(model.Find(1).MeshClass == 9 && model.Find(2).MeshClass == 6);
    }

    static void Selection()
    {
        var model = new OrganInspectionModel();
        var ripe = Organ(uint.MaxValue, 1, "fruit", 7);
        var truss = Organ(1, 0, "inflorescence", 5);
        model.Load("run-1", Day(9, truss, ripe));
        Assert(model.Select(uint.MaxValue));
        model.Load("run-1", Day(6, truss));
        Assert(model.SelectionState == OrganSelectionState.NotBornYet && model.KnownBirthDay == 7);
        Assert(model.SelectedId == uint.MaxValue && model.HighlightId == null);
        Assert(!model.Select(2) && model.SelectedId == uint.MaxValue);
        foreach (var flag in new[] { "removed", "harvested" })
        {
            var retained = (JObject)ripe.DeepClone();
            retained[flag] = true;
            model.Load("run-1", Day(10, truss, retained));
            Assert(model.SelectionState == OrganSelectionState.Present && model.HighlightId == null);
            Assert(model.Selected.Presence == (flag == "removed" ? OrganPresence.Removed : OrganPresence.Harvested));
            Assert(model.Selected.FreshMassG == 12.5 && model.Children(1).Single().Id == uint.MaxValue);
        }
        model.Load("run-1", Day(9, truss, ripe));
        Assert(model.HighlightId == uint.MaxValue);
        model.Load("run-2", Day(9, truss, ripe));
        Assert(model.SelectionState == OrganSelectionState.None && model.KnownBirthDay == null);
        model.Clear();
        Assert(model.RunKey == null && model.Day == null && model.Organs.Count == 0);
    }

    static void TraitsAndEvents()
    {
        var leaf = Organ(uint.MaxValue, 1, "leaf", 5);
        var snapshot = Day(30, Organ(1, 0, "stem", 4), leaf);
        snapshot["lifecycle"] = new JObject { ["stop_reason"] = "management_termination" };
        snapshot["events"] = new JArray(new JObject
        {
            ["kind"] = "management", ["id"] = "prune-prior-leaf", ["action"] = "prune", ["phase"] = "end_of_day",
            ["target"] = new JObject { ["kind"] = "organ", ["id"] = 1u },
            ["affected_organ_ids"] = new JArray(1u, uint.MaxValue), ["fresh_mass_g"] = 13.25, ["dry_mass_g"] = 2.75
        });
        var provenance = JObject.Parse("""
            {"used_parameters":{
                "leaf_senescence_days":{"v":80,"used_si_value":20,"conf":"E"},
                "leaf_length_m":{"v":0.35,"conf":"M","rows":["paper-a:p4"]},
                "leaf_width_m":{"v":0.2,"conf":"D"},
                "leaf_dry_matter_fraction":{"v":0.2,"conf":"L","src":["located-study"]}
            }}
            """);
        var snapshotCopy = snapshot.DeepClone();
        var provenanceCopy = provenance.DeepClone();
        var model = new OrganInspectionModel();
        model.Load("evidence-run", snapshot, provenance);
        Assert(model.Select(uint.MaxValue));
        var selected = model.Selected;
        Assert(selected.LeafAreaM2 == 0.02 && selected.FreshMassG == 12.5 && selected.DryMassGdm == 1.25);
        Assert(selected.BirthDay == 5 && selected.DevelopmentAge == 2.5 && selected.Start.Value.Z == -0.5);
        Assert(selected.WidthM == 0.14 && selected.RadiusM == 0.01 && selected.Growth == 0.5 && !selected.HasMaturity);
        Assert(model.IsSenescentDisplay(selected) && selected.Presence == OrganPresence.Attached);
        Assert(model.StopReason == "management_termination" && model.Events.Count == 1);
        var change = model.Events.Single();
        Assert(change.Id == "prune-prior-leaf" && change.FreshMassG == 13.25 && change.DryMassGdm == 2.75);
        Assert(change.TargetOrganId == 1 && change.AffectedOrganIds.Last() == uint.MaxValue);
        var mapped = model.Evidence(selected).Single(item => item.Key == "leaf_length_m");
        Assert(mapped.Confidence == "M" && mapped.References.Single() == "paper-a:p4");
        var located = model.Evidence(selected).Single(item => item.Key == "leaf_dry_matter_fraction");
        Assert(located.Confidence == "L" && located.References.Single() == "located-study");
        Assert(model.Evidence(selected).Any(item => item.Confidence == "E") && model.Evidence(selected).Any(item => item.Confidence == "D"));
        Assert(JToken.DeepEquals(snapshot, snapshotCopy) && JToken.DeepEquals(provenance, provenanceCopy));
        snapshot["organs"][1]["mass_g"] = 991;
        provenance["used_parameters"]["leaf_length_m"]["rows"][0] = "changed";
        Assert(model.Selected.FreshMassG == 12.5 && mapped.References.Single() == "paper-a:p4");
    }

    static void InvalidInputs()
    {
        var model = new OrganInspectionModel();
        var valid = Day(10, Organ(1, 0, "stem", 7));
        model.Load("original", valid);
        Assert(model.Select(1));
        foreach (var (field, invalid) in new (string, JToken)[]
        {
            ("id", new JValue(uint.MaxValue + 1UL)), ("id", new JValue(4.0)), ("id", new JValue(-1)),
            ("parent", new JValue(1)), ("mass_g", new JValue(double.NaN)), ("dry_mass_g", new JValue(double.PositiveInfinity)),
            ("birth_day", new JValue(11)), ("growth", new JValue(-0.25)), ("start", new JArray(0, 0, "NaN")),
            ("removed", new JValue(1)), ("type", new JObject())
        })
        {
            var input = (JObject)valid.DeepClone();
            input["organs"][0][field] = invalid;
            Refuse(() => model.Load("invalid-run", input), "/organs/0/" + field);
            Assert(model.RunKey == "original" && model.SelectedId == 1 && model.Day == 10);
        }
        Refuse(() => model.Load("invalid", Day(10, Organ(7, 5, "leaf", 9))), "/organs");
        Refuse(() => model.Load("invalid", Day(10, Organ(1, 0, "stem", 7), Organ(1, 0, "stem", 7))), "/organs/1/id");
        Refuse(() => model.Load("invalid", new JObject { ["day"] = 10 }), "/organs");
        var overPotential = Organ(1, 0, "leaf", 7); overPotential["growth"] = 1.25;  // model version 2: realised area over potential
        model.Load("v2-over-potential", Day(10, overPotential));
        Assert(model.Select(1) && model.Selected.Growth == 1.25);
    }

    static void Historical()
    {
        string root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../.."));
        var checkpoint = JObject.Parse(File.ReadAllText(Path.Combine(root, "tests", "data", "single_plant", "baseline", "weather-checkpoint-v2.json")));
        var model = new OrganInspectionModel();
        foreach (JObject frame in (JArray)checkpoint["frames"])
            model.Load("historical", frame, (JObject)checkpoint["manifest"]);
        Assert(model.Day == 10 && model.Crop == "tomato" && model.Organs.Count > 0);
        model.Load("older-partial", Day(0, new JObject { ["id"] = 1, ["type"] = "seed" }));
        Assert(model.Select(1) && model.HighlightId == null && model.Selected.Presence == OrganPresence.Unknown);
        Assert(model.Selected.DryMassGdm == null && model.Selected.ParentId == null && !model.Evidence(model.Selected).Any());
    }

    static JObject Day(int day, params JObject[] organs) => new JObject
    {
        ["day"] = day, ["crop"] = "tomato", ["organs"] = new JArray(organs.Select(organ => organ.DeepClone()))
    };

    static JObject Organ(uint id, uint parent, string type, int birth) => new JObject
    {
        ["id"] = id, ["parent"] = parent, ["type"] = type, ["birth_day"] = birth,
        ["start"] = new JArray(0, 0, -0.5), ["end"] = new JArray(0.1, 0, 0.1234),
        ["leaf_area_m2"] = 0.02, ["radius_m"] = 0.01, ["width_m"] = 0.14, ["growth"] = 0.5,
        ["removed"] = false, ["harvested"] = false, ["development_age"] = 2.5, ["maturity"] = 0.75,
        ["mass_g"] = 12.5, ["dry_mass_g"] = 1.25
    };

    static void Assert(bool condition)
    {
        if (!condition) throw new Exception("Organ inspection assertion failed.");
    }

    static void Refuse(Action action, string path)
    {
        try { action(); }
        catch (FormatException error) when (error.Message.Contains(path)) { return; }
        throw new Exception("Expected a format diagnostic at " + path);
    }
}
