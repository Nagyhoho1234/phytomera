"""Read back and test the frozen W4-84 report in a disposable exact checkout."""

import argparse
from contextlib import contextmanager
from copy import deepcopy
from fractions import Fraction
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import subprocess
import sys


MODULE = 'research.wave4.derived_fruit.report'
BASE = Path('examples/research/derived_fruit')
REPORT = BASE / 'report'
STOCKS = ('sucrose_umol', 'hexose_umol', 'repeat_umol', 'water_g', 'dry_mass_g', 'fresh_mass_g', 'carbon_umol')
BUDGETS = {'carbon_umol_budget': 'Retained carbon (µmol C)', 'water_g_budget': 'Free water (g)',
           'dry_mass_g_budget': 'Modeled dry mass (g)', 'fresh_mass_g_budget': 'Total modeled fruit mass (g)'}
RESERVOIRS = ('time_min', 'oxygen_umol', 'carbon_dioxide_umol', 'total_mass_g', 'carbon_umol',
              'mass_residual_g', 'carbon_residual_umol')


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def formatted(value):
    return format(value, '.9g') if isinstance(value, float) else str(value)


class Node:
    def __init__(self, tag, attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.content = []

    def nodes(self, tag=None):
        return [item for item in self.content if isinstance(item, Node) and (tag is None or item.tag == tag)]

    def find(self, tag):
        for item in self.nodes():
            if item.tag == tag:
                yield item
            yield from item.find(tag)

    def text(self):
        return ''.join(item.text() if isinstance(item, Node) else item for item in self.content)


class Page(HTMLParser):
    void = {'meta', 'link', 'br', 'img', 'hr', 'input'}

    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.root = Node('document')
        self.stack = [self.root]
        self.feed(raw.decode('utf-8'))
        self.close()
        require(len(self.stack) == 1, 'HTML contains unclosed elements')

    def handle_data(self, data):
        self.stack[-1].content.append(data)

    def handle_starttag(self, tag, attrs):
        child = Node(tag, attrs)
        self.stack[-1].content.append(child)
        if tag not in self.void:
            self.stack.append(child)

    def handle_endtag(self, tag):
        require(self.stack[-1].tag == tag, f'unbalanced HTML element {tag}')
        self.stack.pop()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.void:
            self.handle_endtag(tag)


def tables(node):
    for table in node.find('table'):
        yield [[part.text() for part in row.nodes()] for row in table.find('tr')]


def compare_rows(observed, expected, label):
    wanted = [[formatted(x) for x in row] for row in expected]
    require(observed == wanted, f'{label}: displayed rows differ from frozen evidence')


def plot_check(svg, rows, series):
    axis = next(svg.find('path')).attrs['d']
    match = re.match(r'M([0-9]+) ([0-9]+)V([0-9]+)H([0-9]+)', axis)
    require(match is not None, 'could not identify the chart bounds')
    left, top, bottom, right = map(float, match.groups())
    width, height = right - left, bottom - top
    y_ticks = [text for text in svg.find('text') if float(text.attrs['x']) < left]
    require(len(y_ticks) == 2, 'missing vertical axis label')
    require(all(float(tick.attrs['x']) >= 9.6 * len(tick.text()) for tick in y_ticks),
            'left SVG margin is too narrow for the numeric axis label')

    actual = [[tuple(map(float, xy.split(','))) for xy in line.attrs['points'].split()]
              for line in svg.find('polyline')]
    require(len(actual) == len(series), 'unexpected number of plotted traces')
    lowest = min(row[key] for row in rows for key in series)
    highest = max(row[key] for row in rows for key in series)
    span = highest - lowest or max(abs(lowest) / 10, 1e-12)
    t0, t1 = rows[0]['time_min'], rows[-1]['time_min']
    for key, points in zip(series, actual, strict=True):
        require(len(points) == len(rows), 'plot dropped an ordered trace row')
        for row, (x, y) in zip(rows, points, strict=True):
            require(abs((x - left) / width - (row['time_min'] - t0) / (t1 - t0 or 1)) <= .00051 / width,
                    'plotted minute differs from frozen trace')
            require(abs((bottom - y) / height - (row[key] - lowest) / span) <= .00051 / height,
                    'plotted stock differs from frozen trace')
    require(len(list(svg.find('circle'))) == len(series) * len(rows), 'missing chart point marker')


def inspect_html(checkout, raw):
    parsed = Page(raw).root
    sections = {x.attrs['id']: x for x in parsed.find('section')}
    require(set(sections) == {'scope', 'trajectories', 'balances', 'numerics', 'reference-failures',
                              'native-parity', 'native-failures', 'evidence-custody'}, 'wrong report sections')
    ids = {x.attrs['id'] for x in sections.values()}
    links = [x.attrs['href'] for x in parsed.find('a')]
    for link in links:
        if link.startswith('#'):
            require(link[1:] in ids, f'broken report anchor {link}')
        else:
            target = (checkout / REPORT / link).resolve(strict=True)
            require(target.is_relative_to(checkout), f'link escapes checkout: {link}')
    require(not list(parsed.find('script')), 'report unexpectedly includes executable page scripts')

    reference = checkout / BASE / 'reference_evidence'
    native = checkout / BASE / 'native_evidence'
    traces, checks = load(reference / 'trajectories.json'), load(reference / 'verification.json')
    detail = sections['trajectories'].nodes('details')
    expected_cases = checks['cases']
    charts = table_count = 0
    require(len(detail) == len(expected_cases) == 18, 'incomplete trajectory coverage')
    for block, (name, checked) in zip(detail, expected_cases.items(), strict=True):
        require(block.nodes('summary')[0].text() == name, f'wrong fixture heading {name}')
        rows = traces[name]['rows']
        stocks, cumulative, donor = list(tables(block))
        compare_rows(stocks[1:], ((index, row['time_min'], ', '.join(row['markers']),
                                    *(row[key] for key in STOCKS)) for index, row in enumerate(rows, 1)), name)
        names = tuple(rows[-1]['cumulative'])
        require(cumulative[0][2:] == list(names), 'wrong transfer channel order')
        compare_rows(cumulative[1:], ((index, row['time_min'], *(row['cumulative'][k] for k in names))
                                      for index, row in enumerate(rows, 1)), name + ' transfers')
        compare_rows(donor[1:], checked['accepted_modes'], name + ' donor modes')
        table_count += 3
        figures = list(block.find('svg'))
        require(len(figures) == (2 if len(rows) > 1 else 0), 'unexpected figure count')
        for svg, channels in zip(figures, (STOCKS[:3], (STOCKS[3],))):
            plot_check(svg, rows, channels)
        charts += len(figures)

    def budget_rows(cases):
        keys = ('actual', 'expected', 'absolute_error', 'limit', 'fraction_of_limit')
        return [(name, label, *(case['metrics'][basis][key] for key in keys))
                for name, case in cases.items() for basis, label in BUDGETS.items() if basis in case['metrics']]

    def reservoir_rows(reservoir):
        return ([row[key] for key in RESERVOIRS] for row in reservoir)

    balances, gas = list(tables(sections['balances']))
    compare_rows(balances[1:], budget_rows(expected_cases), 'reference budgets')
    compare_rows(gas[1:], reservoir_rows(traces['sealed_oxidation_enlarged_boundary']), 'reference gas')
    table_count += 2
    numerical = list(tables(sections['numerics']))
    require(len(numerical) == 6, 'missing numerical review table')
    worst = lambda metrics: max(value['fraction_of_limit'] for value in metrics.values())
    compare_rows(numerical[0][1:], ((name, case['rows_checked'], case['checked_windows'], case['panels'],
                                    worst(case['oracle_precision_ladder']['40_vs_80_digits']),
                                    worst(case['oracle_precision_ladder']['120_vs_80_digits']))
                                   for name, case in expected_cases.items()), 'reference precision')
    compare_rows(numerical[1][1:], ((name, len(run['samples_requested']), run['shared_rows_identical'],
                                    run['audited_windows'], 'Yes', 'Yes')
                                   for name, runs in checks['sampling_grid_independence'].items()
                                   for run in runs), 'reference sampling')
    compare_rows(numerical[2][1:], ((name, run['subintervals_per_span'], run['checked_checkpoints'],
                                    run['checked_windows'], run['quadrature_panels'], worst(run['maximum_errors']))
                                   for name, runs in checks['forcing_subsegmentation'].items()
                                   for run in runs), 'reference subdivision')
    compare_rows(numerical[3][1:], ((case['factor'], case['rows_checked'], case['checked_windows'],
                                    worst(case['maximum_errors']))
                                   for case in checks['dimensions']['uniform_amount_and_flux_scaling']), 'scaling')
    compare_rows(numerical[4][1:], ((name, channel, value) for name, case in expected_cases.items()
                                   for channel, value in case['max_local_gauss_disagreement'].items()), 'quadrature')
    compare_rows(numerical[5][1:], [('Radau', 7.0081e-8, 6.7446e-10, 4.0893e-12),
                                  ('BDF', 2.5066e-6, 6.1643e-8, 1.4037e-9)], 'pinned independent stiffness results')
    rejected, exits, custody = list(tables(sections['reference-failures']))
    compare_rows(rejected[1:], ((item['case'], item['status'], item['error'])
                                for item in checks['invalid_requests']), 'reference failures')
    audit = checks['artifact_custody']
    compare_rows(exits[1:], [('Invalid request', audit['validation_failure_exit']),
                             ('Late numerical failure', audit['late_numerical_failure_exit']),
                             ('Unavailable publication destination', audit['publication_failure_exit'])], 'reference exits')
    compare_rows(custody[1:], [('Same-runtime replay SHA-256', audit['same_runtime_replay_sha256']),
                                ('Prior artifact bytes preserved', audit['prior_artifact_bytes_preserved']),
                                ('No partial outputs', audit['no_partial_outputs'])], 'reference custody')
    table_count += len(numerical) + 3
    native_traces, audit = load(native / 'trajectories.json'), load(native / 'verification.json')
    native_tables = list(tables(sections['native-parity']))
    require(len(native_tables) == 10, 'missing native parity tables')
    for index, (build, audited) in enumerate(audit['builds'].items()):
        trajectory, balance, reservoir = native_tables[index * 3:index * 3 + 3]
        expected = []
        for name, case in audited['cases'].items():
            trace = native_traces[build][name]
            expected.append((name, trace['status'], trace['rows'][-1]['time_min'], case['rows_checked'],
                             case['events_checked'], case['checked_windows'],
                             max(m['fraction_of_limit'] for m in case['metrics'].values()),
                             max(m['fraction_of_limit'] for m in case['python_reference_metrics'].values())))
        compare_rows(trajectory[1:], expected, build + ' trajectories')
        compare_rows(balance[1:], budget_rows(audited['cases']), build + ' budgets')
        compare_rows(reservoir[1:], reservoir_rows(native_traces[build]['sealed_oxidation_enlarged_boundary']),
                     build + ' gas')
    cross = ((' and '.join(item['builds']), item['comparisons'], item['rows_checked'],
              sum(case['identical_parsed_rows'] for case in item['cases'].values()),
              max(metric['fraction_of_limit'] for case in item['cases'].values()
                  for metric in case['maximum_errors'].values())) for item in audit['compiler_parity'])
    compare_rows(native_tables[-1][1:], cross, 'cross-build parity')
    table_count += len(native_tables)
    failure_json = [json.loads(node.text()) for node in sections['native-failures'].find('pre')]
    require(len(failure_json) == 6, 'incomplete native failure details')
    for index, audited in enumerate(audit['builds'].values()):
        require(failure_json[2 * index:2 * index + 2] == [audited['invalid_requests'], audited['artifact_custody']],
                'displayed failure record differs from native evidence')
        checkpoint = audited['artifact_custody']['late_numerical_failure']
        require(checkpoint['checkpoint']['time_min'] == 1 and
                list(map(Fraction, checkpoint['bracket_min'])) == [1, Fraction(7, 4)], 'wrong failure checkpoint')
    print(f'{table_count} evidence tables, {charts} plots, {len(links)} local links verified')


@contextmanager
def altered(path, payload):
    previous = path.read_bytes()
    path.write_bytes(payload)
    try:
        yield
    finally:
        path.write_bytes(previous)


def invoke(checkout, *args, succeeds=True, message=None):
    command = [sys.executable, '-E', '-s', '-B', '-X', 'utf8', '-m', MODULE, *map(str, args)]
    result = subprocess.run(command, cwd=checkout, capture_output=True, timeout=90, check=False)
    require(result.returncode == (0 if succeeds else 2), f'{args}: {result.stderr.decode(errors="replace")}')
    if message:
        require(message.encode() in result.stderr, f'{args}: unexpected diagnostic: {result.stderr!r}')
    return result


def restrictive_console(checkout, scratch, frozen):
    require(any(ord(ch) > 127 for ch in str(checkout)), 'console probe requires a physical Unicode checkout path')
    for kind in ('windows-default', 'strict-ascii'):
        environment = os.environ.copy()
        flags = ['-s', '-B', '-X', 'utf8=0']
        if kind == 'windows-default':
            flags.append('-E')
        else:
            environment['PYTHONIOENCODING'] = 'ascii:strict'
        python = [sys.executable, *flags]
        codec = subprocess.check_output(python + ['-c', 'import sys; print(sys.stdout.encoding)'],
                                        cwd=checkout, env=environment).decode('ascii').strip()
        require(codec.lower().replace('-', '') != 'utf8', f'{kind} did not exercise a restrictive stream')
        name = scratch / f'{kind}-őrzött-果実.html'

        def run(*args):
            return subprocess.run(python + ['-m', MODULE, *map(str, args)], cwd=checkout,
                                  env=environment, capture_output=True, timeout=90, check=False)

        checked = run('--check')
        require(checked.returncode == 0 and checked.stdout.startswith(b'Verified ') and not checked.stderr,
                f'{kind}: default-console check failed: {checked.stderr!r}')
        published = run('--output', name)
        require(published.returncode == 0 and published.stdout.startswith(b'Published ') and not published.stderr,
                f'{kind}: default-console publication failed: {published.stderr!r}')
        require(name.read_bytes() == frozen, f'{kind}: publication differs from exact HTML')
        ready = run('--output', name)
        require(ready.returncode == 2 and b'Destination already exists' in ready.stderr and not ready.stdout,
                f'{kind}: publication diagnostic failed: {ready.stderr!r}')
        require(name.read_bytes() == frozen, f'{kind}: refusal changed the published report')
        for stream in (checked.stdout, published.stdout, ready.stderr):
            stream.decode(codec, errors='strict')
            require(b'\\u0151' in stream, f'{kind}: expected an escaped Unicode path on restrictive console')
        print(f'{kind} ({codec}) check, publication and refusal passed at the physical Unicode path')

def publication(checkout, scratch):
    canonical = checkout / REPORT / 'index.html'
    manifest_path = checkout / REPORT / 'manifest.json'
    outputs_path = checkout / REPORT / 'outputs.json'
    frozen = canonical.read_bytes()
    expected_hash = sha(frozen)
    invoke(checkout, '--check')
    fresh = scratch / 'fresh.html'
    invoke(checkout, '--output', fresh)
    require(fresh.read_bytes() == frozen and canonical.read_bytes() == frozen, 'replay or check changed the frozen bytes')
    marker = b'preserved engineering evidence\r\n'
    occupied = scratch / 'occupied.html'
    occupied.write_bytes(marker)
    invoke(checkout, '--output', occupied, succeeds=False, message='Destination already exists')
    alias = scratch / 'hardlink.html'
    os.link(canonical, alias)
    invoke(checkout, '--output', alias, succeeds=False, message='Destination already exists')
    require(alias.samefile(canonical), 'publication replaced hardlink alias')

    test_destination = scratch / 'must-stay-absent.html'
    manifest = load(manifest_path)
    bad_gate = deepcopy(manifest)
    bad_gate['native_gate'] = 'held'
    wrong_source = deepcopy(manifest)
    wrong_source['pins']['native_source']['revision'] = '50f568bc6795fa29489e810d3c3803390638a695'
    for name, mutated, diagnostic in (
        ('gate', json.dumps(bad_gate).encode(), 'reviewed native gate'),
        ('wrong native source', json.dumps(wrong_source).encode(), 'Evidence bytes differ'),
        ('duplicate escaped key', manifest_path.read_bytes().replace(b'{', b'{"\\u0073chema":null,', 1),
         'Duplicate evidence key'),
    ):
        with altered(manifest_path, mutated):
            invoke(checkout, '--output', test_destination, succeeds=False, message=diagnostic)
            require(not test_destination.exists(), f'{name} published a report')
    native_data = checkout / BASE / 'native_evidence' / 'verification.json'
    raw = native_data.read_bytes()
    changed = raw.replace(b'"cli_processes": 83', b'"cli_processes": 82', 1)
    require(changed != raw and len(changed) == len(raw), 'native perturbation did not alter a same-size payload')
    with altered(native_data, changed):
        invoke(checkout, '--output', occupied, succeeds=False, message='Evidence bytes differ')
    with altered(outputs_path, outputs_path.read_bytes().replace(expected_hash.encode(), b'0' * 64)):
        invoke(checkout, '--check', succeeds=False)
    corrupt = frozen.replace(b'Derived fruit', b'Changed fruit', 1)
    require(corrupt != frozen and len(corrupt) == len(frozen), 'HTML perturbation failed')
    with altered(canonical, corrupt):
        invoke(checkout, '--check', succeeds=False, message='Report differs from reproducible bytes')
        require(canonical.read_bytes() == corrupt, 'read-only check attempted to repair the report')
    require(occupied.read_bytes() == marker and canonical.read_bytes() == frozen, 'failure changed preserved evidence')

    real = scratch / 'junction-target'
    real.mkdir()
    junction = scratch / 'junction'
    if os.name == 'nt':
        subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(junction), str(real)],
                       check=True, capture_output=True, timeout=15)
    else:
        junction.symlink_to(real, target_is_directory=True)
    invoke(checkout, '--output', junction / 'result.html', succeeds=False, message='reparse point')
    invoke(checkout, '--output', junction / '..' / 'result.html', succeeds=False, message='parent traversal')
    require(not tuple(real.iterdir()) and not (scratch / 'result.html').exists(), 'publication escaped into aliased parent')
    require(not tuple(scratch.glob('.derived-fruit-report-*')), 'staged report leaked after a failure')
    invoke(checkout, '--check')
    print(f'Frozen HTML and fresh replay matched {expected_hash}; mutation and publication refusals preserved evidence')
    return frozen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path, help='disposable checkout of the exact publication')
    parser.add_argument('scratch', type=Path, help='new private probe output directory')
    parser.add_argument('--console-replay', action='store_true', help='also test restrictive consoles at a Unicode root')
    options = parser.parse_args()
    checkout, scratch = options.checkout.resolve(strict=True), options.scratch.resolve()
    before = subprocess.check_output(['git', 'status', '--porcelain'], cwd=checkout)
    require(not before, 'begin with a clean disposable checkout')
    scratch.mkdir(exist_ok=False)
    frozen = publication(checkout, scratch)
    inspect_html(checkout, frozen)
    if options.console_replay:
        restrictive_console(checkout, scratch, frozen)
    require(subprocess.check_output(['git', 'status', '--porcelain'], cwd=checkout) == before,
            'probe checkout has changes after the review')


if __name__ == '__main__':
    main()
