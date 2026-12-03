using System;
using System.Collections.Generic;
using Newtonsoft.Json.Linq;

namespace CropSim.Core
{
    // Metres with Y up. Native (x,y,z) is displayed as (x,z,y).
    public readonly struct ResearchGeometryPoint
    {
        public ResearchGeometryPoint(double x, double y, double z) { X = x; Y = y; Z = z; }
        public double X { get; }
        public double Y { get; }
        public double Z { get; }

        public static ResearchGeometryPoint operator +(ResearchGeometryPoint a, ResearchGeometryPoint b) =>
            new ResearchGeometryPoint(a.X + b.X, a.Y + b.Y, a.Z + b.Z);
        public static ResearchGeometryPoint operator -(ResearchGeometryPoint a, ResearchGeometryPoint b) =>
            new ResearchGeometryPoint(a.X - b.X, a.Y - b.Y, a.Z - b.Z);
        public static ResearchGeometryPoint operator *(ResearchGeometryPoint p, double scale) =>
            new ResearchGeometryPoint(p.X * scale, p.Y * scale, p.Z * scale);
    }

    public sealed class ResearchOrganGeometry
    {
        internal ResearchOrganGeometry(ResearchOrgan organ, ResearchGeometryPoint origin, ResearchGeometryPoint tip,
            double radius, ResearchGeometryPoint halfSpan = default)
        {
            Organ = organ;
            Origin = origin;
            Tip = tip;
            Radius = radius;
            HalfSpan = halfSpan;
        }

        public ResearchOrgan Organ { get; }
        public ResearchGeometryPoint Origin { get; }
        public ResearchGeometryPoint Tip { get; }
        public double Radius { get; }
        public ResearchGeometryPoint HalfSpan { get; }
        public ResearchGeometryPoint BaseLeft => Origin - HalfSpan;
        public ResearchGeometryPoint BaseRight => Origin + HalfSpan;
        public ResearchGeometryPoint TipLeft => Tip - HalfSpan;
        public ResearchGeometryPoint TipRight => Tip + HalfSpan;
    }

    public static class ResearchGeometry
    {
        const double Radians = Math.PI / 180;
        const int Phyllotaxis = 137;
        const int FirstAzimuth = 90;
        const int BranchTilt = 30;
        const int OtherLaminaTilt = 70;

        internal static bool HasNativePoseConvention(string resolved)
        {
            if (string.IsNullOrEmpty(resolved)) return false;
            if (!(JObject.Parse(resolved)["equivalent_leaf_geometry"] is JObject pose)) return false;

            return JToken.DeepEquals(pose["main_first_azimuth_deg"], new JValue(FirstAzimuth)) &&
                JToken.DeepEquals(pose["phyllotaxis_deg"], new JValue(Phyllotaxis)) &&
                JToken.DeepEquals(pose["branch_inclination_to_vertical_deg"], new JValue(BranchTilt)) &&
                JToken.DeepEquals(pose["cotyledon_azimuth_deg"], new JArray(0, 180)) &&
                JToken.DeepEquals(pose["foliage_inclination_to_vertical_deg"], new JArray(90, 90, OtherLaminaTilt)) &&
                JToken.DeepEquals(pose["rectangle_aspect"], new JArray(5, 1, 2)) &&
                JToken.DeepEquals(pose["class_order"], new JArray("cotyledon", "main rank 1", "other"));
        }

        public static bool Supports(ResearchRunMetadata metadata) =>
            metadata != null && metadata.ProfileVersion == 1 && metadata.ParameterSet == "twiggy35-inventory-v1" &&
            (metadata.ModelProfile == "twiggy-red-determinate-inventory" ||
             metadata.ModelProfile == "twiggy-red-controlled-comparison") && metadata.HasNativePoseConvention;

        // The sizes and attachment IDs come from the selected committed inventory. The frozen pose
        // convention matches w4_plant_geometry.cpp. Root, support and fruit dimensions below are [D].
        public static IReadOnlyList<ResearchOrganGeometry> Create(ResearchDay day, ResearchRunMetadata metadata)
        {
            if (day == null) throw new ArgumentNullException(nameof(day));
            if (metadata == null) throw new ArgumentNullException(nameof(metadata));
            if (!Supports(metadata)) return null;

            var indexed = new ResearchOrganGeometry[day.Organs.Count + 1];
            var attached = new List<ResearchOrganGeometry>(day.Organs.Count);
            foreach (var organ in day.Organs)
            {
                if (!organ.Attached) continue;
                if (!organ.StemLengthM.HasValue) return null;
                var parent = indexed[organ.ParentId];
                var origin = parent?.Tip ?? default;
                ResearchOrganGeometry geometry;
                switch (organ.Kind)
                {
                    case "internode":
                        var direction = organ.AxisId == 0 ? new ResearchGeometryPoint(0, 1, 0) :
                            Horizontal(MainAzimuth(organ.AxisId)) * 0.5 + new ResearchGeometryPoint(0, Math.Sqrt(3) * 0.5, 0);
                        geometry = new ResearchOrganGeometry(organ, origin, origin + direction * organ.StemLengthM.Value,
                            organ.StemDiameterM.Value * 0.5);
                        break;
                    case "cotyledon":
                    case "leaf":
                        geometry = Lamina(organ, origin);
                        break;
                    case "truss_support":
                        double reach = 0.035 * LengthScale(organ.StructuralDmMg, 488);
                        var trussDirection = Horizontal(TrussAzimuth(organ));
                        var supportTip = origin + (trussDirection + new ResearchGeometryPoint(0, -0.24, 0)) * reach;
                        geometry = new ResearchOrganGeometry(organ, origin, supportTip, reach * 0.055);
                        break;
                    case "fruit":
                        geometry = Fruit(organ, parent);
                        break;
                    default: // The only remaining native kind is the root pool.
                        double rootScale = LengthScale(organ.StructuralDmMg, 100);
                        geometry = new ResearchOrganGeometry(organ, origin,
                            origin + new ResearchGeometryPoint(0, -0.048 * rootScale, 0), 0.005 * rootScale);
                        break;
                }
                indexed[organ.Id] = geometry;
                attached.Add(geometry);
            }
            return attached.AsReadOnly();
        }

        static int MainAzimuth(int rank) => rank == 0 ? 0 : (FirstAzimuth + (rank - 1) * Phyllotaxis) % 360;

        static ResearchGeometryPoint Horizontal(int angle)
        {
            switch (angle % 360)
            {
                case 0: return new ResearchGeometryPoint(1, 0, 0);
                case 90: return new ResearchGeometryPoint(0, 0, 1);
                case 180: return new ResearchGeometryPoint(-1, 0, 0);
                case 270: return new ResearchGeometryPoint(0, 0, -1);
                default: return new ResearchGeometryPoint(Math.Cos(angle % 360 * Radians), 0, Math.Sin(angle % 360 * Radians));
            }
        }

        static ResearchOrganGeometry Lamina(ResearchOrgan organ, ResearchGeometryPoint origin)
        {
            bool cotyledon = organ.Kind == "cotyledon";
            bool rankOne = organ.AxisId == 0 && organ.Rank == 1;
            double aspect = cotyledon ? 5 : rankOne ? 1 : 2;
            double area = organ.IntrinsicLaminaAreaM2.Value;
            if (area == 0) return new ResearchOrganGeometry(organ, origin, origin, 0);

            int opposite = organ.Slot == 2 ? 180 : 0;
            int angle = cotyledon ? opposite
                : organ.AxisId == 0 ? MainAzimuth(organ.Rank) + opposite
                : MainAzimuth(organ.AxisId) + (organ.Rank - 1) * Phyllotaxis;
            var horizontal = Horizontal(angle);
            var along = cotyledon || rankOne ? horizontal
                : horizontal * Math.Sin(OtherLaminaTilt * Radians) + new ResearchGeometryPoint(0, Math.Cos(OtherLaminaTilt * Radians), 0);
            double length = Math.Sqrt(area) * Math.Sqrt(aspect);
            var across = new ResearchGeometryPoint(-horizontal.Z, 0, horizontal.X);
            return new ResearchOrganGeometry(organ, origin, origin + along * length, 0, across * (area / length * 0.5));
        }

        static int TrussAzimuth(ResearchOrgan organ) => MainAzimuth(organ.AxisId == 0 ? organ.Rank : organ.AxisId + organ.Rank) + 60;

        static ResearchOrganGeometry Fruit(ResearchOrgan organ, ResearchOrganGeometry truss)
        {
            // Fixed slot placement keeps surviving siblings in place when a fruit is removed.
            int pair = (organ.Slot - 1) / 2;
            int side = organ.Slot % 2 == 0 ? -1 : 1;
            var forward = Horizontal(TrussAzimuth(truss.Organ));
            var across = new ResearchGeometryPoint(-forward.Z, 0, forward.X);
            var attachment = truss.Origin + (truss.Tip - truss.Origin) * (0.25 + 0.25 * pair);
            double radius = 0.014 * LengthScale(organ.StructuralDmMg, 1060);
            var center = attachment + across * (side * (0.004 + radius)) + new ResearchGeometryPoint(0, -0.005 - radius, 0);
            return new ResearchOrganGeometry(organ, attachment, center, radius);
        }

        static double LengthScale(double stock, double reference) => Math.Pow(stock / reference, 1.0 / 3);
    }
}
