using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    public sealed class ResearchRunMetadata
    {
        public const string EvidenceLabel = "Modeled structural research output · Display checks only";

        internal ResearchRunMetadata(string format, string modelProfile, int profileVersion, string parameterSet,
            string caseId, string caseSha256, string demandRule, string sourceRule, string lightMode,
            int subdivisionDepth, int committedDay, int forcingHorizon, string buildIdentity, string hashPolicy,
            string fileSha256, string payloadSha256, string provenance, string resolvedParameters,
            string resolvedSourceParameters, string baseRevision, string baseFileSha256)
        {
            Format = format;
            ModelProfile = modelProfile;
            ProfileVersion = profileVersion;
            ParameterSet = parameterSet;
            CaseId = caseId;
            CaseSha256 = caseSha256;
            DemandRule = demandRule;
            SourceRule = sourceRule;
            LightMode = lightMode;
            SubdivisionDepth = subdivisionDepth;
            CommittedDay = committedDay;
            ForcingHorizon = forcingHorizon;
            BuildIdentity = buildIdentity;
            HashPolicy = hashPolicy;
            FileSha256 = fileSha256;
            PayloadSha256 = payloadSha256;
            Provenance = provenance;
            ResolvedParameters = resolvedParameters;
            HasNativePoseConvention = ResearchGeometry.HasNativePoseConvention(resolvedParameters);
            ResolvedSourceParameters = resolvedSourceParameters;
            BaseRevision = baseRevision;
            BaseFileSha256 = baseFileSha256;
        }

        public string Format { get; }
        public string ModelProfile { get; }
        public int ProfileVersion { get; }
        public string ParameterSet { get; }
        public string CaseId { get; }
        public string CaseSha256 { get; }
        public string DemandRule { get; }
        public string SourceRule { get; }
        public string LightMode { get; }
        public int SubdivisionDepth { get; }
        public int CommittedDay { get; }
        public int ForcingHorizon { get; }
        public string BuildIdentity { get; }
        public string HashPolicy { get; }
        public string FileSha256 { get; }
        public string PayloadSha256 { get; }
        public string Provenance { get; }
        public string ResolvedParameters { get; }
        internal bool HasNativePoseConvention { get; }
        public string ResolvedSourceParameters { get; }
        public string BaseRevision { get; }
        public string BaseFileSha256 { get; }
    }

    public sealed class ResearchRun
    {
        readonly JObject _embeddedScenario;

        internal ResearchRun(ResearchRunMetadata metadata, ResearchDay[] days, JObject embeddedScenario,
            long fileBytes, long payloadBytes, bool gzip)
        {
            Metadata = metadata;
            Days = Array.AsReadOnly(days);
            _embeddedScenario = embeddedScenario;
            FileBytes = fileBytes;
            PayloadBytes = payloadBytes;
            IsGzip = gzip;
        }

        public ResearchRunMetadata Metadata { get; }
        public IReadOnlyList<ResearchDay> Days { get; }
        internal JObject EmbeddedScenario => (JObject)_embeddedScenario?.DeepClone();
        internal bool HasEmbeddedScenario => _embeddedScenario != null;
        internal long FileBytes { get; }
        internal long PayloadBytes { get; }
        internal bool IsGzip { get; }
    }

    public sealed class ResearchOrgan
    {
        internal ResearchOrgan(int id, int parentId, int axisId, int rank, int slot, int birthDay, int? removalDay,
            string kind, bool attached, bool ripe, double age, double mass, double exportedMass,
            double? laminaArea, double? stemLength, double? stemDiameter)
        {
            Id = id;
            ParentId = parentId;
            AxisId = axisId;
            Rank = rank;
            Slot = slot;
            BirthDay = birthDay;
            RemovalDay = removalDay;
            Kind = kind;
            Attached = attached;
            Ripe = ripe;
            AgeDegreeDays = age;
            StructuralDmMg = mass;
            ExportedStructuralDmMg = exportedMass;
            IntrinsicLaminaAreaM2 = laminaArea;
            StemLengthM = stemLength;
            StemDiameterM = stemDiameter;
        }

        public int Id { get; }
        public int ParentId { get; }
        public int AxisId { get; }
        public int Rank { get; }
        public int Slot { get; }
        public int BirthDay { get; }
        public int? RemovalDay { get; }
        public string Kind { get; }
        public bool Attached { get; }
        public bool Ripe { get; }
        public double AgeDegreeDays { get; }
        public double StructuralDmMg { get; }
        public double ExportedStructuralDmMg { get; }
        public double? IntrinsicLaminaAreaM2 { get; }
        public double? StemLengthM { get; }
        public double? StemDiameterM { get; }
    }

    public sealed class ResearchEvent
    {
        internal ResearchEvent(string kind, int organId, double exportedMass, double exportedReserve)
        {
            Kind = kind;
            OrganId = organId;
            ExportedStructuralDmMg = exportedMass;
            ExportedReserveCh2OMg = exportedReserve;
        }

        public string Kind { get; }
        public int OrganId { get; }
        public double ExportedStructuralDmMg { get; }
        public double ExportedReserveCh2OMg { get; }
    }

    public sealed class ResearchDayFlux
    {
        internal ResearchDayFlux(double gross, double requested, double paid, double unpaid, double allocation,
            double gain, double exportedMass, double exportedReserve)
        {
            GrossCh2OMg = gross;
            MaintenanceRequestedCh2OMg = requested;
            MaintenancePaidCh2OMg = paid;
            MaintenanceUnpaidCh2OMg = unpaid;
            AllocationCh2OMg = allocation;
            StructuralGainDmMg = gain;
            ExportedStructuralDmMg = exportedMass;
            ExportedReserveCh2OMg = exportedReserve;
        }

        public double GrossCh2OMg { get; }
        public double MaintenanceRequestedCh2OMg { get; }
        public double MaintenancePaidCh2OMg { get; }
        public double MaintenanceUnpaidCh2OMg { get; }
        public double AllocationCh2OMg { get; }
        public double StructuralGainDmMg { get; }
        public double ExportedStructuralDmMg { get; }
        public double ExportedReserveCh2OMg { get; }
    }

    public sealed class ResearchDay
    {
        internal ResearchDay(int day, string stateHash, double age, double reserve,
            ResearchOrgan[] organs, ResearchEvent[] events, ResearchDayFlux flux, double[] attachedMass)
        {
            Day = day;
            StateHash = stateHash;
            PlantAgeDegreeDays = age;
            ReserveCh2OMg = reserve;
            Organs = Array.AsReadOnly(organs);
            Events = Array.AsReadOnly(events);
            Flux = flux;
            AttachedRootDmMg = attachedMass[0];
            AttachedStemDmMg = attachedMass[1];
            AttachedLeafDmMg = attachedMass[2];
            AttachedTrussSupportDmMg = attachedMass[3];
            AttachedFruitDmMg = attachedMass[4];
            AttachedStructuralDmMg = attachedMass.Sum();
            AttachedFruitCount = organs.Count(o => o.Attached && o.Kind == "fruit");
            RipeAttachedFruitCount = organs.Count(o => o.Attached && o.Kind == "fruit" && o.Ripe);
        }

        public int Day { get; }
        public string StateHash { get; }
        public double PlantAgeDegreeDays { get; }
        public double ReserveCh2OMg { get; }
        public double AttachedStructuralDmMg { get; }
        public double AttachedRootDmMg { get; }
        public double AttachedStemDmMg { get; }
        public double AttachedLeafDmMg { get; }
        public double AttachedTrussSupportDmMg { get; }
        public double AttachedFruitDmMg { get; }
        public int AttachedFruitCount { get; }
        public int RipeAttachedFruitCount { get; }
        public IReadOnlyList<ResearchOrgan> Organs { get; }
        public IReadOnlyList<ResearchEvent> Events { get; }
        public ResearchDayFlux Flux { get; }
    }

    public sealed class ResearchComparisonDay
    {
        internal ResearchComparisonDay(ResearchDay left, ResearchDay right) { Left = left; Right = right; }

        public int Day => Left.Day;
        public ResearchDay Left { get; }
        public ResearchDay Right { get; }
    }

    public sealed class ResearchRunComparison
    {
        ResearchRunComparison(ResearchRun left, ResearchRun right, ResearchComparisonDay[] days, List<string> differences)
        {
            Left = left;
            Right = right;
            Days = Array.AsReadOnly(days);
            Differences = differences.AsReadOnly();
        }

        public ResearchRun Left { get; }
        public ResearchRun Right { get; }
        public IReadOnlyList<ResearchComparisonDay> Days { get; }
        public IReadOnlyList<string> Differences { get; }

        public static ResearchRunComparison Create(ResearchRun left, ResearchRun right)
        {
            if (left == null) throw new ArgumentNullException(nameof(left));
            if (right == null) throw new ArgumentNullException(nameof(right));
            var a = left.Metadata;
            var b = right.Metadata;
            if (a.Format != b.Format || a.ModelProfile != b.ModelProfile || a.ProfileVersion != b.ProfileVersion ||
                a.ParameterSet != b.ParameterSet)
                throw new ArgumentException("Research comparisons require the same native format, model profile, version and parameter set.");

            var differences = new List<string>();
            void Compare(string label, object first, object second)
            {
                if (!Equals(first, second))
                    differences.Add($"{label} (A / B)  {first ?? "Unspecified"} / {second ?? "Unspecified"}");
            }

            Compare("Case", a.CaseId, b.CaseId);
            Compare("Declared case digest", a.CaseSha256, b.CaseSha256);
            Compare("Demand rule", a.DemandRule, b.DemandRule);
            Compare("Source rule", a.SourceRule, b.SourceRule);
            Compare("Light mode", a.LightMode, b.LightMode);
            Compare("Subdivision depth", a.SubdivisionDepth, b.SubdivisionDepth);
            Compare("Build identity", a.BuildIdentity, b.BuildIdentity);
            Compare("Declared hash policy", a.HashPolicy, b.HashPolicy);
            Compare("Forcing horizon", a.ForcingHorizon, b.ForcingHorizon);
            Compare("Committed day", a.CommittedDay, b.CommittedDay);
            var days = new ResearchComparisonDay[Math.Min(left.Days.Count, right.Days.Count)];
            for (int day = 0; day < days.Length; ++day)
                days[day] = new ResearchComparisonDay(left.Days[day], right.Days[day]);

            return new ResearchRunComparison(left, right, days, differences);
        }
    }
}

