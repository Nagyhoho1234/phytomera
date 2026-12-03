"""Independent CLI contract probes. Run against an isolated reference checkout."""

import argparse
import copy
from contextlib import redirect_stderr
from dataclasses import replace
from fractions import Fraction
import hashlib
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch


MODULE = 'research.wave4.derived_fruit.reference'
MAX_BYTES = 4_194_304
MARKER = b'prior engineering evidence\r\n'


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def to_bytes(value):
    return json.dumps(value, separators=(',', ':'), allow_nan=False).encode('utf-8')


def read_strict(payload):
    def records(pairs):
        record = dict(pairs)
        require(len(record) == len(pairs), 'duplicate output key')
        return record

    def reject_constant(token):
        raise ValueError(f'nonfinite output constant {token}')

    def finite_float(token):
        value = float(token)
        require(math.isfinite(value), 'nonfinite binary64 output number')
        return value

    return json.loads(payload.decode('utf-8'), object_pairs_hook=records,
                      parse_constant=reject_constant, parse_float=finite_float)


class Probes:
    def __init__(self, candidate, fixtures, output):
        self.candidate = candidate.resolve(strict=True)
        self.fixtures = fixtures.resolve(strict=True)
        self.output = output.resolve()
        self.output.mkdir(exist_ok=False)
        self.case_count = 0

    def case(self, name):
        directory = self.output / name
        directory.mkdir()
        return directory

    def invoke(self, directory, source, destination, succeeds, expected_status='invalid_request'):
        before = source.read_bytes()
        call = subprocess.run(
            [sys.executable, '-E', '-s', '-B', '-m', MODULE,
             '--input', str(source), '--output', str(destination)],
            cwd=self.candidate, capture_output=True, timeout=30, check=False,
        )
        (directory / 'stdout.txt').write_bytes(call.stdout)
        (directory / 'stderr.txt').write_bytes(call.stderr)
        self.case_count += 1
        require((call.returncode == 0) == succeeds,
                f'{directory.name}: exit {call.returncode}: {call.stderr.decode(errors="replace")}')
        require(source.read_bytes() == before, f'{directory.name}: request changed')
        require(not tuple(directory.glob('.derived-fruit-*')), f'{directory.name}: leaked staging file')
        if succeeds:
            require(not call.stderr, f'{directory.name}: unexpected stderr')
            return destination.read_bytes()
        require(call.stderr and b'Traceback (most recent call last)' not in call.stderr,
                f'{directory.name}: no clean diagnostic')
        exit_codes = {'invalid_request': 2, 'numerical_failure': 3, 'publication_failure': 4}
        diagnostic = read_strict(call.stderr)
        require(call.returncode == exit_codes[expected_status] and diagnostic['status'] == expected_status,
                f'{directory.name}: wrong failure category {diagnostic}')
        return diagnostic

    def payload(self, name, request, succeeds, prior=False, expected_status='invalid_request'):
        directory = self.case(name)
        source = directory / 'input.json'
        destination = directory / 'result.json'
        source.write_bytes(request)
        if prior:
            destination.write_bytes(MARKER)
        response = self.invoke(directory, source, destination, succeeds, expected_status)
        if prior:
            require(destination.read_bytes() == MARKER, f'{name}: prior evidence bytes changed')
        elif not succeeds:
            require(not destination.exists(), f'{name}: rejected request published a result')
        return response

    def requests(self):
        request = read_strict((self.fixtures / 'dry_opening.json').read_bytes())
        valid = to_bytes(request)
        require(b'"water_g":0' in valid, 'fixture opening must have zero water')
        for name, token in (
            ('boolean', b'true'), ('numeric_string', b'"0"'), ('nan', b'NaN'),
            ('infinity', b'Infinity'), ('overflow', b'1e9999'),
            ('underflow', b'1e-9999'), ('negative_underflow', b'-1e-9999'),
            ('negative_opening', b'-1'), ('above_opening_cap', b'1001'),
        ):
            changed = valid.replace(b'"water_g":0', b'"water_g":' + token, 1)
            self.payload(name, changed, False)
        duplicate = valid.replace(b'"water_g":0', b'"water_g":0,"wa\\u0074er_g":1', 1)
        self.payload('duplicate_decoded_key', duplicate, False)
        ordinary_duplicate = valid.replace(b'"water_g":0', b'"water_g":0,"water_g":1', 1)
        self.payload('duplicate_literal_key', ordinary_duplicate, False)
        self.payload('utf8_bom', b'\xef\xbb\xbf' + valid, False)
        self.payload('invalid_utf8', b'\xff' + valid, False)
        self.payload('trailing_json', valid + b'{}', False)
        self.payload('unsupported_version', valid.replace(b'derived-fruit/1', b'derived-fruit/2'), False)
        self.payload('byte_cap_exclusive', valid + b' ' * (MAX_BYTES + 1 - len(valid)), False)
        canonical_zero = self.payload('byte_cap_inclusive', valid + b' ' * (MAX_BYTES - len(valid)), True)
        signed_zero = valid.replace(b'"water_g":0', b'"water_g":-0e999999999999999999999999', 1)
        require(self.payload('mathematical_zero_lexeme', signed_zero, True) == canonical_zero,
                'signed zero was not normalized')
        escaped_key = valid.replace(b'"water_g":0', b'"wa\\u0074er_g":0', 1)
        require(self.payload('single_escaped_key', escaped_key, True) == canonical_zero,
                'valid escaped spelling changed request semantics')

        def mutate(name, section, key, value, succeeds=False):
            changed = copy.deepcopy(request)
            changed[section][key] = value
            return self.payload(name, to_bytes(changed), succeeds)

        mutate('unknown_opening_key', 'opening', 'other', 0)
        mutate('nested_container_cap', 'opening', 'extra', [[0]])
        changed = copy.deepcopy(request)
        del changed['parameters']['hydrolysis_per_min']
        self.payload('missing_parameter', to_bytes(changed), False)
        segments = request['forcing']
        require(len(segments) == 1, 'dry opening case changed')
        changed = copy.deepcopy(request)
        changed['forcing'].append({**segments[0], 'end_min': 2, 'temperature_c': 41})
        self.payload('future_forcing_preflight', to_bytes(changed), False, prior=True)
        changed['forcing'][1] = {**segments[0], 'end_min': segments[0]['end_min']}
        self.payload('duplicate_forcing_end', to_bytes(changed), False)
        changed['forcing'] = [{**segments[0], 'end_min': 0.000001}]
        changed['sample_minutes'] = []
        self.payload('duration_below_exact_cap', to_bytes(changed), False)
        changed['forcing'][0]['end_min'] = math.nextafter(0.000001, math.inf)
        self.payload('duration_above_exact_cap', to_bytes(changed), True)
        changed = copy.deepcopy(request)
        changed['forcing'] = [{**segments[0], 'end_min': i} for i in range(1, 1026)]
        self.payload('segment_cap_exclusive', to_bytes(changed), False)
        changed['forcing'].pop()
        self.payload('segment_cap_inclusive', to_bytes(changed), True)
        changed = copy.deepcopy(request)
        changed['sample_minutes'] = [i / 32768 for i in range(16385)]
        self.payload('sample_cap_exclusive', to_bytes(changed), False)
        changed['sample_minutes'].pop()
        self.payload('sample_cap_inclusive', to_bytes(changed), True)
        for name, samples in (
            ('sample_exact_duplicate', [0.1, 0.1]), ('sample_reverse', [0.3, 0.2]),
            ('sample_outside_horizon', [10001]), ('sample_boolean', [False]),
        ):
            self.payload(name, to_bytes({**request, 'sample_minutes': samples}), False)
        normalized_time = to_bytes({**request, 'sample_minutes': [0.1, 0.2]})
        normalized_time = normalized_time.replace(b'[0.1,0.2]', b'[0.1,0.100000000000000005]')
        self.payload('sample_rounded_duplicate', normalized_time, False)

    def paths(self):
        valid = (self.fixtures / 'dry_opening.json').read_bytes()
        self.payload('preexisting_regular_file', valid, False, prior=True,
                     expected_status='publication_failure')
        for kind in ('direct', 'case_alias', 'hardlink', 'output_reparse'):
            directory = self.case(kind)
            source = directory / 'input.json'
            source.write_bytes(valid)
            if kind == 'direct':
                destination = source
            elif kind == 'case_alias':
                destination = directory / 'INPUT.JSON'
                if not destination.exists() or not destination.samefile(source):
                    print('case_alias: filesystem is case-sensitive')
                    continue
            elif kind == 'hardlink':
                destination = directory / 'result.json'
                os.link(source, destination)
            else:
                destination = directory / 'result.json'
                try:
                    destination.symlink_to(source)
                except OSError as error:
                    if getattr(error, 'winerror', None) != 1314:
                        raise
                    print(f'output_reparse: file symlink unavailable ({error})')
                    continue
            self.invoke(directory, source, destination, False, 'publication_failure')
            require(destination.samefile(source), f'{kind}: input alias was replaced')
        directory = self.case('parent_reparse')
        source = directory / 'input.json'
        source.write_bytes(valid)
        target = directory / 'target'
        target.mkdir()
        alias = directory / 'alias'
        if os.name == 'nt':
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(alias), str(target)],
                           check=True, capture_output=True, timeout=15)
        else:
            alias.symlink_to(target, target_is_directory=True)
        self.invoke(directory, source, alias / 'result.json', False, 'publication_failure')
        require(not tuple(target.iterdir()), 'publication touched the redirected parent')

    def natural_failure(self):
        request = read_strict((self.fixtures / 'dry_opening.json').read_bytes())
        minimum = math.ulp(0.0)
        request['opening']['water_g'] = minimum
        first = {**request['forcing'][0], 'end_min': 1, 'phloem_solvent_g_per_min': 0}
        request['forcing'] = [first, {**first, 'end_min': 1.75, 'evaporation_g_per_min': minimum}]
        request['sample_minutes'] = []
        raw = to_bytes(request)
        first_failure = self.payload('late_numerical_failure', raw, False,
                                     expected_status='numerical_failure')
        prior_failure = self.payload('late_numerical_prior', raw, False, prior=True,
                                     expected_status='numerical_failure')
        require(first_failure == prior_failure, 'existing artifact changed solver failure diagnostic')
        checkpoint = first_failure['checkpoint']
        require(checkpoint['time_min'] == 1 and checkpoint['water_g'] == minimum,
                'late failure omitted the last valid wet checkpoint')
        require(all(amount == 0 for amount in checkpoint['cumulative'].values()),
                'late failure checkpoint contains transactions from the rejected segment')
        require([Fraction(value) for value in first_failure['bracket_min']] == [1, Fraction(7, 4)],
                'late failure did not report the rejected time bracket')

    def api(self):
        sys.path.insert(0, str(self.candidate))
        try:
            self.check_publication_and_queries()
        finally:
            sys.path.pop(0)

    def check_publication_and_queries(self):
        from research.wave4.derived_fruit.reference import request, solver
        from research.wave4.derived_fruit.reference.__main__ import main as reference_main

        source = self.fixtures / 'coupled_refill.json'
        admitted = request.load_request(source)
        trace = solver.simulate(admitted)
        intervals = [(piece.start_min, piece.end_min, piece.mode) for piece in trace.intervals]
        sparse = trace.to_dict([0, 1, 1.25, 2])
        irregular_times = [0, .23, .79, 1, 1.03, 1.25, 1.69, 1.91, 2]
        with patch.object(solver, 'simulate', side_effect=AssertionError('sampling readvanced solver')):
            irregular = trace.to_dict(irregular_times)
        altered = replace(admitted, sample_minutes=tuple(Fraction(value) for value in irregular_times))
        independently_advanced = solver.simulate(altered)
        require(intervals == [(piece.start_min, piece.end_min, piece.mode) for piece in independently_advanced.intervals],
                'sample list changed the accepted intervals')
        require(irregular == independently_advanced.to_dict(), 'new grid altered independently advanced trajectory')
        require(sparse['event_evidence'] == irregular['event_evidence'], 'sampling changed event evidence')
        for row in sparse['rows']:
            require(row in irregular['rows'], 'common output row changed across dense grids')

        dry_trace = solver.simulate(request.load_request(self.fixtures / 'dry_opening.json'))

        def too_many_queries():
            for i in range(16385):
                yield i / 32768
            raise AssertionError('custom sampler consumed an item beyond the maximum plus one')

        for candidate in ([True], ['0'], [math.nan], [math.inf], [-math.inf], [10**1000],
                          [-1], [3], [.2, .2], [.3, .2], too_many_queries()):
            try:
                dry_trace.to_dict(candidate)
            except (TypeError, ValueError):
                pass
            else:
                raise AssertionError('custom sampler accepted an invalid type, time, order or count')
        require(dry_trace.to_dict((i / 32768 for i in range(16384))) == dry_trace.to_dict(),
                'dense sample cap should be inclusive and later dry samples should be suppressed')

        repeated = solver.simulate(request.load_request(self.fixtures / 'repeated_output_time.json')).to_dict()
        tied_rows = [row for row in repeated['rows'] if row['time_min'] == 1]
        require(len(tied_rows) == 2, 'distinct semantic times did not retain both rows')
        before, knot = tied_rows
        require(before['markers'] == ['hexose_zero_contact'] and set(knot['markers']) == {'sample', 'forcing_knot'},
                'same-display rows have wrong chronology or markers')
        field = 'repeat_construction_umol_per_min'
        require(before['rates_left'][field] == 2 ** -55 and before['rates_right'][field] == 0,
                'stock-backed and donor-limited sides were merged')
        require(before['cumulative']['repeat_construction_umol'] > 0, 'tiny integrated construction was erased')
        certification = next(entry for entry in repeated['event_evidence'] if 'hexose_zero_contact' in entry['markers'])
        require(Fraction(certification['exact_time_min']) == 1 / (1 + Fraction(1, 2 ** 55)),
                'reported certified contact time differs from the exact event')

        for name in ('late_install_contender', 'staging_sync_failure'):
            directory = self.case(name)
            destination = directory / 'result.json'
            stderr = io.StringIO()
            install = request.os.link

            def create_competing_evidence(staged, output):
                require(Path(staged).read_bytes() == request.canonical_bytes(trace.to_dict()),
                        'contender fired before a complete payload was staged')
                Path(output).write_bytes(MARKER)
                install(staged, output)

            fault = (patch.object(request.os, 'link', side_effect=create_competing_evidence)
                     if name == 'late_install_contender' else
                     patch.object(request.os, 'fsync', side_effect=OSError('injected flush failure')))
            with fault, redirect_stderr(stderr):
                code = reference_main(['--input', str(source), '--output', str(destination)])
            (directory / 'stderr.txt').write_text(stderr.getvalue(), encoding='utf-8')
            require(code == 4 and read_strict(stderr.getvalue().encode())['status'] == 'publication_failure',
                    f'{name}: inaccurate publication failure diagnosis')
            if name == 'late_install_contender':
                require(destination.read_bytes() == MARKER, 'late contender bytes were overwritten')
            else:
                require(not destination.exists(), 'publication appeared despite staging failure')
            require(not tuple(directory.glob('.derived-fruit-*')), f'{name}: leaked staging file')
        print('bounded dense queries, repeated-minute chronology, and two publication fault probes passed')

    def check_result_shape(self, raw, expected_trace):
        data = read_strict(raw)
        canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':'))
        require(raw == (canonical + '\n').encode('utf-8'), 'published bytes are not canonical JSON')
        require(set(data) == {'contract', 'status', 'rows', 'event_evidence'}, 'unexpected result envelope')
        require(data['contract'] == 'derived-fruit/1' and data['status'] in expected_trace['statuses'],
                'invalid result contract or successful status')
        rates = set(expected_trace['forcing_rate_fields'] + expected_trace['transaction_rate_fields'])
        cumulative = {field.removesuffix('_per_min') for field in rates} - {'temperature_c'}
        stocks = set(expected_trace['constituent_fields'] + expected_trace['derived_fields'])
        row_keys = stocks | {'time_min', 'cumulative', 'markers', 'rates_left', 'rates_right'}
        rows = data['rows']
        require(rows and 'opening' in rows[0]['markers'], 'missing opening result row')
        require(rows[0]['rates_left'] is None and rows[-1]['rates_right'] is None, 'invalid endpoint rate sides')
        require(all(a['time_min'] <= b['time_min'] for a, b in zip(rows, rows[1:])), 'rows went backwards')
        require(data['status'] != 'completed' or rows[-1]['water_g'] > 0, 'completed result lacks wet final stock')
        require(data['status'] != 'water_depleted' or rows[-1]['water_g'] == 0, 'dry result lacks zero water')
        for row in rows:
            require(set(row) == row_keys and set(row['cumulative']) == cumulative, 'missing result channel')
            require(set(row['markers']) <= set(expected_trace['timeline_markers']), 'unknown event marker')
            require(all(row[key] >= 0 for key in stocks), 'negative stock or projection in successful trace')
            require(all(value >= 0 for key, value in row['cumulative'].items() if key != 'xylem_solvent_g'),
                    'negative directed cumulative channel in successful trace')
            for side in ('rates_left', 'rates_right'):
                require(row[side] is None or set(row[side]) == rates, 'incomplete instantaneous rates')

    def replays(self):
        index = read_strict((self.fixtures / 'index.json').read_bytes())
        contract_path = self.candidate / 'research/wave4/derived_fruit/contracts/boundary_contract.json'
        expected_trace = read_strict(contract_path.read_bytes())['trace']
        for case in index['requests']:
            request = (self.fixtures / case['file']).read_bytes()
            name = case['id']
            first = self.payload(f'{name}_a', request, True)
            second = self.payload(f'{name}_b', request, True)
            require(first == second, f'{name}: identical requests produced different bytes')
            require(first.endswith(b'\n') and not first.startswith(b'\xef\xbb\xbf'), f'{name}: wrong serialization framing')
            self.check_result_shape(first, expected_trace)
            print(f'{name} {hashlib.sha256(first).hexdigest()}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--fixtures', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    opts = parser.parse_args()
    probes = Probes(opts.candidate, opts.fixtures, opts.output)
    probes.requests()
    probes.paths()
    probes.natural_failure()
    probes.replays()
    probes.api()
    print(f'{probes.case_count} CLI cases passed')


if __name__ == '__main__':
    main()
