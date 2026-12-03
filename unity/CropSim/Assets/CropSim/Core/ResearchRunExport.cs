using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;

namespace CropSim.Core
{
    public static class ResearchRunExport
    {
        static readonly string[] ValueColumns =
        {
            "plant_age_degree_days", "attached_structure_mgDM", "attached_root_mgDM", "attached_stem_mgDM",
            "attached_leaf_mgDM", "attached_truss_support_mgDM", "attached_fruit_mgDM", "attached_fruit_count",
            "ripe_attached_fruit_count", "reserve_mgCH2O", "gross_mgCH2O", "maintenance_requested_mgCH2O",
            "maintenance_paid_mgCH2O", "maintenance_unpaid_mgCH2O", "allocation_mgCH2O", "structural_gain_mgDM",
            "exported_structure_mgDM", "exported_reserve_mgCH2O"
        };

        public static string DailyTsv(ResearchRun run, int? selectedDay = null)
        {
            if (run == null) throw new ArgumentNullException(nameof(run));
            var result = new StringBuilder();
            AppendMetadata(result, "run", run.Metadata, "per plant");
            Append(result, new object[] { "DAT", "declared_state_hash" }.Concat(ValueColumns));
            foreach (ResearchDay day in Select(run.Days, selectedDay))
                Append(result, new object[] { day.Day, day.StateHash }.Concat(Values(day).Cast<object>()));
            return result.ToString();
        }

        public static string ComparisonTsv(ResearchRunComparison comparison, int? selectedDay = null)
        {
            if (comparison == null) throw new ArgumentNullException(nameof(comparison));
            var result = new StringBuilder();
            AppendMetadata(result, "A", comparison.Left.Metadata, "per plant");
            AppendMetadata(result, "B", comparison.Right.Metadata, "per plant");
            Append(result, new object[] { "comparison", "same-DAT descriptive difference", "B minus A" });
            Append(result, new object[] { "DAT", "A_declared_state_hash", "B_declared_state_hash" }
                .Concat(ValueColumns.SelectMany(name => new[] { "A_" + name, "B_" + name, "B_minus_A_" + name })));
            foreach (ResearchComparisonDay frame in Select(comparison.Days, selectedDay))
            {
                var left = Values(frame.Left);
                var right = Values(frame.Right);
                var row = new List<object> { frame.Day, frame.Left.StateHash, frame.Right.StateHash };
                for (int i = 0; i < left.Length; ++i)
                {
                    row.Add(left[i]);
                    row.Add(right[i]);
                    row.Add(right[i] - left[i]);
                }
                Append(result, row);
            }
            return result.ToString();
        }

        public static string OrganTsv(ResearchRun run, int day)
        {
            if (run == null) throw new ArgumentNullException(nameof(run));
            if (day < 0 || day >= run.Days.Count) throw new ArgumentOutOfRangeException(nameof(day));
            var frame = run.Days[day];
            var result = new StringBuilder();
            AppendMetadata(result, "run", run.Metadata, "per organ or event");
            Append(result, new object[] { "DAT", "declared_state_hash", "id", "parent_id", "axis_id", "rank", "slot", "kind", "attached",
                "ripe", "birth_DAT", "removal_DAT", "age_degree_days", "attached_structure_mgDM", "exported_structure_mgDM" });
            foreach (ResearchOrgan organ in frame.Organs)
                Append(result, new object[] { day, frame.StateHash, organ.Id, organ.ParentId, organ.AxisId, organ.Rank, organ.Slot,
                    organ.Kind, organ.Attached, organ.Ripe, organ.BirthDay, organ.RemovalDay, organ.AgeDegreeDays,
                    organ.StructuralDmMg, organ.ExportedStructuralDmMg });
            Append(result, new object[] { "DAT", "event_kind", "organ_id", "exported_structure_mgDM", "exported_reserve_mgCH2O" });
            foreach (ResearchEvent item in frame.Events)
                Append(result, new object[] { day, item.Kind, item.OrganId, item.ExportedStructuralDmMg, item.ExportedReserveCh2OMg });
            return result.ToString();
        }

        static IEnumerable<T> Select<T>(IReadOnlyList<T> rows, int? day)
        {
            if (!day.HasValue) return rows;
            if (day.Value < 0 || day.Value >= rows.Count) throw new ArgumentOutOfRangeException(nameof(day));
            return new[] { rows[day.Value] };
        }

        static double?[] Values(ResearchDay day) => new double?[]
        {
            day.PlantAgeDegreeDays, day.AttachedStructuralDmMg, day.AttachedRootDmMg, day.AttachedStemDmMg,
            day.AttachedLeafDmMg, day.AttachedTrussSupportDmMg, day.AttachedFruitDmMg, day.AttachedFruitCount,
            day.RipeAttachedFruitCount, day.ReserveCh2OMg, day.Flux?.GrossCh2OMg, day.Flux?.MaintenanceRequestedCh2OMg,
            day.Flux?.MaintenancePaidCh2OMg, day.Flux?.MaintenanceUnpaidCh2OMg, day.Flux?.AllocationCh2OMg,
            day.Flux?.StructuralGainDmMg, day.Flux?.ExportedStructuralDmMg, day.Flux?.ExportedReserveCh2OMg
        };

        static void AppendMetadata(StringBuilder result, string slot, ResearchRunMetadata data, string quantityBasis)
        {
            void Field(string name, object value) => Append(result, new[] { slot, name, value });
            Field("evidence_scope", ResearchRunMetadata.EvidenceLabel);
            Field("quantity_basis", quantityBasis);
            Field("format", data.Format);
            Field("model_profile", data.ModelProfile);
            Field("profile_version", data.ProfileVersion);
            Field("parameter_set", data.ParameterSet);
            Field("case_id", data.CaseId);
            Field("declared_case_sha256", data.CaseSha256);
            Field("demand_rule", data.DemandRule);
            Field("source_rule", data.SourceRule);
            Field("light_mode", data.LightMode);
            Field("subdivision_depth", data.SubdivisionDepth);
            Field("committed_DAT", data.CommittedDay);
            Field("forcing_horizon_DAT", data.ForcingHorizon);
            Field("declared_build", data.BuildIdentity);
            Field("declared_hash_policy", data.HashPolicy);
            Field("computed_file_sha256", data.FileSha256);
            Field("computed_payload_sha256", data.PayloadSha256);
            Field("declared_base_revision", data.BaseRevision);
            Field("declared_base_file_sha256", data.BaseFileSha256);
            Field("declared_scenario_provenance_json", data.Provenance);
            Field("declared_resolved_parameters_json", data.ResolvedParameters);
            Field("declared_resolved_source_parameters_json", data.ResolvedSourceParameters);
        }

        static void Append(StringBuilder result, IEnumerable<object> fields)
        {
            result.Append(string.Join("\t", fields.Select(Cell)));
            result.Append('\n');
        }

        static string Cell(object value)
        {
            if (value is double number) return number.ToString("R", CultureInfo.InvariantCulture);
            if (!(value is string text)) return Convert.ToString(value, CultureInfo.InvariantCulture);
            text = text.Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ');
            var first = text.TrimStart();
            return first.Length > 0 && "=+-@".IndexOf(first[0]) >= 0 ? "'" + text : text;
        }
    }
}
