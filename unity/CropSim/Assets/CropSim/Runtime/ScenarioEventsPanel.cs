using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using CropSim.Core;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    /// <summary>Edits submitted management rows and reads targets from committed playback on request.</summary>
    public sealed class ScenarioEventsPanel : VisualElement
    {
        const string Opening = "Start of day", Closing = "End of day";
        static readonly string[] ActionLabels = { "Top primary shoot", "Prune organ", "Harvest ripe fruit" };
        readonly Func<ScenarioModel> _draft;
        readonly Func<ScenarioManagementPreview> _preview;
        readonly Action _changed;
        readonly Label _message = Note("");
        ScenarioEvent _existing;
        bool _editing;

        public ScenarioEventsPanel(Func<ScenarioModel> draft, Func<ScenarioManagementPreview> preview, Action changed)
        {
            _draft = draft;
            _preview = preview;
            _changed = changed;
        }

        public void RequireApplied()
        {
            if (_editing) throw new FormatException("Apply or cancel the scheduled event edit before continuing.");
        }

        public void Reset()
        {
            _editing = false;
            _existing = null;
            _message.text = "";
            Refresh();
        }

        public void Refresh()
        {
            if (_editing) return;
            Clear();
            var draft = _draft();
            Add(Note(draft.RunSpecVersion == 1
                ? "Adding a scheduled event upgrades this draft to scenario v2."
                : "Scenario v2 · submitted order. Native playback uses chronological phase and action order."));
            Add(Note("Event days use the crop calendar. Start-of-day uses the opening graph from the previous day. End-of-day uses the graph after growth. Native execution checks each target and rolls back an invalid day."));
            foreach (var entry in draft.ScheduledEvents)
            {
                var row = new VisualElement();
                row.Add(Note(entry.Id + " · day " + entry.Day.ToString(CultureInfo.InvariantCulture) + " · " + PhaseLabel(entry.Phase)
                    + " · " + ActionLabels[(int)entry.Action] + " · " + entry.TargetLabel));
                var buttons = new VisualElement { style = { flexDirection = FlexDirection.Row } };
                buttons.Add(new Button(() => Edit(entry)) { text = "Edit", tooltip = entry.Id });
                buttons.Add(new Button(() => Attempt(() => Replace(draft.ScheduledEvents.Where(item => item.Id != entry.Id)))) { text = "Remove", tooltip = entry.Id });
                row.Add(buttons);
                Add(row);
            }
            if (draft.Crop == "tomato" || draft.Crop == null)
            {
                Add(new Button(() => Edit(null)) { text = "Add scheduled event" });
                Add(new Button(() => Attempt(() =>
                {
                    var source = RequirePreview();
                    var eventPreset = source.ExploratoryTopping(draft);
                    Replace(draft.ScheduledEvents.Append(eventPreset));
                    _message.text = "Exploratory topping scheduled for day " + eventPreset.Day.ToString(CultureInfo.InvariantCulture) + ".";
                })) { text = "Use playback day for exploratory topping [D]" });
                Add(Note("Select a stored tomato day with an emerged stem. The preset uses the next stored day and requires a run with the same draft inputs. Topping arrests the primary apex and keeps existing organs and fruit ripening."));
            }
            else Add(Note("Scheduled management is available for tomato."));
            Add(_message);
        }

        void Edit(ScenarioEvent existing)
        {
            Clear();
            _message.text = "";
            _editing = true;
            _existing = existing;
            var id = new TextField("Event ID") { value = existing?.Id ?? "" };
            id.SetEnabled(existing == null);
            var day = new TextField("Event day (1–5000)") { value = existing?.Day.ToString(CultureInfo.InvariantCulture) ?? "" };
            var action = new DropdownField("Action", ActionLabels.ToList(), (int)(existing?.Action ?? ScenarioEventAction.Top));
            var phase = new DropdownField("Phase", new List<string> { Opening, Closing }, (int)(existing?.Phase ?? ScenarioEventPhase.StartOfDay));
            var organ = new TextField("Stable organ ID") { value = existing?.OrganId?.ToString(CultureInfo.InvariantCulture) ?? "" };
            var targetKind = Note("");
            var inspect = new Button { text = "Inspect matching playback targets" };
            var targets = new VisualElement();

            ScenarioEventAction SelectedAction() => (ScenarioEventAction)action.index;
            ScenarioEventPhase SelectedPhase() => phase.value == Opening ? ScenarioEventPhase.StartOfDay : ScenarioEventPhase.EndOfDay;
            void ShowApplicableFields()
            {
                var selectedAction = SelectedAction();
                bool hasOrgan = selectedAction != ScenarioEventAction.Top;
                phase.choices = selectedAction == ScenarioEventAction.Prune ? new List<string> { Opening, Closing }
                    : new List<string> { selectedAction == ScenarioEventAction.Top ? Opening : Closing };
                if (!phase.choices.Contains(phase.value)) phase.SetValueWithoutNotify(phase.choices[0]);
                targetKind.text = hasOrgan ? "Target type · stable organ" : "Target type · primary shoot";
                organ.style.display = hasOrgan ? DisplayStyle.Flex : DisplayStyle.None;
                inspect.style.display = hasOrgan ? DisplayStyle.Flex : DisplayStyle.None;
                targets.Clear();
            }
            action.RegisterValueChangedCallback(_ => ShowApplicableFields());
            phase.RegisterValueChangedCallback(_ => targets.Clear());
            inspect.clicked += () => Attempt(() =>
            {
                targets.Clear();
                var source = RequirePreview();
                var phaseChoice = SelectedPhase();
                var actionChoice = SelectedAction();
                var draft = _draft();
                var choices = source.InspectOrgans(draft, phaseChoice, actionChoice);
                if (choices.Count == 0) throw new FormatException("No eligible organs were found on the selected playback day.");
                var select = new DropdownField("Stored organ", choices.Select(choice => choice.Label).ToList(), 0);
                targets.Add(select);
                targets.Add(new Button(() => Attempt(() =>
                {
                    var current = RequirePreview();
                    if (current.Day != source.Day || !current.InspectOrgans(draft, phaseChoice, actionChoice).Any(item => item.Id == choices[select.index].Id))
                        throw new FormatException("Playback targets changed. Inspect the selected day again.");
                    organ.value = choices[select.index].Id.ToString(CultureInfo.InvariantCulture);
                    day.value = current.EventDay(draft, phaseChoice).ToString(CultureInfo.InvariantCulture);
                })) { text = "Use stored organ and event day" });
            });

            Add(Note(existing == null ? "Add a scheduled management event" : "Edit scheduled event " + existing.Id));
            Add(id);
            Add(day);
            Add(action);
            Add(phase);
            Add(targetKind);
            Add(organ);
            Add(inspect);
            Add(targets);
            Add(Note("Pruning targets an active leaf, cotyledon or inflorescence subtree. Harvest targets attached ripe fruit. Organ IDs come from inspected playback or the organ export. Changes to scenario inputs can change those IDs."));
            Add(Note("New inputs use [D] design evidence. The editor keeps mapped evidence on unchanged event fields."));
            Add(new Button(() => Attempt(() =>
            {
                if (!int.TryParse(day.value.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out int eventDay))
                    throw new FormatException("Enter an integer event day from 1 to 5000.");
                uint? organId = null;
                if (SelectedAction() != ScenarioEventAction.Top)
                {
                    if (!uint.TryParse(organ.value.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out uint value) || value == 0)
                        throw new FormatException("Enter a stable organ ID from 1 to 4294967295.");
                    organId = value;
                }
                var updated = new ScenarioEvent(id.value.Trim(), eventDay, SelectedPhase(), SelectedAction(), organId);
                var events = _draft().ScheduledEvents;
                Replace(_existing == null ? events.Append(updated) : events.Select(entry => entry.Id == _existing.Id ? updated : entry));
            })) { text = "Apply scheduled event" });
            Add(new Button(Reset) { text = "Cancel event edit" });
            Add(_message);
            ShowApplicableFields();
        }

        void Replace(IEnumerable<ScenarioEvent> events)
        {
            _draft().SetScheduledEvents(events);
            Reset();
            _changed();
        }

        ScenarioManagementPreview RequirePreview() => _preview?.Invoke()
            ?? throw new FormatException("Run this draft and select a stored tomato day before using playback targets.");

        void Attempt(Action action)
        {
            _message.text = "";
            try { action(); }
            catch (Exception error) { _message.text = error.Message; }
        }

        static string PhaseLabel(ScenarioEventPhase phase) => phase == ScenarioEventPhase.StartOfDay ? Opening : Closing;
        static Label Note(string text) => new Label(text) { style = { whiteSpace = WhiteSpace.Normal, fontSize = 11, marginBottom = 4 } };
    }
}
