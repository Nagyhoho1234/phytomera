"""Generate and verify the W4-37 calendar from exact threshold crossings."""

import argparse
import json
from fractions import Fraction as F
from math import ceil, floor
from pathlib import Path

HORIZON = 80
THERMAL_START = F(390)
DAILY_THERMAL = F('15.3')
BRANCH_AXES = (1, 2, 7)
FIXTURE_DIR = Path(__file__).parent


def first_crossing(axis, rank):
    """Find the first calendar boundary satisfying a single phytomer threshold."""
    def reached(clock):
        if axis:
            return clock >= 603 and floor(F('.0097') * clock - F('5.82')) >= rank
        a, b = F('.0000241'), F('.047')
        u = min(clock, b / (2 * a))
        return floor(b * u - a * u * u - F('12.53')) >= rank

    return next(day for day in range(HORIZON + 1) if reached(THERMAL_START + DAILY_THERMAL * day))


def calendar():
    organs = []

    def emit(kind, parent, axis, rank, day, **extra):
        index = len(organs) + 1
        organs.append(dict(id=index, kind=kind, parent_id=parent, axis_id=axis, rank=rank,
                           birth_day=day, **extra))
        return index

    emit('root', 0, 0, 0, 0)
    emit('internode', 0, 0, 0, 0)
    emit('cotyledon', 2, 0, 0, 0)
    emit('cotyledon', 2, 0, 0, 0)
    emit('internode', 2, 0, 1, 0)
    emit('leaf', 5, 0, 1, 0)
    emit('leaf', 5, 0, 1, 0)
    emit('internode', 5, 0, 2, 0)
    emit('leaf', 8, 0, 2, 0)
    stems = {(0, 0): 2, (0, 1): 5, (0, 2): 8}
    crossings = sorted(
        [(first_crossing(0, rank), 0, rank) for rank in range(3, 11)]
        + [(first_crossing(axis, rank), axis, rank) for axis in BRANCH_AXES for rank in range(1, 5)],
    )
    # Each fruit threshold is independent of reserve and previous fruits. Schedule its event
    # when the governing truss is created, using a closed-form calendar offset and exact decimals.
    due = {}
    daily = []
    for day in range(HORIZON + 1):
        for crossing, axis, rank in crossings:
            if crossing != day:
                continue
            parent = stems[0, axis] if axis and rank == 1 else stems[axis, rank - 1]
            stem = emit('internode', parent, axis, rank, day)
            stems[axis, rank] = stem
            emit('leaf', stem, axis, rank, day)
            if (axis == 0 and rank >= 6) or (axis != 0 and rank == 4):
                truss = emit('truss_support', stem, axis, rank, day)
                for slot in range(1, 9):
                    earliest_age = F('204.8177') + (slot - 1) * F('42.4')
                    set_day = day + ceil(earliest_age / DAILY_THERMAL)
                    due.setdefault(set_day, []).append((truss, axis, rank, slot))
        for truss, axis, rank, slot in sorted(due.get(day, ())):
            emit('fruit', truss, axis, rank, day, slot=slot, ripe_day=day + ceil(F(607) / DAILY_THERMAL))
        fruit = [o for o in organs if o['kind'] == 'fruit']
        daily.append({'day': day,
                          'plant_age_tenths_degree_days': 3900 + 153 * day,
                          'main_rank': max(rank for axis, rank in stems if axis == 0),
                          'branch_ranks': [max((rank for axis, rank in stems if axis == key), default=0)
                                        for key in BRANCH_AXES],
                          'birth_ids': [o['id'] for o in organs if o['birth_day'] == day],
                          'fruit_set_ids': [o['id'] for o in fruit if o['birth_day'] == day],
                          'ripe_ids': [o['id'] for o in fruit if o['ripe_day'] == day],
                          'issued_fruit': len(fruit), 'ripe_fruit': sum(o['ripe_day'] <= day for o in fruit)})
    assert len(organs) == 121
    assert daily[-1]['issued_fruit'] == 64
    assert daily[-1]['ripe_fruit'] == 17
    assert [o['birth_day'] for o in organs if o['kind'] == 'truss_support'] == [11,14,18,23,30,41,41,41]
    return {'organs': organs, 'days': daily}


def reference_input():
    def design(description):
        return {'origin': 'Frozen W4-36 reference experiment', 'confidence': 'D',
                'units': 'Units in the named fields', 'description': description}
    return {'format': 'cropsim-w4-plant-scenario-1',
            'model_profile': {'id': 'twiggy-red-determinate-inventory', 'version': 1},
            'parameter_set': 'twiggy35-inventory-v1',
            'initial': {'reserve_ch2o_mg': 0, 'relative_growth_rates_per_day': [0]*5,
                        'light_mode': 'geometry-resolved-direct', 'subdivision_depth': 1, 'par_absorptance': 1},
            'days': [{'day': day, 'mean_temperature_c': 21, 'events': [],
                      'intervals': [{'start_hour': 0, 'end_hour': 16,
                                     'beams': [{'toward_light': [0,0,1],
                                                'normal_par_umol_photons_m2_s': 230}]}]}
                     for day in range(1, HORIZON+1)],
            'provenance': {'/parameter_set': design('Named published-parameter and design vector.'),
                           '/initial': design('Specified transplant reserve, prior history and optical design.'),
                           '/days': design('Reference temperatures and normal PAR under a prescribed directional beam.')}}


def compact(payload):
    fields = []
    for key, value in payload.items():
        if isinstance(value, list):
            content = ',\n'.join('    ' + json.dumps(row) for row in value)
            fields.append(f'  "{key}": [\n{content}\n  ]')
        else:
            fields.append(f'  "{key}": ' + json.dumps(value))
    return '{\n' + ',\n'.join(fields) + '\n}\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='regenerate the independent fixtures')
    options = parser.parse_args()
    for name, payload in [('calendar-80-expected.json', calendar()), ('reference-80.json', reference_input())]:
        path = FIXTURE_DIR / name
        if options.write:
            path.write_bytes(compact(payload).encode('utf-8'))
        assert json.loads(path.read_text(encoding='utf-8')) == payload, name
    print('Independent rational calendar verified for 81 snapshots, 121 organ IDs, 64 fruit slots and 17 ripe fruits.')


if __name__ == '__main__':
    main()
