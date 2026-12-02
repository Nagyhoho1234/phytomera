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
