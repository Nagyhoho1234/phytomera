using System;
using System.Collections.Generic;

namespace CropSim.Core
{
    public sealed class ScenarioPreset
    {
        public string Label { get; }
        public double TemperatureC { get; }
        public double ParMjM2Day { get; }
        public double Water { get; }
        public double Nitrogen { get; }

        ScenarioPreset(string label, double temperatureC, double parMjM2Day, double water, double nitrogen)
        {
            Label = label;
            TemperatureC = temperatureC;
            ParMjM2Day = parMjM2Day;
            Water = water;
            Nitrogen = nitrogen;
        }

        // Exploratory design inputs for paired contrasts. The crop and model provide the response.
        public static IReadOnlyList<ScenarioPreset> Choices { get; } = Array.AsReadOnly(new[]
        {
            new ScenarioPreset("Baseline", 20, 6, 1, 1),
            new ScenarioPreset("Warmer", 24, 6, 1, 1),
            new ScenarioPreset("Cooler", 16, 6, 1, 1),
            new ScenarioPreset("Lower PAR", 20, 3, 1, 1),
            new ScenarioPreset("Resource limitation", 20, 6, 0.6, 0.8)
        });

        public void Apply(ScenarioModel draft)
        {
            if (draft == null) throw new ArgumentNullException(nameof(draft));
            draft.ApplyPreset(Label, TemperatureC, ParMjM2Day, Water, Nitrogen);
        }
    }
}
