using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using static CropSim.Core.ResearchJson;

namespace CropSim.Core
{
    sealed class ResearchSnapshot
    {
        internal const int MaximumOrgans = 256;
        static readonly int[] Axes = { 0, 1, 2, 7 };
        internal int Day { get; private set; }
        internal double Age { get; private set; }
        internal double Reserve { get; private set; }
        internal ResearchOrgan[] Organs { get; private set; }
        internal double[] AttachedMass { get; private set; }
        internal ResearchLedger Cumulative { get; private set; }

        internal static ResearchSnapshot Read(JObject node, int day, ResearchSnapshot previous)
        {
            Require(Integer(node, "day") == day, $"Expected committed snapshot DAT {day}.");
            var rows = Array(Need(node, "organs"));
            Require(rows.Count > 0 && rows.Count <= MaximumOrgans &&
                (previous == null || rows.Count >= previous.Organs.Length), $"Invalid organ inventory length at DAT {day}.");
            var organs = new ResearchOrgan[rows.Count];
            var attached = new double[5];
            double age = Number(node, "plant_age_degree_days");
            var slots = new HashSet<(int parent, int axis, string kind, int slot)>();
            var fruitSlots = new Dictionary<int, int>();
            for (int i = 0; i < organs.Length; ++i)
            {
                var row = Object(rows[i]);
                var organ = ReadOrgan(row);
                string identity = $"Organ {organ.Id} at DAT {day}";
                int organClass = MassClass(organ.Kind);
                Require(organ.Id == i + 1 && organ.ParentId < organ.Id && Axes.Contains(organ.AxisId) &&
                    organ.BirthDay <= day && slots.Add((organ.ParentId, organ.AxisId, organ.Kind, organ.Slot)),
                    $"{identity} has an invalid ID, parent, axis, birth or sibling slot.");
                Require((organ.Kind == "root") == (i == 0) &&
                    (organ.ParentId != 0 || organ.Kind == "root" || (i == 1 && organ.Kind == "internode" && organ.Rank == 0)) &&
                    (i != 0 || (organ.Attached && organ.ParentId == 0 && organ.Rank == 0 && organ.AxisId == 0 && organ.Slot == 0)),
                    $"{identity} has an invalid root or basal attachment.");
                Require(organ.Attached
                    ? !organ.RemovalDay.HasValue && organ.ExportedStructuralDmMg == 0
                    : organ.RemovalDay > organ.BirthDay && organ.RemovalDay <= day && organ.StructuralDmMg == 0,
                    $"{identity} has inconsistent attachment and exported stock.");
                Require(!organ.Ripe || organ.Kind == "fruit", $"{identity} cannot have a ripe flag.");
                if (organ.StemLengthM.HasValue)
                {
                    bool carryingStock = organ.Attached && organ.StructuralDmMg > 0;
                    bool hasStem = carryingStock && organ.Kind == "internode";
                    bool hasLamina = carryingStock && (organ.Kind == "leaf" || organ.Kind == "cotyledon");
                    Require((organ.StemLengthM > 0) == hasStem && (organ.StemDiameterM > 0) == hasStem &&
                        (organ.IntrinsicLaminaAreaM2 > 0) == hasLamina &&
                        (!hasLamina || organ.ParentId > 0 && (organ.Kind != "leaf" || organ.Rank > 0)),
                        $"{identity} has inconsistent native geometry dimensions.");
                }

                if (organ.ParentId > 0)
                {
                    var parent = organs[organ.ParentId - 1];
                    Require(parent.Attached && organ.BirthDay >= parent.BirthDay &&
                        parent.Kind == (organ.Kind == "fruit" ? "truss_support" : "internode"),
                        $"{identity} has an invalid parent relationship.");
                    if (organ.Kind == "fruit")
                    {
                        int slot = fruitSlots[parent.Id] + 1;
                        Require(organ.Slot == slot && slot <= 8 && organ.Rank == parent.Rank && organ.AxisId == parent.AxisId,
                            $"{identity} has inconsistent truss identity or slot.");
                        fruitSlots[parent.Id] = slot;
                    }
                }
                if (organ.Kind == "truss_support") fruitSlots.Add(organ.Id, 0);

                ResearchOrgan old = previous != null && i < previous.Organs.Length ? previous.Organs[i] : null;
                if (old == null)
                {
                    Require(organ.BirthDay == day && organ.Attached && (day == 0 ||
                        (organ.StructuralDmMg == 0 && organ.AgeDegreeDays == 0 && !organ.Ripe)),
                        $"{identity} is not a valid new organ.");
                }
                else
                {
                    Require(old.Kind == organ.Kind && old.ParentId == organ.ParentId && old.AxisId == organ.AxisId &&
                        old.Rank == organ.Rank && old.Slot == organ.Slot && old.BirthDay == organ.BirthDay &&
                        organ.AgeDegreeDays >= old.AgeDegreeDays && (!old.Ripe || organ.Ripe) &&
                        (!old.RemovalDay.HasValue || (old.RemovalDay == organ.RemovalDay &&
                            old.ExportedStructuralDmMg == organ.ExportedStructuralDmMg &&
                            old.AgeDegreeDays == organ.AgeDegreeDays && old.Ripe == organ.Ripe)),
                        $"{identity} changes an established identity or tombstone.");
                    Require(old.RemovalDay.HasValue || !organ.RemovalDay.HasValue || organ.RemovalDay == day,
                        $"{identity} was removed on an inconsistent day.");
                }

                organs[i] = organ;
                if (organ.Attached) attached[organClass] += organ.StructuralDmMg;
            }

            var trusses = Array(Need(node, "trusses"));
            Require(trusses.Count == fruitSlots.Count, $"Incomplete truss inventory at DAT {day}.");
            foreach (var value in trusses)
            {
                var row = Object(value);
                int id = Integer(row, "truss_id");
                Require(fruitSlots.TryGetValue(id, out int slotsIssued) && Integer(row, "issued_fruit_slots") == slotsIssued,
                    $"Inconsistent truss slots at DAT {day}.");
                fruitSlots.Remove(id);
            }

            var axes = Array(Need(node, "axes"));
            Require(axes.Count == Axes.Length, $"Invalid axis inventory at DAT {day}.");
            for (int i = 0; i < axes.Count; ++i)
            {
                var row = Object(axes[i]);
                int id = Axes[i];
                int rank = organs.Where(o => o.Kind == "internode" && o.AxisId == id)
                    .Select(o => o.Rank).DefaultIfEmpty().Max();
                int attachment = i == 0 ? 0 : organs.FirstOrDefault(o =>
                    o.Kind == "internode" && o.AxisId == 0 && o.Rank == id)?.Id ?? 0;
                Require(Integer(row, "axis_id") == id && Integer(row, "largest_rank") == rank &&
                    Integer(row, "attachment_id") == attachment, $"Inconsistent axis cursor at DAT {day}.");
            }

            var rates = Array(Need(node, "relative_growth_rates_per_day"));
            Require(rates.Count == 5, $"Expected five native relative growth rates at DAT {day}.");
            foreach (var rate in rates) Number(rate);
            var cumulative = ResearchLedger.Read(Object(Need(node, "cumulative")));
            if (previous == null)
                Require(cumulative.Values.All(value => value == 0), "The DAT 0 cumulative ledger must be zero.");

            Require(Finite(attached.Sum()) && (previous == null || age >= previous.Age),
                $"Invalid inventory total or plant thermal age at DAT {day}.");
            return new ResearchSnapshot
            {
                Day = day, Age = age, Reserve = Number(node, "reserve_ch2o_mg"), Organs = organs,
                AttachedMass = attached, Cumulative = cumulative
            };
        }

        static ResearchOrgan ReadOrgan(JObject row)
        {
            var removal = Need(row, "removal_day");
            bool hasLength = row.TryGetValue("stem_length_m", out var length);
            bool hasDiameter = row.TryGetValue("stem_diameter_m", out var diameter);
            bool hasArea = row.TryGetValue("intrinsic_lamina_area_m2", out var area);
            Require(hasLength == hasDiameter && hasLength == hasArea, "Incomplete native organ geometry dimensions.");
            return new ResearchOrgan(Integer(row, "id"), Integer(row, "parent_id"), Integer(row, "axis_id"),
                Integer(row, "rank"), Integer(row, "slot"), Integer(row, "birth_day"),
                removal.Type == JTokenType.Null ? (int?)null : Integer(removal, ResearchRunImporter.MaximumDays),
                Text(row, "kind"), Boolean(row, "attached"), Boolean(row, "ripe"), Number(row, "age_degree_days"),
                Number(row, "structural_dm_mg"), Number(row, "exported_structural_dm_mg"),
                hasArea ? Number(area) : (double?)null, hasLength ? Number(length) : (double?)null,
                hasDiameter ? Number(diameter) : (double?)null);
        }

        internal static int MassClass(string kind)
        {
            switch (kind)
            {
                case "root": return 0;
                case "internode": return 1;
                case "cotyledon":
                case "leaf": return 2;
                case "truss_support": return 3;
                case "fruit": return 4;
                default: throw new System.IO.InvalidDataException($"Unsupported native organ kind '{kind}'.");
            }
        }
    }

    sealed class ResearchLedger
    {
        static readonly string[] MassFields = { "root_dm_mg", "stem_dm_mg", "leaf_dm_mg", "truss_support_dm_mg", "fruit_dm_mg" };
        static readonly string[] SubstrateFields = { "gross_ch2o_mg", "maintenance_paid_ch2o_mg",
            "maintenance_unpaid_ch2o_mg", "allocation_ch2o_mg" };
        static readonly string[] ExportGroups = { "management", "harvest", "shedding" };

        internal double[] Substrate { get; private set; }
        internal double[] Gain { get; private set; }
        internal double[][] Exports { get; private set; }
        internal IEnumerable<double> Values => Substrate.Concat(Gain).Concat(Exports.SelectMany(row => row));

        internal static ResearchLedger Read(JObject ledger) => new ResearchLedger
        {
            Substrate = SubstrateFields.Select(field => Number(ledger, field)).ToArray(),
            Gain = Structure(Object(Need(ledger, "structural_gain"))),
            Exports = ExportGroups.Select(group =>
            {
                var record = Object(Need(ledger, group));
                return Structure(Object(Need(record, "structure"))).Concat(new[] { Number(record, "reserve_ch2o_mg") }).ToArray();
            }).ToArray()
        };

        static double[] Structure(JObject node) => MassFields.Select(field => Number(node, field)).ToArray();

        internal void CheckCumulative(ResearchSnapshot current, ResearchSnapshot previous)
        {
            var expected = previous.Cumulative.Values.Zip(Values, (left, right) => left + right);
            foreach (var pair in expected.Zip(current.Cumulative.Values, (left, right) => (left, right)))
                Match(pair.left, pair.right, $"Inconsistent cumulative ledger at DAT {current.Day}.");
        }
    }

    sealed class ResearchDiagnostics
    {
        internal ResearchEvent[] Events { get; private set; }
        internal ResearchDayFlux Flux { get; private set; }
        ResearchLedger Ledger { get; set; }
        double OpeningReserve { get; set; }
        double ClosingReserve { get; set; }
        double ThermalIncrement { get; set; }
        string Source { get; set; }
        (int id, double allocation, double gain)[] Growth { get; set; }

        internal static ResearchDiagnostics Read(JObject row, int day)
        {
            Require(Integer(row, "day") == day, $"Expected daily diagnostics DAT {day}.");
            var ledger = ResearchLedger.Read(Object(Need(row, "ledger")));
            double requested = Number(row, "maintenance_requested_ch2o_mg");
            double gross = Number(row, "gross_ch2o_mg");
            double paid = Number(row, "maintenance_paid_ch2o_mg");
            double unpaid = Number(row, "maintenance_unpaid_ch2o_mg");
            double allocation = Number(row, "total_allocation_ch2o_mg");
            var totals = new[] { gross, paid, unpaid, allocation };
            for (int i = 0; i < totals.Length; ++i)
                Match(totals[i], ledger.Substrate[i], $"Daily substrate and ledger disagree at DAT {day}.");
            Match(requested, paid + unpaid, $"Maintenance partition disagrees at DAT {day}.");
            double gain = ledger.Gain.Sum();
            double exportedMass = ledger.Exports.Sum(group => group.Take(5).Sum());
            double exportedReserve = ledger.Exports.Sum(group => group[5]);
            Require(Finite(gain) && Finite(exportedMass) && Finite(exportedReserve),
                $"A daily ledger total is outside the finite range at DAT {day}.");

            var events = Array(Need(row, "events"));
            var growth = Array(Need(row, "growth"));
            Require(events.Count <= 3 * ResearchSnapshot.MaximumOrgans && growth.Count <= ResearchSnapshot.MaximumOrgans,
                $"Too many event or growth rows at DAT {day}.");
            return new ResearchDiagnostics
            {
                Ledger = ledger,
                OpeningReserve = Number(row, "opening_reserve_ch2o_mg"),
                ClosingReserve = Number(row, "closing_reserve_ch2o_mg"),
                ThermalIncrement = Number(row, "thermal_increment_degree_days"),
                Source = row.ContainsKey("source_rule") ? Text(row, "source_rule") : null,
                Events = events.Select(item =>
                {
                    var e = Object(item);
                    return new ResearchEvent(Text(e, "kind"), Integer(e, "organ_id"),
                        Number(e, "exported_structural_dm_mg"), Number(e, "exported_reserve_ch2o_mg"));
                }).ToArray(),
                Growth = growth.Select(item =>
                {
                    var organ = Object(item);
                    return (Integer(organ, "organ_id"), Number(organ, "allocation_ch2o_mg"), Number(organ, "structural_gain_dm_mg"));
                }).ToArray(),
                Flux = new ResearchDayFlux(gross, requested, paid, unpaid, allocation, gain, exportedMass, exportedReserve)
            };
        }

        internal void Check(ResearchRunMetadata metadata, ResearchSnapshot current, ResearchSnapshot previous, JObject forcing)
        {
            int day = current.Day;
            Require(Source == metadata.SourceRule, $"Daily source differs from the native envelope at DAT {day}.");
            Match(previous.Reserve, OpeningReserve, $"Opening reserve disagrees with prior snapshot at DAT {day}.");
            Match(current.Reserve, ClosingReserve, $"Closing reserve disagrees with committed snapshot at DAT {day}.");
            Match(previous.Age + ThermalIncrement, current.Age, $"The plant thermal clock disagrees at DAT {day}.");
            Match(OpeningReserve + Flux.GrossCh2OMg, ClosingReserve + Flux.MaintenancePaidCh2OMg +
                Flux.AllocationCh2OMg + Flux.ExportedReserveCh2OMg, $"Daily carbohydrate ledger does not close at DAT {day}.");
            Ledger.CheckCumulative(current, previous);

            CheckGrowth(current, previous);
            CheckEvents(current, previous, Array(Need(forcing, "events")));
            for (int i = 0; i < current.AttachedMass.Length; ++i)
                Match(previous.AttachedMass[i] + Ledger.Gain[i], current.AttachedMass[i] + Ledger.Exports.Sum(group => group[i]),
                    $"Daily structural ledger does not close by organ class at DAT {day}.");
        }

        void CheckGrowth(ResearchSnapshot current, ResearchSnapshot previous)
        {
            int day = current.Day;
            Require(Growth.Length == previous.Organs.Length, $"Growth rows do not match the opening organ inventory at DAT {day}.");
            var gains = new double[5];
            double allocation = 0;
            for (int i = 0; i < Growth.Length; ++i)
            {
                var row = Growth[i];
                var before = previous.Organs[i];
                var after = current.Organs[i];
                Require(row.id == before.Id, $"Growth rows contain mismatched organ IDs at DAT {day}.");
                Match(before.StructuralDmMg + row.gain,
                    after.StructuralDmMg + (before.Attached && !after.Attached ? after.ExportedStructuralDmMg : 0),
                    $"Growth and committed structural mass disagree for organ {after.Id} at DAT {day}.");
                gains[ResearchSnapshot.MassClass(before.Kind)] += row.gain;
                allocation += row.allocation;
            }
            for (int i = 0; i < gains.Length; ++i)
                Match(gains[i], Ledger.Gain[i], $"Organ gains disagree with the daily ledger at DAT {day}.");
            Match(allocation, Flux.AllocationCh2OMg, $"Organ substrate allocations disagree at DAT {day}.");
        }

        void CheckEvents(ResearchSnapshot current, ResearchSnapshot previous, JArray scheduled)
        {
            int day = current.Day;
            var exports = new[] { new double[6], new double[6], new double[6] };
            var seen = new HashSet<(int id, string kind)>();
            var removed = new HashSet<int>();
            int scheduledIndex = 0;
            int lastPhase = 0;
            foreach (var item in Events)
            {
                string kind = item.Kind;
                int id = item.OrganId;
                Require(id > 0 && id <= current.Organs.Length && seen.Add((id, kind)),
                    $"Event has an invalid or duplicate organ reference at DAT {day}.");
                var organ = current.Organs[id - 1];
                var old = id <= previous.Organs.Length ? previous.Organs[id - 1] : null;
                int group = ExportGroup(kind);
                int phase = group == 2 ? 2 : group >= 0 ? 0 : 1;
                Require(phase >= lastPhase, $"Event sequence has inconsistent opening and closing order at DAT {day}.");
                lastPhase = phase;
                if (group >= 0)
                {
                    int organClass = ResearchSnapshot.MassClass(organ.Kind);
                    bool validKind = kind == "thin_fruit" ? organ.Kind == "fruit" && !organ.Ripe :
                        kind == "harvest_ripe_fruit" ? organ.Kind == "fruit" && organ.Ripe : organClass == 2;
                    Require(validKind && old != null && old.Attached && organ.RemovalDay == day && removed.Add(id),
                        $"Removal event disagrees with organ {id} and its tombstone at DAT {day}.");
                    Match(item.ExportedStructuralDmMg, organ.ExportedStructuralDmMg,
                        $"Event and tombstone exported masses disagree for organ {id} at DAT {day}.");
                    exports[group][organClass] += item.ExportedStructuralDmMg;
                    exports[group][5] += item.ExportedReserveCh2OMg;

                    if (group != 2)
                    {
                        Require(scheduledIndex < scheduled.Count, $"Unscheduled opening management event at DAT {day}.");
                        var expected = Object(scheduled[scheduledIndex++]);
                        Require(Integer(expected, "organ_id") == id && Text(expected, "kind") == kind,
                            $"Opening management event disagrees with the declared order at DAT {day}.");
                        Match(item.ExportedStructuralDmMg, old.StructuralDmMg,
                            $"Opening removal stock disagrees with the preceding snapshot at DAT {day}.");
                    }
                }
                else
                {
                    bool valid = kind == "birth" ? old == null :
                        kind == "fruit_set" ? old == null && organ.Kind == "fruit" && seen.Contains((id, "birth")) :
                        kind == "ripe" && old != null && !old.Ripe && organ.Ripe && organ.Attached;
                    Require(valid && item.ExportedStructuralDmMg == 0 && item.ExportedReserveCh2OMg == 0,
                        $"Unexpected development event for organ {id} at DAT {day}.");
                }
            }

            Require(scheduledIndex == scheduled.Count, $"Missing declared opening management event at DAT {day}.");
            foreach (var organ in current.Organs)
            {
                if (organ.BirthDay == day)
                {
                    Require(seen.Contains((organ.Id, "birth")) &&
                        (organ.Kind != "fruit" || seen.Contains((organ.Id, "fruit_set"))),
                        $"Missing development event for new organ {organ.Id} at DAT {day}.");
                }
                else if (organ.Ripe && !previous.Organs[organ.Id - 1].Ripe)
                {
                    Require(seen.Contains((organ.Id, "ripe")), $"Missing ripening event for organ {organ.Id} at DAT {day}.");
                }
                Require(organ.RemovalDay != day || removed.Contains(organ.Id),
                    $"Missing removal event for organ {organ.Id} at DAT {day}.");
            }
            for (int group = 0; group < exports.Length; ++group)
                for (int col = 0; col < exports[group].Length; ++col)
                    Match(exports[group][col], Ledger.Exports[group][col], $"Events and export ledger disagree at DAT {day}.");
        }

        static int ExportGroup(string kind)
        {
            switch (kind)
            {
                case "prune_leaf":
                case "thin_fruit": return 0;
                case "harvest_ripe_fruit": return 1;
                case "natural_shedding": return 2;
                default: return -1;
            }
        }
    }
}
