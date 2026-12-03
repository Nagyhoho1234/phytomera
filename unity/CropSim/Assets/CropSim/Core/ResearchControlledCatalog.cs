using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    public sealed class ResearchControlledCatalog
    {
        public const string DirectoryName = "controlled-catalog";
        public const string ManifestName = "manifest.json";
        public const string ManifestSha256 = "7d48a9734658b4cf4cd4964855f1c2c86a9e3ecc6510260120c195496ee7698e";

        ResearchControlledCatalog(IReadOnlyList<ResearchControlledPreset> entries)
        {
            Entries = entries;
        }

        public IReadOnlyList<ResearchControlledPreset> Entries { get; }

        /// <summary>Open the complete matrix pinned to the generated catalog's manifest bytes.</summary>
        public static ResearchControlledCatalog Open(string catalogDirectory)
        {
            string root = Path.GetFullPath(catalogDirectory);
            byte[] bytes = ResearchScenarioDraft.ReadBytes(Path.Combine(root, ManifestName));
            if (ResearchScenarioDraft.Digest(bytes) != ManifestSha256)
                throw new InvalidDataException("The controlled catalog manifest does not match the frozen release SHA-256.");
            JObject manifest = ResearchScenarioDraft.ParseObject(bytes, isScenario: false);
            var entries = new List<ResearchControlledPreset>();
            foreach (JObject row in (JArray)manifest["cases"])
            {
                string caseId = (string)row["case_id"];
                int depth = (int)row["depth"];
                string filename = "depth-" + depth.ToString(CultureInfo.InvariantCulture) + ".json";
                if ((string)row["input_path"] != caseId + "/" + filename)
                    throw new InvalidDataException("Unexpected path in the controlled catalog.");
                entries.Add(new ResearchControlledPreset(caseId, depth, (string)row["input_raw_sha256"],
                    Path.Combine(root, caseId, filename), (string)row["demand_rule"], (string)row["source_rule"]));
            }
            return new ResearchControlledCatalog(entries.AsReadOnly());
        }

        public ResearchScenarioDraft OpenPreset(string caseId, int depth)
        {
            var preset = Entries.FirstOrDefault(entry => entry.CaseId == caseId && entry.Depth == depth);
            if (preset == null) throw new ArgumentException("Choose a catalog case at depth 1, 4 or 5.", nameof(caseId));
            var draft = ResearchScenarioDraft.Open(preset.ScenarioPath, preset.Sha256, useLineage: false);
            if (!draft.IsControlled || draft.CaseId != preset.CaseId || draft.SubdivisionDepth != preset.Depth ||
                draft.DemandRule != preset.DemandRule || draft.SourceRule != preset.SourceRule)
                throw new InvalidDataException("The preset does not match the selected controlled case and depth.");
            return draft;
        }

        public ResearchScenarioDraft CreateWholePlantDraft(string templatePath, string caseId, int depth,
            bool transferDepth, bool transferTemperature, bool transferLight, bool transferManagement)
        {
            var preset = OpenPreset(caseId, depth);
            var draft = ResearchScenarioDraft.NewWholePlant(templatePath);
            draft.TransferFrom(preset, transferDepth, transferTemperature, transferLight, transferManagement);
            return draft;
        }
    }

    public sealed class ResearchControlledPreset
    {
        internal ResearchControlledPreset(string caseId, int depth, string sha256, string scenarioPath,
            string demandRule, string sourceRule)
        {
            CaseId = caseId;
            Depth = depth;
            Sha256 = sha256;
            ScenarioPath = scenarioPath;
            DemandRule = demandRule;
            SourceRule = sourceRule;
        }

        public string CaseId { get; }
        public int Depth { get; }
        public string Sha256 { get; }
        public string ScenarioPath { get; }
        public string DemandRule { get; }
        public string SourceRule { get; }
    }
}
