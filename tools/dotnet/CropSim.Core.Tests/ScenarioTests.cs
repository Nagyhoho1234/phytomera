using System.Globalization;
using CropSim.Core;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

static class ScenarioTests
{
    static readonly string Root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../.."));
    static readonly string Fixtures = Path.Combine(Root, "tests", "data", "single_plant", "contracts");

    public static void Register(Action<string, Action> check)
    {
        check("v1 editor round-trips frozen F/B/S fixtures and exact unsigned seed", FrozenFixtures);
        check("scenario Save As retains a relative template's target", SaveAs);
        check("draft snapshot and requested horizon are independent of later edits", DraftIsolation);
        check("daily schedule edits retain untouched mapped values and renew weather hash", ScheduleAndEvidence);
        check("all five presets record exploratory D inputs and respect profile applicability", Presets);
        check("local v1 validation rejects malformed inputs and future controls", Refusals);
        check("advanced v1 fields and override metadata survive targeted edits", PreserveAdvanced);
        check("v2 schedules preserve submitted order, exact IDs, advanced inputs and execution horizon", V2RoundTrip);
        check("v2 schedule edits are atomic and leave eventless v2 explicit", V2Validation);
        check("event evidence follows stable IDs and removes only stale records", V2Evidence);
        check("playback target hints require matching committed inputs and supported phases", V2PlaybackTargets);
    }

    static void FrozenFixtures()
    {
        foreach (string name in new[] { "rx958-reduced-weather", "potato-botanical-temperature", "tomato-fractal-mixed" })
        {
            string path = Path.Combine(Fixtures, name + ".json");
            var original = JObject.Parse(File.ReadAllText(path));
            var model = ScenarioModel.LoadFile(path);
            Assert(JToken.DeepEquals(original, JObject.Parse(model.ToJson())), name);
            var prepared = JObject.Parse(model.PrepareRun(3).InputJson);
            Assert(File.Exists(prepared.Value<string>("template")), name + ": resolved template");
            prepared["template"] = original["template"];
            Assert(JToken.DeepEquals(original, prepared), name + ": prepared fields");
        }
        var weather = ScenarioModel.LoadFile(Path.Combine(Fixtures, "rx958-reduced-weather.json"));
        Assert(weather.Seed == ulong.MaxValue && weather.ToJson().Contains("18446744073709551615"));
        Assert(weather.ScheduleDays == 3 && weather.ManagementDay == 3 && weather.MaximumDays == 18 && weather.UsesRadiation);
        var potato = ScenarioModel.LoadFile(Path.Combine(Fixtures, "potato-botanical-temperature.json"));
        Assert(potato.ScheduleDays == 3 && potato.MaximumDays == 12 && !potato.UsesRadiation);
        Assert(ScenarioModel.LoadFile(Path.Combine(Fixtures, "tomato-fractal-mixed.json")).UsesRadiation);
    }

    static void SaveAs()
    {
        string fixture = Path.Combine(Fixtures, "tomato-fractal-mixed.json");
        string saved = Path.Combine(Path.GetTempPath(), "cropsim-scenario-" + Guid.NewGuid().ToString("N") + ".json");
        try
        {
            var model = ScenarioModel.LoadFile(fixture);
            File.WriteAllText(saved, "previous content");
            model.SaveFile(saved);
            var reopened = ScenarioModel.LoadFile(saved);
            Assert(JToken.DeepEquals(JObject.Parse(model.PrepareRun().InputJson), JObject.Parse(reopened.PrepareRun().InputJson)));
        }
        finally { File.Delete(saved); }
    }

    static void DraftIsolation()
    {
        var model = ScenarioModel.LoadFile(Path.Combine(Fixtures, "potato-botanical-temperature.json"));
        var run = model.PrepareRun(3);
        CultureInfo previous = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("hu-HU");
            model.SetSeed("18446744073709551615");
            model.SetNumber(ScenarioModel.Water, "0.7");
            Refuse(() => model.SetNumber(ScenarioModel.Water, "0,7"));
        }
        finally { CultureInfo.CurrentCulture = previous; }
        var old = JObject.Parse(run.InputJson);
        var current = JObject.Parse(model.PrepareRun(0).InputJson);
        Assert(run.RequestedDay == 3 && old.Value<int>("max_days") == 12 && current.Value<int>("max_days") == 12);
        Assert(old["seed"] == null && current["seed"].ToString(Formatting.None) == ulong.MaxValue.ToString(CultureInfo.InvariantCulture));
        Assert(old["environment"][ScenarioModel.Water] == null && current["environment"].Value<double>(ScenarioModel.Water) == 0.7);
        Assert(model.PrepareRun(0).RequestedDay == 0 && model.PrepareRun().RequestedDay == null);
    }

    static void ScheduleAndEvidence()
    {
        var document = JObject.Parse(File.ReadAllText(Path.Combine(Fixtures, "rx958-reduced-weather.json")));
        var rows = (JArray)document["environment"]["daily_weather"];
        rows[0]["date"] = "2026-03-02";
        rows[1]["date"] = "lights\tstarted\nsecond batch";
        var evidence = (JArray)document["scenario_info"]["evidence"];
        var sources = new[] { "/environment/daily_weather/0/temperature", "/environment/daily_weather/1/temperature", "/environment/daily_weather/1/par_mj_m2_day" };
        foreach (string path in sources)
            evidence.Add(new JObject { ["path"] = path, ["conf"] = "M", ["note"] = "test source", ["src"] = "src-01", ["physical_page"] = 2, ["scope"] = "test fixture", ["unit"] = "test" });
        document["environment"]["weather_hash"] = new JArray(Enumerable.Repeat(0, 16));
        var draft = ScenarioModel.Parse(document.ToString());
        draft.SetScheduleText(draft.ScheduleText());
        Assert(draft.ToJson().Contains("weather_hash"), "an unchanged edit clears the hash");
        draft.SetScheduleText(draft.ScheduleText().Replace("2\t20\t4", "2\t21\t4"));
        Assert(!draft.ToJson().Contains("weather_hash"));
        Assert(draft.Evidence.Any(line => line.StartsWith("[M] " + sources[0])) && draft.Evidence.Any(line => line.StartsWith("[M] " + sources[2])));
        Assert(draft.Evidence.Any(line => line.StartsWith("[D] " + sources[1])) && !draft.Evidence.Any(line => line.StartsWith("[M] " + sources[1])));
        Assert(draft.ToJson().Contains("2026-03-02") && draft.ToJson().Contains("lights\\tstarted\\nsecond batch"));
        string prior = draft.ToJson();
        Refuse(() => draft.SetScheduleText("2\t19\t3\t\t0.4\t0.9"));
        Refuse(() => draft.SetScheduleText("1\t19\t3\t\t1.4\t0.9"));
        Assert(prior == draft.ToJson(), "invalid schedules must leave the parsed draft intact");
    }

    static void Presets()
    {
        var draft = ScenarioModel.Create("tomato.yaml", "rx958_managed_reference", "reduced-dm", 8);
        draft.SetCropOption("topping", "true");
        draft.SetManagementDay("14");
        foreach (var preset in ScenarioPreset.Choices)
        {
            preset.Apply(draft);
            var env = JObject.Parse(draft.ToJson())["environment"];
            Assert(env.Value<double>("temperature") == preset.TemperatureC && env.Value<double>(ScenarioModel.Par) == preset.ParMjM2Day);
            Assert(env.Value<double>(ScenarioModel.Water) == preset.Water && env.Value<double>(ScenarioModel.Nitrogen) == preset.Nitrogen);
            Assert(draft.Evidence.Count(line => line.StartsWith("[D] /environment/") && line.Contains(preset.Label + " exploratory")) == 4);
            Assert(draft.ManagementDay == 14 && draft.CropOption("topping") == "true" && draft.Seed == 8 && draft.Profile == "reduced-dm");
        }
        Assert(draft.UsesRadiation);
        draft.SetProfile("botanical");
        Assert(!draft.UsesRadiation);
        Assert(!ScenarioModel.Parse("""
            {"run_spec_version":1,"template":"tomato.yaml","variant":"S",
             "variants":{"shoot":"B","leaves":"B","inflorescence":"B","fruit":"B","storage":"B","roots":"B"}}
            """).UsesRadiation);
    }

    static void Refusals()
    {
        Refuse(() => ScenarioModel.LoadFile(Path.Combine(Fixtures, "future-events-rejected.json")));
        Refuse(() => ScenarioModel.Parse("{\"template\":\"tomato.yaml\"}"));
        foreach (string fields in new[]
        {
            "\"seed\":18446744073709551616", "\"seed\":4.0", "\"seed\":-1", "\"seed\":0x12", "\"seed\":021",
            "\"seed\":1,\"seed\":2", "\"memory_budget_bytes\":1023", "\"environment\":{\"co2_ppm\":420}",
            "\"variants\":{\"flower\":\"B\"}", "\"scenario\":{\"hilling\":true}", "\"fractal_mode\":\"free\"",
            "\"variant\":\"S\",\"model_profile\":{\"id\":\"botanical\",\"version\":1}",
            "\"environment\":{\"mode\":\"synthetic_season\",\"temperature\":60}",
            "\"environment\":{\"mode\":\"weather_file\",\"daily_weather\":[{\"day\":1.0,\"temperature\":19}]}",
            "\"environment\":{\"weather_hash\":[1]}", "\"overrides\":{\"/field\":{\"v\":5,\"conf\":\"M\"}}",
            "\"scenario_info\":{\"id\":\"s\",\"extra\":true}",
            "\"scenario_info\":{\"id\":\"s\",\"evidence\":[{\"conf\":\"D\",\"path\":\"/missing\",\"note\":\"x\"}]}",
        }) Refuse(() => ScenarioModel.Parse("{\"run_spec_version\":1,\"template\":\"tomato.yaml\"," + fields + "}"));
        var draft = ScenarioModel.Create("tomato.yaml");
        Refuse(() => draft.SetMaximumDays("0"));
        Refuse(() => draft.SetCropOption("propagule", "true_seed"));
        Refuse(() => draft.PrepareRun(5001));
        draft.SetForcing(ScenarioForcing.CsvWeather);
        Refuse(() => draft.PrepareRun());
        draft.SetWeatherFile("test.csv");
        Assert(JObject.Parse(draft.PrepareRun().InputJson)["environment"].Value<string>("weather_file") == "test.csv");
    }

    static void PreserveAdvanced()
    {
        const string input = """
            {"run_spec_version":1,"template":"tomato.yaml","clock":"tomato_log_rate","fractal_mode":"anchored",
              "memory_budget_bytes":18446744073709551615,
              "overrides":{"/custom~1field":{"v":1,"conf":"M","src":["test-01"],"rows":["test-01:p7"],"scope":{"v":"scope"},"unit":"scalar","extra":{"date":"2026-03-02"}}},
              "scenario_info":{"id":"advanced","label":"Advanced inputs"},
              "environment":{"mode":"chamber","ground_area_m2":0.4}}
            """;
        var draft = ScenarioModel.Parse(input);
        var prior = JObject.Parse(input);
        draft.SetNumber("temperature", "21");
        Assert(draft.ToJson().Contains("2026-03-02"));
        var after = JObject.Parse(draft.ToJson());
        foreach (string field in new[] { "clock", "fractal_mode", "memory_budget_bytes", "overrides" })
            Assert(JToken.DeepEquals(prior[field], after[field]), field);
        Assert(draft.Id == "advanced" && draft.Label == "Advanced inputs");
        Refuse(() => draft.SetCrop("data", "potato"));
        Assert(draft.Crop == "tomato");
    }

    static void V2RoundTrip()
    {
        string input = """
            {"run_spec_version":2,"template":"tomato.yaml","seed":18446744073709551615,
             "clock":"tomato_log_rate","max_days":100,"memory_budget_bytes":18446744073709551615,
             "overrides":{"/custom~1field":{"v":1,"conf":"D","extra":{"date":"2026-03-02"}}},
             "management":{"termination_day":50,"events":[
                {"id":"late-harvest","day":40,"phase":"end_of_day","action":"harvest","target":{"kind":"organ","id":4294967295}},
                {"id":"top","day":15,"phase":"start_of_day","action":"top","target":{"kind":"primary_shoot"}}]},
             "scenario_info":{"id":"v2-draft","evidence":[{"path":"/management/events/0/day","conf":"D","note":"fixture order"}]}}
            """;
        var draft = ScenarioModel.Parse(input);
        Assert(draft.RunSpecVersion == 2 && draft.Seed == ulong.MaxValue && draft.ScheduledEvents[0].OrganId == uint.MaxValue);
        draft.SetScheduledEvents(draft.ScheduledEvents);
        Assert(JToken.DeepEquals(JObject.Parse(input), JObject.Parse(draft.ToJson())), "no-op edit must preserve submitted data");
        string path = Path.Combine(Path.GetTempPath(), "cropsim-v2-" + Guid.NewGuid().ToString("N") + ".json");
        try
        {
            draft.SaveFile(path);
            var reopened = ScenarioModel.LoadFile(path);
            var before = draft.PrepareRun(5);
            var after = reopened.PrepareRun(5);
            Assert(JToken.DeepEquals(JObject.Parse(before.InputJson), JObject.Parse(after.InputJson)));
            Assert(after.RequestedDay == 5 && reopened.ManagementDay == 50 && reopened.MaximumDays == 100);
            Assert(reopened.ScheduledEvents.Select(entry => entry.Id).SequenceEqual(new[] { "late-harvest", "top" }));
        }
        finally { File.Delete(path); }
    }

    static void V2Validation()
    {
        var draft = ScenarioModel.Create("tomato.yaml");
        var top = new ScenarioEvent("top-1", 5, ScenarioEventPhase.StartOfDay, ScenarioEventAction.Top);
        var prune = new ScenarioEvent("prune-2", 5, ScenarioEventPhase.StartOfDay, ScenarioEventAction.Prune, 104);
        var sameDay = new ScenarioEvent("same-day", 5, ScenarioEventPhase.EndOfDay, ScenarioEventAction.Harvest, 104);
        Refuse(() => draft.SetScheduledEvents(new[] { top, top }));
        Refuse(() => draft.SetScheduledEvents(new[] { prune, sameDay }));
        Refuse(() => draft.SetScheduledEvents(new[] { top, new ScenarioEvent("another-top", 6, ScenarioEventPhase.StartOfDay, ScenarioEventAction.Top) }));
        Assert(draft.RunSpecVersion == 1 && draft.ScheduledEvents.Count == 0);
        draft.SetManagementDay("4");
        Refuse(() => draft.SetScheduledEvents(new[] { top }));
        Assert(draft.RunSpecVersion == 1);
        draft.SetManagementDay("5");
        draft.SetScheduledEvents(new[] { top });
        var request = draft.PrepareRun(2);
        Assert(draft.RunSpecVersion == 2 && request.RequestedDay == 2 && draft.Evidence.Any(line => line.StartsWith("[D] /management/events/0 ·")));
        Refuse(() => draft.SetCrop("data", "potato"));
        Refuse(() => ScenarioModel.Create("maize.yaml").SetScheduledEvents(new[] { top }));
        draft.SetScheduledEvents(Array.Empty<ScenarioEvent>());
        Assert(draft.RunSpecVersion == 2 && draft.ScheduledEvents.Count == 0);
        Assert(JObject.Parse(request.InputJson)["management"]["events"].Count() == 1);
        Assert(ScenarioModel.Parse("{\"run_spec_version\":2,\"template\":\"tomato.yaml\"}").RunSpecVersion == 2);

        const string prefix = "{\"run_spec_version\":2,\"template\":\"tomato.yaml\",\"management\":{\"events\":[";
        const string suffix = "]}}";
        const string valid = "{\"id\":\"event\",\"day\":3,\"phase\":\"start_of_day\",\"action\":\"prune\",\"target\":{\"kind\":\"organ\",\"id\":1}}";
        foreach (string invalid in new[]
        {
            valid.Replace("\"day\":3", "\"day\":3.0"), valid.Replace("\"day\":3", "\"day\":0"),
            valid.Replace("\"id\":1", "\"id\":4294967296"), valid.Replace("\"id\":1", "\"id\":0"),
            valid.Replace("\"id\":1", "\"id\":1.0"), valid.Replace("\"id\":1", "\"id\":\"1\""),
            valid.Replace("\"event\"", "\"event?\""), valid.Replace("\"prune\"", "\"thin\""),
            valid.Replace("\"prune\"", "\"harvest\""), valid.Replace("\"prune\"", "\"top\""),
            valid.Replace("\"organ\"", "\"primary_shoot\""), valid.Replace("\"organ\"", "\"axis\""),
        }) Refuse(() => ScenarioModel.Parse(prefix + invalid + suffix));
    }

    static void V2Evidence()
    {
        var draft = ScenarioModel.Parse("""
            {"run_spec_version":2,"template":"tomato.yaml","clock":"tomato_log_rate","management":{"termination_day":60,"events":[
                {"id":"discard","day":10,"phase":"start_of_day","action":"top","target":{"kind":"primary_shoot"}},
                {"id":"keep","day":21,"phase":"start_of_day","action":"prune","target":{"kind":"organ","id":14}},
                {"id":"later","day":41,"phase":"end_of_day","action":"harvest","target":{"kind":"organ","id":61}}
            ]},"scenario_info":{"id":"mapped","evidence":[
              {"path":"/management/events/0","conf":"M","note":"remove this evidence","src":"study-1","physical_page":2,"scope":"fixture","unit":"day"},
              {"path":"/management/events/1/day","conf":"M","note":"replace this evidence","src":"study-1","physical_page":2,"scope":"fixture","unit":"day"},
              {"path":"/management/events/1/target/id","conf":"M","note":"same organ evidence","src":"study-1","physical_page":2,"scope":"fixture","unit":"id"},
              {"path":"/management/events/2","conf":"E","note":"unchanged whole row evidence"},
              {"path":"/management/termination_day","conf":"E","note":"keep termination"},
              {"path":"/clock","conf":"E","note":"keep clock"}
            ]}}
            """);
        var row = draft.ScheduledEvents[1];
        draft.SetScheduledEvents(new[] { new ScenarioEvent(row.Id, 22, row.Phase, row.Action, row.OrganId), draft.ScheduledEvents[2] });
        var reopened = ScenarioModel.Parse(draft.ToJson());
        Assert(reopened.Evidence.Any(e => e.StartsWith("[M] /management/events/0/target/id") && e.Contains("same organ evidence")));
        Assert(reopened.Evidence.Any(e => e.StartsWith("[E] /management/events/1 ·") && e.Contains("unchanged whole row")));
        Assert(reopened.Evidence.Any(e => e.StartsWith("[D] /management/events/0/day")));
        Assert(reopened.Evidence.Any(e => e.StartsWith("[E] /clock")) && reopened.Evidence.Any(e => e.Contains("keep termination")));
        Assert(!reopened.Evidence.Any(e => e.Contains("remove this") || e.Contains("replace this")));
    }

    static void V2PlaybackTargets()
    {
        var draft = ScenarioModel.Create("tomato.yaml");
        var request = draft.PrepareRun(50);
        const string snapshot = """
            {"day":40,"crop":"tomato","lifecycle":{"terminal":false},"organs":[
             {"id":1,"type":"stem","parent":0}, {"id":2,"type":"leaf","parent":1},
             {"id":3,"type":"leaf","parent":1,"removed":true}, {"id":4,"type":"inflorescence","parent":1},
             {"id":5,"type":"fruit","parent":4,"maturity":1.0}, {"id":6,"type":"fruit","parent":4,"maturity":0.5},
             {"id":7,"type":"fruit","parent":4,"maturity":1.0,"harvested":true},
             {"id":8,"type":"fruit","parent":9,"maturity":1.0}, {"id":9,"type":"inflorescence","parent":1,"removed":true}]}
            """;
        var playback = new ScenarioManagementPreview(request.InputJson, snapshot, 50);
        var top = playback.ExploratoryTopping(draft);
        Assert(top.Day == 41 && top.Action == ScenarioEventAction.Top && top.Phase == ScenarioEventPhase.StartOfDay);
        Assert(playback.InspectOrgans(draft, ScenarioEventPhase.StartOfDay, ScenarioEventAction.Prune).Select(o => o.Id).SequenceEqual(new uint[] { 2, 4 }));
        Assert(playback.InspectOrgans(draft, ScenarioEventPhase.EndOfDay, ScenarioEventAction.Harvest).Single().Id == 5);
        Assert(playback.EventDay(draft, ScenarioEventPhase.EndOfDay) == 40);
        Refuse(() => new ScenarioManagementPreview(request.InputJson, snapshot, 40).ExploratoryTopping(draft));
        draft.SetIdentity("named", "metadata edit");
        Assert(playback.ExploratoryTopping(draft).Day == 41);
        draft.SetSeed("43");
        Refuse(() => playback.ExploratoryTopping(draft));
        Assert(draft.RunSpecVersion == 1);
    }

    static void Assert(bool condition, string message = "assertion failed")
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    static void Refuse(Action action)
    {
        try { action(); }
        catch (FormatException) { return; }
        throw new InvalidOperationException("Expected a format error.");
    }
}
