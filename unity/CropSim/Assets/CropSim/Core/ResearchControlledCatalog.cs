using System;
using System.Collections.Generic;

namespace CropSim.Core
{
    public sealed class ResearchControlledCatalog
    {
        public const string DirectoryName = "controlled-catalog";
        public const string ManifestName = "manifest.json";
        public const string ManifestSha256 = "7d48a9734658b4cf4cd4964855f1c2c86a9e3ecc6510260120c195496ee7698e";

        public IReadOnlyList<ResearchControlledPreset> Entries { get; }
        public static ResearchControlledCatalog Open(string catalogDirectory) => throw new NotImplementedException();
        public ResearchScenarioDraft OpenPreset(string caseId, int depth) => throw new NotImplementedException();
        public ResearchScenarioDraft CreateWholePlantDraft(string templatePath, string caseId, int depth,
            bool transferDepth, bool transferTemperature, bool transferLight, bool transferManagement) =>
            throw new NotImplementedException();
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
