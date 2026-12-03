using System.Collections.Generic;
using System.Linq;
using CropSim.Runtime;
using Newtonsoft.Json.Linq;
using NUnit.Framework;
using UnityEngine.UIElements;

namespace CropSim.Tests
{
    public class OrganInspectionTests
    {
        [Test]
        public void SelectionKeepsExactIdsAndLoadDoesNotNotifyTheHost()
        {
            var notifications = new List<uint?>();
            var panel = new OrganInspectorPanel(notifications.Add);
            var frame = Day(42, true);
            panel.Load("A", frame, runLabel: "Reference tomato");
            Assert.AreEqual(0, notifications.Count);
            Assert.IsTrue(panel.Select(uint.MaxValue));
            Assert.AreEqual(uint.MaxValue, panel.SelectedId);
            Assert.AreEqual(uint.MaxValue, panel.HighlightId);
            StringAssert.Contains("Reference tomato", panel.Q<Label>("organ-run").text);
            StringAssert.Contains("#4294967295", panel.Q<Label>("organ-selection").text);
            Assert.AreEqual("Fresh mass 12.5 g fresh", panel.Q<Label>("organ-fresh-mass").text);
            Assert.AreEqual("Dry mass 1.25 gDM", panel.Q<Label>("organ-dry-mass").text);
            Assert.AreEqual(new uint?[] { uint.MaxValue }, notifications);

            panel.Load("A", Day(10, false));
            Assert.AreEqual(uint.MaxValue, panel.SelectedId);
            Assert.IsNull(panel.HighlightId);
            StringAssert.Contains("not born yet", panel.Q<Label>("organ-selection").text);
            Assert.AreEqual(1, notifications.Count);

            var removed = Day(43, true);
            removed["organs"][1]["removed"] = true;
            panel.Load("A", removed);
            Assert.IsNull(panel.HighlightId);
            StringAssert.Contains("Removed", panel.Q<Label>("organ-selection").text);
            Assert.AreEqual("Stored organ history", panel.Q<Label>("organ-trait-origin").text);
            Assert.AreEqual(1, notifications.Count);
            panel.Load("B", frame, runLabel: "Independent tomato");
            Assert.IsNull(panel.SelectedId);
            panel.ClearRun();
            Assert.AreEqual(1, notifications.Count);
        }

        [Test]
        public void OrganListAndRelationshipControlsUseCommittedIds()
        {
            var panel = new OrganInspectorPanel();
            panel.Load("A", Day(42, true));
            var list = panel.Q<ListView>("organ-list");
            Assert.AreEqual(2, list.itemsSource.Count);
            Assert.AreEqual("Find ID or type", panel.Q<TextField>("organ-search").label);
            CollectionAssert.AreEqual(new[] { "All types", "fruit", "inflorescence" }, panel.Q<DropdownField>("organ-types").choices);

            Assert.IsTrue(panel.Select(1));
            Assert.AreEqual("Show children (1)", panel.Q<Button>("organ-children").text);
            Assert.IsTrue(panel.Select(uint.MaxValue));
            StringAssert.Contains("Parent #1", panel.Q<Button>("organ-parent").text);
        }

        [Test]
        public void StoredManagementAndStopDoNotReplaceOrganTraitsOrEvidence()
        {
            var snapshot = Day(43, true);
            snapshot["organs"][1]["harvested"] = true;
            ((JObject)snapshot["organs"][1]).Remove("dry_mass_g");
            snapshot["lifecycle"] = new JObject { ["stop_reason"] = "management_termination" };
            snapshot["events"] = new JArray(new JObject
            {
                ["kind"] = "management", ["id"] = "ripe-harvest", ["action"] = "harvest", ["phase"] = "end_of_day",
                ["target"] = new JObject { ["kind"] = "organ", ["id"] = uint.MaxValue },
                ["affected_organ_ids"] = new JArray(uint.MaxValue), ["fresh_mass_g"] = 12.5, ["dry_mass_g"] = 1.25
            });
            var provenance = new JObject { ["used_parameters"] = new JObject
            {
                ["fruit_mass_g"] = new JObject { ["conf"] = "E", ["rows"] = new JArray("paper:p4") },
                ["fruit_dry_matter_fraction"] = new JObject { ["conf"] = "L", ["src"] = new JArray("located-study") }
            } };
            var prior = snapshot.DeepClone();
            var priorProvenance = provenance.DeepClone();
            var panel = new OrganInspectorPanel();
            panel.Load("A", snapshot, provenance);
            panel.Select(uint.MaxValue);
            Assert.AreEqual("Dry mass unknown", panel.Q<Label>("organ-dry-mass").text);
            StringAssert.Contains("Harvested", panel.Q<Label>("organ-selection").text);
            StringAssert.Contains("management termination", panel.Q<Label>("organ-stop").text);
            var events = panel.Q<Foldout>("organ-events").Query<Label>().ToList().Select(label => label.text);
            Assert.IsTrue(events.Any(line => line.Contains("Management · harvest") && line.Contains("#4294967295") && line.Contains("1.25 gDM")));
            var evidence = panel.Q<Foldout>("organ-evidence").Query<Label>().ToList().Select(label => label.text);
            Assert.IsTrue(evidence.Any(line => line.Contains("Estimate [E]") && line.Contains("paper:p4")));
            Assert.IsTrue(evidence.Any(line => line.Contains("Located [L]") && line.Contains("located-study")));
            Assert.IsTrue(JToken.DeepEquals(prior, snapshot) && JToken.DeepEquals(priorProvenance, provenance));
        }

        static JObject Day(int day, bool hasFruit)
        {
            var organs = new JArray(new JObject
            {
                ["id"] = 1, ["type"] = "inflorescence", ["parent"] = 0, ["birth_day"] = 8,
                ["harvested"] = false, ["removed"] = false
            });
            if (hasFruit)
                organs.Add(new JObject
                {
                    ["id"] = uint.MaxValue, ["type"] = "fruit", ["parent"] = 1, ["birth_day"] = 21,
                    ["harvested"] = false, ["removed"] = false, ["mass_g"] = 12.5, ["dry_mass_g"] = 1.25,
                    ["maturity"] = 1, ["radius_m"] = 0.02
                });
            return new JObject { ["day"] = day, ["stage"] = "reproductive", ["crop"] = "tomato", ["organs"] = organs };
        }
    }
}
