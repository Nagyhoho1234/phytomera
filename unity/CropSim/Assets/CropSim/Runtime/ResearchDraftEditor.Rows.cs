using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using CropSim.Core;
using UnityEngine.UIElements;

namespace CropSim.Runtime
{
    internal sealed partial class ResearchDraftEditor
    {
        sealed class IntervalRow : VisualElement
        {
            readonly ResearchDraftEditor _owner;
            readonly ResearchDraftInterval _original;
            readonly TextField _start;
            readonly TextField _end;
            readonly Label _title = Note();
            readonly VisualElement _beamRows = new VisualElement();
            readonly List<BeamRow> _beams = new List<BeamRow>();
            readonly Button _addBeam;
            readonly Button _remove;
            int _index;

            internal IntervalRow(ResearchDraftEditor owner, ResearchDraftInterval interval)
            {
                _owner = owner;
                _original = interval;
                AddToClassList("research-draft-record");
                Add(_title);
                _start = Field("Start hour", "", NumberText(interval?.StartHour));
                _end = Field("End hour", "", NumberText(interval?.EndHour));
                Add(_start);
                Add(_end);
                Add(_beamRows);
                if (interval != null)
                    foreach (var beam in interval.Beams) _beams.Add(new BeamRow(owner, this, beam));
                _start.isReadOnly = _end.isReadOnly = owner._draft.IsReadOnly;
                if (owner._draft.IsReadOnly) return;
                _start.RegisterValueChangedCallback(_ => owner.LightEdited());
                _end.RegisterValueChangedCallback(_ => owner.LightEdited());
                var actions = Actions();
                _addBeam = Button("Add beam", "", () =>
                {
                    _beams.Add(new BeamRow(owner, this, null));
                    Bind(_index);
                    owner.LightEdited();
                });
                _remove = Button("Remove interval", "", () =>
                {
                    owner._intervals.Remove(this);
                    owner.RenderIntervals();
                    owner.LightEdited();
                });
                actions.Add(_addBeam);
                actions.Add(_remove);
                Add(actions);
            }

            internal void Bind(int index)
            {
                _index = index;
                name = "research-draft-interval-" + index;
                _title.text = "Light interval " + (index + 1);
                _start.name = name + "-start";
                _end.name = name + "-end";
                if (_addBeam != null) _addBeam.name = name + "-add-beam";
                if (_remove != null) _remove.name = name + "-remove";
                _beamRows.Clear();
                for (int i = 0; i < _beams.Count; i++)
                {
                    _beams[i].Bind(name, i);
                    _beamRows.Add(_beams[i]);
                }
            }

            internal ResearchDraftInterval Read(string scope, int index)
            {
                string location = scope + " intervals/" + index;
                var beams = _beams.Select((beam, i) => beam.Read(location + "/beams/" + i)).ToArray();
                double start = ReadNumber(_start, location + "/start_hour", 0, 24);
                double end = ReadNumber(_end, location + "/end_hour", 0, 24);
                return _original?.WithValues(start, end, beams) ?? new ResearchDraftInterval(start, end, beams);
            }

            internal void Remove(BeamRow beam)
            {
                _beams.Remove(beam);
                Bind(_index);
                _owner.LightEdited();
            }
        }

        sealed class BeamRow : VisualElement
        {
            readonly ResearchDraftBeam _original;
            readonly TextField _x;
            readonly TextField _y;
            readonly TextField _z;
            readonly TextField _par;
            readonly Button _remove;
            readonly Label _title = Note();

            internal BeamRow(ResearchDraftEditor owner, IntervalRow interval, ResearchDraftBeam beam)
            {
                _original = beam;
                AddToClassList("research-draft-record");
                Add(_title);
                _x = Field("Direction toward light · x", "", NumberText(beam?.X ?? 0));
                _y = Field("Direction toward light · y", "", NumberText(beam?.Y ?? 0));
                _z = Field("Direction toward light · z", "", NumberText(beam?.Z ?? 1));
                _par = Field("Normal PAR (µmol photons m⁻² s⁻¹)", "", NumberText(beam?.NormalPar ?? 0));
                foreach (var input in new[] { _x, _y, _z, _par })
                {
                    input.isReadOnly = owner._draft.IsReadOnly;
                    if (!input.isReadOnly) input.RegisterValueChangedCallback(_ => owner.LightEdited());
                    Add(input);
                }
                if (!owner._draft.IsReadOnly)
                {
                    _remove = Button("Remove beam", "", () => interval.Remove(this));
                    Add(_remove);
                }
            }

            internal void Bind(string interval, int index)
            {
                name = interval + "-beam-" + index;
                _title.text = "Beam " + (index + 1);
                _x.name = name + "-x";
                _y.name = name + "-y";
                _z.name = name + "-z";
                _par.name = name + "-par";
                if (_remove != null) _remove.name = name + "-remove";
            }

            internal ResearchDraftBeam Read(string location)
            {
                double x = ReadNumber(_x, location + "/toward_light/0");
                double y = ReadNumber(_y, location + "/toward_light/1");
                double z = ReadNumber(_z, location + "/toward_light/2");
                if (x == 0 && y == 0 && z == 0)
                    throw new ArgumentException(location + "/toward_light requires a nonzero direction.");
                double par = ReadNumber(_par, location + "/normal_par_umol_photons_m2_s", 0);
                return _original?.WithValues(x, y, z, par) ?? new ResearchDraftBeam(x, y, z, par);
            }
        }

        sealed class EventRow : VisualElement
        {
            readonly ResearchDraftEvent _original;
            readonly Label _title = Note();
            readonly Label _eligibility = Note();
            readonly DropdownField _candidates;
            readonly Button _up;
            readonly Button _down;
            readonly Button _remove;
            internal DropdownField Kind { get; }
            internal TextField Id { get; }

            internal EventRow(ResearchDraftEditor owner, ResearchDraftEvent item)
            {
                _original = item;
                AddToClassList("research-draft-record");
                Add(_title);
                Kind = Choice("Opening event", "", EventKinds);
                if (item != null) Kind.SetValueWithoutNotify(item.Kind);
                Id = Field("Stable organ ID", "", item?.OrganId.ToString(Invariant) ?? "");
                Add(Kind);
                Add(Id);
                Add(_eligibility);
                Kind.SetEnabled(!owner._draft.IsReadOnly);
                Id.isReadOnly = owner._draft.IsReadOnly;
                if (owner._draft.IsReadOnly) return;
                _candidates = Choice("Prior-close candidates", "", new[] { NoCandidate });
                Add(_candidates);
                _candidates.RegisterValueChangedCallback(change =>
                {
                    if (change.newValue == NoCandidate) return;
                    Id.value = change.newValue.Split(' ')[0];
                });
                Kind.RegisterValueChangedCallback(_ => owner.EventEdited());
                Id.RegisterValueChangedCallback(_ => owner.EventEdited());
                var actions = Actions();
                _up = Button("Move earlier", "", () => owner.MoveEvent(this, -1));
                _down = Button("Move later", "", () => owner.MoveEvent(this, 1));
                _remove = Button("Remove event", "", () =>
                {
                    owner._eventItems.Remove(this);
                    owner.EventEdited();
                    owner.BindEventRows();
                });
                actions.Add(_up);
                actions.Add(_down);
                actions.Add(_remove);
                Add(actions);
            }

            internal void Bind(int index, int count)
            {
                name = "research-draft-event-" + index;
                _title.text = "Opening event " + (index + 1);
                Kind.name = name + "-kind";
                Id.name = name + "-id";
                _eligibility.name = name + "-eligibility";
                if (_candidates == null) return;
                _candidates.name = name + "-candidates";
                _up.name = name + "-up";
                _up.SetEnabled(index > 0);
                _down.name = name + "-down";
                _down.SetEnabled(index < count - 1);
                _remove.name = name + "-remove";
            }

            internal ResearchDraftEvent Read(int day, int index)
            {
                long id = ReadOrganId(Id, "DAT " + day + " events/" + index + "/organ_id");
                return _original?.WithValues(Kind.value, id) ?? new ResearchDraftEvent(Kind.value, id);
            }

            internal void ShowEligibility(ResearchDay priorClose, HashSet<long> earlier)
            {
                var eligible = priorClose == null ? Array.Empty<ResearchOrgan>() : priorClose.Organs.Where(organ =>
                    organ.Attached && !earlier.Contains(organ.Id) && EligibleKind(Kind.value, organ)).ToArray();
                if (_candidates != null)
                {
                    var choices = new List<string> { NoCandidate };
                    choices.AddRange(eligible.Select(organ => organ.Id + " · " + organ.Kind + (organ.Ripe ? " · ripe" : "")));
                    _candidates.choices = choices;
                    _candidates.SetValueWithoutNotify(NoCandidate);
                    _candidates.SetEnabled(eligible.Length > 0);
                }
                _eligibility.text = priorClose == null ? "Eligibility pending."
                    : !long.TryParse(Id.value.Trim(), NumberStyles.None, Invariant, out long id) || id < 1 ? "Enter a positive stable organ ID."
                    : eligible.Any(organ => organ.Id == id) ? "Eligible in matching prior close. Native validation checks the opening event."
                    : "Ineligible in matching prior close for this event and order.";
            }

            static bool EligibleKind(string kind, ResearchOrgan organ)
            {
                switch (kind)
                {
                    case "prune_leaf": return organ.Kind == "leaf" || organ.Kind == "cotyledon";
                    case "thin_fruit": return organ.Kind == "fruit" && !organ.Ripe;
                    case "harvest_ripe_fruit": return organ.Kind == "fruit" && organ.Ripe;
                    default: return false;
                }
            }
        }
    }
}
