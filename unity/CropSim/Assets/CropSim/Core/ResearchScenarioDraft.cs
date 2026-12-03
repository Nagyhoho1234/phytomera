using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.IO;
using System.Linq;

namespace CropSim.Core
{
    public sealed class ResearchDraftInitial
    {
        public ResearchDraftInitial(double? reserveCh2OMg, IEnumerable<double> relativeGrowthRatesPerDay,
            int? subdivisionDepth, double? parAbsorptance)
        {
            ReserveCh2OMg = reserveCh2OMg;
            RelativeGrowthRatesPerDay = relativeGrowthRatesPerDay == null ? null :
                System.Array.AsReadOnly(relativeGrowthRatesPerDay.ToArray());
            SubdivisionDepth = subdivisionDepth;
            ParAbsorptance = parAbsorptance;
        }

        public double? ReserveCh2OMg { get; }
        public IReadOnlyList<double> RelativeGrowthRatesPerDay { get; }
        public int? SubdivisionDepth { get; }
        public double? ParAbsorptance { get; }
    }

    public sealed class ResearchDraftDay
    {
        public ResearchDraftDay(int day, double meanTemperatureC, IEnumerable<ResearchDraftInterval> intervals,
            IEnumerable<ResearchDraftEvent> events)
        {
            Day = day;
            MeanTemperatureC = meanTemperatureC;
            Intervals = System.Array.AsReadOnly(intervals.ToArray());
            Events = System.Array.AsReadOnly(events.ToArray());
        }

        public int Day { get; }
        public double MeanTemperatureC { get; }
        public IReadOnlyList<ResearchDraftInterval> Intervals { get; }
        public IReadOnlyList<ResearchDraftEvent> Events { get; }
    }

    public sealed class ResearchDraftInterval
    {
        public ResearchDraftInterval(double startHour, double endHour, IEnumerable<ResearchDraftBeam> beams)
        {
            StartHour = startHour;
            EndHour = endHour;
            Beams = System.Array.AsReadOnly(beams.ToArray());
        }

        public double StartHour { get; }
        public double EndHour { get; }
        public IReadOnlyList<ResearchDraftBeam> Beams { get; }
    }

    public sealed class ResearchDraftBeam
    {
        public ResearchDraftBeam(double x, double y, double z, double normalPar)
        {
            X = x;
            Y = y;
            Z = z;
            NormalPar = normalPar;
        }

        public double X { get; }
        public double Y { get; }
        public double Z { get; }
        public double NormalPar { get; }
    }

    public sealed class ResearchDraftEvent
    {
        public ResearchDraftEvent(string kind, int organId)
        {
            Kind = kind;
            OrganId = organId;
        }

        public string Kind { get; }
        public int OrganId { get; }
    }

    public sealed class ResearchDraftProvenance
    {
        internal ResearchDraftProvenance(string origin, string confidence, string units, string description)
        {
            Origin = origin;
            Confidence = confidence;
            Units = units;
            Description = description;
        }

        public string Origin { get; }
        public string Confidence { get; }
        public string Units { get; }
        public string Description { get; }
    }

    public sealed class ResearchSavedDraft
    {
        internal ResearchSavedDraft(string name, string scenarioPath, string lineagePath, string sha256)
        {
            Name = name;
            ScenarioPath = scenarioPath;
            LineagePath = lineagePath;
            Sha256 = sha256;
        }

        public string Name { get; }
        public string ScenarioPath { get; }
        public string LineagePath { get; }
        public string Sha256 { get; }
    }

    public sealed class ResearchScenarioDraft
    {
        public const int MaximumTargetDay = 80;
        public string SourcePath { get; }
        public string SourceSha256 { get; }
        public bool IsReadOnly { get; }
        public bool IsControlled { get; }
        public string CaseId { get; }
        public string DemandRule { get; }
        public string SourceRule { get; }
        public string Format { get; }
        public string ProfileId { get; }
        public int ProfileVersion { get; }
        public string ParameterSet { get; }
        public string LightMode { get; }
        public int Horizon { get; }
        public int MaxTargetDay { get; }
        public bool IsModified { get; }
        public int SubdivisionDepth { get; }
        public ResearchSavedDraft Saved { get; }
        public static ResearchScenarioDraft NewWholePlant(string templatePath) => throw new NotImplementedException();
        public static ResearchScenarioDraft Open(string scenarioPath) => throw new NotImplementedException();
        public ResearchSavedDraft SaveAs(string draftsRoot, string name) => throw new NotImplementedException();
        public ResearchDraftInitial ReadInitial() => throw new NotImplementedException();
        public void SetInitial(ResearchDraftInitial value) => throw new NotImplementedException();
        public ResearchDraftDay ReadDay(int dat) => throw new NotImplementedException();
        public void ApplyForcing(int firstDay, int lastDay, double? meanTemperatureC,
            IEnumerable<ResearchDraftInterval> intervals) => throw new NotImplementedException();
        public void SetEvents(int day, IEnumerable<ResearchDraftEvent> events) => throw new NotImplementedException();
        public ResearchDraftProvenance ProvenanceAt(string pointer) => throw new NotImplementedException();
        public bool MatchesCommittedPrefix(ResearchRun run, int eventDay) => throw new NotImplementedException();
    }
}
