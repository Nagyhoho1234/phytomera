using System;
using System.Collections.Generic;
using System.Linq;

namespace CropSim.Core
{
    /// <summary>One entry of the top-level model-profile picker (Crop, Model profile, Scenario).</summary>
    public sealed class ShellProfile
    {
        public string Code { get; }
        public string Label { get; }
        public string LabelHu { get; }
        /// <summary>Native single-plant profile id, or null for research and reserved profiles.</summary>
        public string NativeProfileId { get; }
        public bool Research { get; }
        public bool Enabled { get; }
        public string Tooltip { get; }

        internal ShellProfile(string code, string label, string labelHu, string nativeId, bool research, bool enabled, string tooltip)
        {
            Code = code; Label = label; LabelHu = labelHu; NativeProfileId = nativeId; Research = research; Enabled = enabled; Tooltip = tooltip;
        }
    }

    public static class ShellModel
    {
        public const string W4 = "W4";
        public const string Yield = "Y";
        public const string YieldTooltip = "Vanthoor (2011) tomato yield model coupled to the botanical architecture (greenhouse season). Tomato only.";

        public static IReadOnlyList<ShellProfile> Profiles { get; } = Array.AsReadOnly(new[]
        {
            new ShellProfile("F", "F", "F", "fractal-anchored", false, true, "Fractal anchored: bounded stochastic self-similar architecture."),
            new ShellProfile("B", "B", "B", "botanical", false, true, "Botanical: procedural architecture from botanical anchors."),
            new ShellProfile("S", "S", "S", "reduced-dm", false, true, "Reduced dry matter: source/sink budget with feedback into leaf expansion and fruit size."),
            new ShellProfile(W4, "W4 research (Twiggy Red)", "W4 kutatás (Twiggy Red)", null, true, true,
                "Twiggy Red whole-plant and controlled research runs (tomato only). Unvalidated research profile."),
            new ShellProfile(Yield, "Y (yield model)", "Y (termésmodell)", "yield-vanthoor-botanical", false, true, YieldTooltip)
        });

        public static ShellProfile ByCode(string code) =>
            Profiles.FirstOrDefault(p => p.Code == code) ?? throw new ArgumentException("Unknown profile " + code, nameof(code));

        public static string CodeForNative(string nativeId) =>
            nativeId == "yield-vanthoor-fractal" ? Yield : Profiles.FirstOrDefault(p => p.NativeProfileId == nativeId)?.Code ?? "B";

        public const string YieldSpring = "Coupled spring greenhouse";
        public const string YieldCooler = "Coupled cooler greenhouse";
        /// <summary>Scenario picker for the Y profile: both use the Vanthoor model on the botanical architecture.</summary>
        public static IReadOnlyList<string> YieldScenarios { get; } = Array.AsReadOnly(new[] { YieldSpring, YieldCooler });
        public const string YieldExample = "coupled_spring_greenhouse.json";
        public const string YieldCoolerForcing = "forcing/greenhouse_spring_cooler.csv";

        public static readonly string[] Crops = { "tomato", "maize", "potato" };

        /// <summary>Scenario picker for single-plant profiles: the exploratory forcing presets.</summary>
        public static IReadOnlyList<string> SinglePlantScenarios { get; } = Array.AsReadOnly(
            ScenarioPreset.Choices.Select(p => p.Label).ToArray());

        public const string W4Example = "80-day controlled example (view)";
        public const string W4WholePlant = "Whole-plant example (run native)";
        public const string W4Controlled = "Controlled example (run native)";
        public static IReadOnlyList<string> W4Scenarios { get; } = Array.AsReadOnly(new[] { W4Example, W4WholePlant, W4Controlled });
    }
}
