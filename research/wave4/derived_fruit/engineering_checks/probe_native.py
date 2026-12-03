"""Independent engineering probes for an exact cropsim derived-fruit binary."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time

from probe_reference import MARKER, MAX_BYTES, Probes, read_strict, require, to_bytes


EXIT_CODES = {'invalid_request': 2, 'numerical_failure': 3, 'publication_failure': 4}


class NativeProbes(Probes):
    def __init__(self, candidate, fixtures, output, binary):
        super().__init__(candidate, fixtures, output)
        self.binary = binary.resolve(strict=True)

    def command(self, *args):
        return [str(self.binary), 'derived-fruit', *map(str, args)]

    def invoke(self, directory, source, destination, succeeds, expected_status='invalid_request'):
        before = source.read_bytes()
        started = time.monotonic()
        call = subprocess.run(self.command('--input', source, '--output', destination),
                              cwd=self.candidate, capture_output=True, timeout=60, check=False)
        self.case_count += 1
        (directory / 'stdout.txt').write_bytes(call.stdout)
        (directory / 'stderr.txt').write_bytes(call.stderr)
        if directory.name.startswith('all_request_caps'):
            print(f'{directory.name}: {time.monotonic() - started:.3f}s')
        require(source.read_bytes() == before, f'{directory.name}: input bytes changed')
        require(not tuple(directory.glob('.derived-fruit-*')), f'{directory.name}: staging file leaked')
        if succeeds:
            require(call.returncode == 0 and not call.stderr,
                    f'{directory.name}: exit {call.returncode}: {call.stderr.decode(errors="replace")}')
            return destination.read_bytes()
        return self.diagnostic(call.returncode, call.stderr, expected_status, directory.name)

    @staticmethod
    def diagnostic(code, stderr, status, label):
        require(code == EXIT_CODES[status],
                f'{label}: expected {status}, got {code}: {stderr.decode(errors="replace")}')
        value = read_strict(stderr)
        require(value['status'] == status and isinstance(value['message'], str) and value['message'],
                f'{label}: incomplete or incorrect structured diagnostic')
        return value

    def version(self):
        expected = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=self.candidate, text=True).strip()
        call = subprocess.run([str(self.binary), 'version', '--json'], cwd=self.candidate,
                              capture_output=True, timeout=15, check=False)
        self.case_count += 1
        require(call.returncode == 0 and not call.stderr, 'could not read exact native build information')
        info = read_strict(call.stdout)
        marker = re.search(r'(?:^|-g)([0-9a-f]{12,40})$', info['git_hash'])
        require(marker and expected.startswith(marker.group(1)) and not info['git_dirty'],
                f'binary provenance differs from candidate {expected}: {info}')
        require(info['abi'] == '0.1', f'unexpected native ABI version: {info}')
        (self.output / 'native-version.json').write_bytes(call.stdout)
        print(f"source {expected}, {info['compiler']}, {info['build_type']}, ABI {info['abi']}")

    def usage(self):
        for args in ((), ('--unexpected-option',)):
            call = subprocess.run(self.command(*args), cwd=self.candidate, capture_output=True,
                                  timeout=15, check=False)
            self.case_count += 1
            require(call.returncode == 1 and call.stderr, 'CLI misuse must exit 1 with a diagnostic')
        help_run = subprocess.run(self.command('--help'), cwd=self.candidate, capture_output=True,
                                  timeout=15, check=False)
        self.case_count += 1
        require(help_run.returncode == 0 and b'--input' in help_run.stdout and b'--output' in help_run.stdout,
                'native help does not expose both required options')

    def extra_input_cases(self):
        raw = (self.fixtures / 'dry_opening.json').read_bytes()
        self.payload('utf8_inside_string', raw.replace(b'water_g', b'wat\xffr_g', 1), False)
        self.payload('unpaired_utf16_escape', raw.replace(b'water_g', b'wat\\ud800r_g', 1), False)
        self.payload('json_nul_suffix', raw + b'\x00', False)
        self.payload('contract_wrong_type', raw.replace(b'"derived-fruit/1"', b'1', 1), False)
        escaped_contract = self.payload('contract_escaped_solidus',
                                        raw.replace(b'derived-fruit/1', b'derived-fruit\\u002f1', 1), True)
        request = read_strict(raw)
        request['opening']['water_g'] = math.ulp(0.0)
        request['forcing'][0].update(end_min=1, phloem_solvent_g_per_min=16,
                                     xylem_solvent_g_per_min=math.ulp(0.0), evaporation_g_per_min=16)
        request['sample_minutes'] = []
        successful = read_strict(self.payload('solvent_cancellation_subnormal', to_bytes(request), True))
        require(successful['status'] == 'completed' and successful['rows'][-1]['water_g'] == 2 * math.ulp(0.0),
                'signed solvent cancellation erased the positive retained-water increment')
        require(successful['rows'][-1]['cumulative']['xylem_solvent_g'] == math.ulp(0.0),
                'a representable nonzero boundary transfer was erased')

        directory = self.case('unicode_paths')
        source = directory / 'árvíz_果実.json'
        destination = directory / 'eredmény_果実.json'
        source.write_bytes(raw)
        require(self.invoke(directory, source, destination, True) == escaped_contract,
                'escaped discriminator changed the deterministic accepted result')

    def extra_path_cases(self):
        raw = (self.fixtures / 'dry_opening.json').read_bytes()
        for name in ('missing_output_parent', 'existing_output_directory'):
            directory = self.case(name)
            source = directory / 'input.json'
            source.write_bytes(raw)
            destination = directory if name == 'existing_output_directory' else directory / 'missing' / 'result.json'
            self.invoke(directory, source, destination, False, 'publication_failure')
            require(not (directory / 'missing').exists(), 'publication created a rejected parent directory')

        directory = self.case('reparse_before_dotdot')
        source = directory / 'input.json'
        source.write_bytes(raw)
        target = directory / 'target'
        target.mkdir()
        alias = directory / 'alias'
        if os.name == 'nt':
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(alias), str(target)],
                           check=True, capture_output=True, timeout=15)
        else:
            alias.symlink_to(target, target_is_directory=True)
        self.invoke(directory, source, alias / '..' / 'result.json', False, 'publication_failure')
        require(not tuple(target.iterdir()) and not (directory / 'result.json').exists(),
                'lexer dropped evidence of a reparse ancestor before publishing')

    def frozen_failure_case(self):
        index = read_strict((self.fixtures / 'index.json').read_bytes())
        frozen = (self.fixtures / index['required_numerical_failure']).read_bytes()
        failure = self.payload('frozen_late_unrepresentable_water', frozen, False, prior=True,
                               expected_status='numerical_failure')
        require(failure['checkpoint']['time_min'] == 1 and failure['checkpoint']['water_g'] == math.ulp(0.0),
                'frozen active-state failure did not preserve the accepted checkpoint')
        require(all(amount == 0 for amount in failure['checkpoint']['cumulative'].values()),
                'frozen failure included transactions from the rejected segment')

    def combined_resource_caps(self):
        request = read_strict((self.fixtures / 'dry_opening.json').read_bytes())
        segment = request['forcing'][0]
        request['forcing'] = [{**segment, 'end_min': end} for end in range(1, 1025)]
        request['sample_minutes'] = [i / 32 for i in range(16384)]

        def at_byte_cap():
            raw = to_bytes(request)
            return raw.ljust(MAX_BYTES, b' ')

        valid = read_strict(self.payload('all_request_caps', at_byte_cap(), True))
        require(valid['status'] == 'water_depleted' and len(valid['rows']) == 1,
                'bounded large request changed dry-opening semantics')
        request['forcing'][-1]['temperature_c'] = 41
        self.payload('all_request_caps_bad_last_segment', at_byte_cap(), False)
        request['forcing'][-1]['temperature_c'] = 20
        request['sample_minutes'][-1] = math.nextafter(1024, math.inf)
        self.payload('all_request_caps_bad_last_sample', at_byte_cap(), False)

    def check_result_shape(self, raw, expected_trace):
        # JSON spelling can differ from CPython while the native bytes replay exactly.
        value = read_strict(raw)
        canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':'))
        super().check_result_shape((canonical + '\n').encode('utf-8'), expected_trace)
        for evidence in value['event_evidence']:
            fields = {'time_min', 'markers', 'bracket_min'}
            require(set(evidence) in (fields, fields | {'exact_time_min'}),
                    'event evidence does not match the frozen result schema')

    def dense_queries(self):
        request = read_strict((self.fixtures / 'coupled_refill.json').read_bytes())
        sparse_times = [0, 1, 1.25, 2]
        sparse = read_strict(self.payload('coupled_sparse', to_bytes({**request, 'sample_minutes': sparse_times}), True))
        irregular_times = [0, .23, .79, 1, 1.03, 1.25, 1.69, 1.91, 2]
        irregular = read_strict(self.payload('coupled_irregular',
                                             to_bytes({**request, 'sample_minutes': irregular_times}), True))
        require(sparse['event_evidence'] == irregular['event_evidence'], 'sampling changed event evidence')
        require(sparse['status'] == irregular['status'] and all(row in irregular['rows'] for row in sparse['rows']),
                'shared output row or terminal status changed with output grid')

        raw = (self.fixtures / 'repeated_output_time.json').read_bytes()
        repeated = read_strict(self.payload('repeated_time_semantics', raw, True))
        rows = [row for row in repeated['rows'] if row['time_min'] == 1]
        require(len(rows) == 2, 'distinct semantic times did not retain both rows')
        first, second = rows
        require(first['markers'] == ['hexose_zero_contact'], 'wrong first marker at displayed minute 1')
        require(set(second['markers']) == {'sample', 'forcing_knot'}, 'wrong second markers at displayed minute 1')
        field = 'repeat_construction_umol_per_min'
        require(first['rates_left'][field] == 2 ** -55 and first['rates_right'][field] == 0,
                'incoming and outgoing donor rates were conflated')
        require(first['cumulative']['repeat_construction_umol'] > 0, 'tiny integrated construction was erased')
        evidence = next(item for item in repeated['event_evidence'] if 'hexose_zero_contact' in item['markers'])
        require(evidence['exact_time_min'] == f'{2 ** 55}/{2 ** 55 + 1}', 'incorrect exact event time certificate')

    def staged_contender(self):
        request = read_strict((self.fixtures / 'dry_opening.json').read_bytes())
        request['opening']['water_g'] = 1
        request['forcing'][0]['phloem_solvent_g_per_min'] = 0
        request['sample_minutes'] = [i / 8192 for i in range(16384)]
        payload = to_bytes(request)
        for attempt in range(1, 4):
            directory = self.case(f'staged_contender_{attempt}')
            source, destination = directory / 'request.json', directory / 'result.json'
            source.write_bytes(payload)
            process = subprocess.Popen(self.command('--input', source, '--output', destination),
                                       cwd=self.candidate, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            made_contender = False
            try:
                deadline = time.monotonic() + 60
                while process.poll() is None and time.monotonic() < deadline:
                    staged_seen = any(directory.glob('.derived-fruit-*'))
                    if staged_seen:
                        try:
                            with destination.open('xb') as stream:
                                stream.write(MARKER)
                            made_contender = True
                        except FileExistsError:
                            pass
                        break
                    time.sleep(.001)
                stdout, stderr = process.communicate(timeout=max(1, deadline - time.monotonic()))
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate()
            self.case_count += 1
            (directory / 'stdout.txt').write_bytes(stdout)
            (directory / 'stderr.txt').write_bytes(stderr)
            require(source.read_bytes() == payload, 'publication race modified the request')
            require(set(directory.iterdir()) == {source, destination, directory / 'stdout.txt', directory / 'stderr.txt'},
                    'contended publication leaked a stage file or lost the destination')
            if made_contender:
                self.diagnostic(process.returncode, stderr, 'publication_failure', directory.name)
                require(destination.read_bytes() == MARKER, 'native install overwrote a real late contender')
                return
            require(process.returncode == 0, 'candidate failed without a competing result')
        raise AssertionError('could not observe staging soon enough to place a real competing result')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True, help='candidate source checkout containing contracts')
    parser.add_argument('--fixtures', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='new probe evidence directory')
    parser.add_argument('--binary', type=Path, required=True)
    opts = parser.parse_args()
    native = NativeProbes(opts.candidate, opts.fixtures, opts.output, opts.binary)
    print(f'cropsim SHA-256 {hashlib.sha256(native.binary.read_bytes()).hexdigest()}')
    native.version()
    native.usage()
    native.requests()
    native.paths()
    native.extra_path_cases()
    native.natural_failure()
    native.frozen_failure_case()
    native.extra_input_cases()
    native.combined_resource_caps()
    native.replays()
    native.dense_queries()
    native.staged_contender()
    print(f'{native.case_count} native CLI invocations passed')


if __name__ == '__main__':
    main()
