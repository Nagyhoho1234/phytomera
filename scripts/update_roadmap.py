"""Render the single-plant roadmap from repository status data."""

import argparse
from datetime import datetime
from html import escape
import json
from pathlib import Path
import sys
from urllib.parse import quote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
STATES = {
    'accepted': ('Accepted', 'Reviewed and accepted for the stated scope.'),
    'integration': ('In integration', 'Components have evidence and the combined gate is open.'),
    'active': ('In progress', 'Implementation or verification is underway.'),
    'candidate': ('Candidate', 'Reviewed or tested in isolation, awaiting integration.'),
    'planned': ('Planned', 'Sequenced work with prerequisite gates.'),
    'held': ('Held', 'A named prerequisite or evidence decision is unresolved.'),
}

CSS = """
:root{color-scheme:light;--ink:#172825;--muted:#415853;--paper:#f5f6ef;--surface:#fff;--line:#cbd6cb;--leaf:#143d34;--light:#daf1a7;--focus:#2c6e4a;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;font-size:16px;line-height:1.55}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:1rem}body{margin:0;color:var(--ink);background:var(--paper)}
a{color:#175b45;text-underline-offset:.2em;overflow-wrap:anywhere}a:hover{color:#0a3b2a}a:focus-visible,summary:focus-visible{outline:2px solid var(--focus);outline-offset:4px}.skip{position:absolute;left:1rem;top:1rem;transform:translateY(-200%);background:var(--surface);padding:.5rem .85rem;z-index:2}.skip:focus{transform:none}
.shell{width:min(77rem,calc(100% - 3rem));margin-inline:auto}.hero{background:#112e29;color:#f8faf2;padding:3rem 0 2.5rem;border-bottom:5px solid #99b968}.hero-layout{display:grid;grid-template-columns:1.25fr 1fr;gap:clamp(1.35rem,4vw,4rem);align-items:end}.hero h1{font-size:clamp(2.4rem,5.6vw,4.7rem);font-weight:760;line-height:1.01;margin:.35rem 0 1rem;letter-spacing:-.05em;max-width:16ch}.hero .description{max-width:62ch;color:#e0e9e2;font-size:1.13rem;margin:0 0 1.15rem}.updated{color:#c1d5ca;font-size:.88rem;margin:0}.hero-status{border:1px solid #658777;border-radius:.9rem;padding:1.3rem 1.4rem;background:#1a3b33}.hero-status h2{color:#fff;font-size:1.48rem;margin:.5rem 0 .35rem;line-height:1.2}.hero-status p{color:#e1eae3;margin:.35rem 0 .9rem}.hero-status h3{font-size:.92rem;color:var(--light);margin:0}.hero-status ul{color:#edf4e9;margin:.3rem 0 0;padding-left:1.1rem}.hero-status li+li{margin-top:.25rem}
.jump{background:#fff;border-bottom:1px solid var(--line)}.jump .shell{display:flex;flex-wrap:wrap;gap:.45rem 1.35rem;padding-block:.84rem}.jump a{font-weight:630;font-size:.89rem}.section{padding:2.6rem 0;border-bottom:1px solid var(--line)}.section h2{margin:0 0 1rem;font-size:clamp(1.65rem,3vw,2.4rem);line-height:1.17;letter-spacing:-.035em}.section h3{margin:0;font-size:1.18rem;line-height:1.24;letter-spacing:-.018em}.section h4{margin:1rem 0 .32rem;font-size:.88rem}.section p{margin:.5rem 0 .7rem}.section ul{margin:.4rem 0 0;padding-left:1.16rem}.section li+li{margin-top:.34rem}.section .intro{color:var(--muted);max-width:75ch;margin:-.2rem 0 1.15rem}
.status{display:inline-block;font-size:.74rem;line-height:1.2;font-weight:720;letter-spacing:.015em;text-transform:uppercase;border-radius:.25rem;padding:.27rem .5rem;white-space:nowrap}.accepted{color:#114c33;background:#daf2dd}.integration{color:#694000;background:#ffeac4}.active{color:#234960;background:#deedf5}.candidate{color:#45347d;background:#ece5fb}.planned{color:#42544f;background:#e8eeea}.held{color:#74394a;background:#f6e5eb}
.legend{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.5rem 1.8rem;margin:0}.legend div{padding:.45rem 0}.legend dd{margin:.35rem 0 0;font-size:.88rem;color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem}.card{background:var(--surface);border:1px solid var(--line);border-radius:.7rem;padding:1.15rem 1.25rem;min-width:0}.card.highlight{border-top:4px solid #9a5f14;padding-top:calc(1.15rem - 3px)}.card-heading{display:flex;flex-wrap:wrap;align-items:flex-start;justify-content:space-between;gap:.55rem .8rem}.card-heading h3{flex:1 1 11rem}.card .meta,.card small{color:var(--muted);font-size:.86rem}.id{color:#326052;font-weight:730;font-size:.78rem;letter-spacing:.065em;text-transform:uppercase;display:block;margin-bottom:.3rem}.deps{display:flex;gap:.4rem .65rem;flex-wrap:wrap;margin:.6rem 0;font-size:.86rem}.deps a{font-weight:650}.evidence{border-left:3px solid #bbd0c2;margin:.75rem 0 0;padding:.1rem 0 .1rem .75rem}.evidence p{font-size:.91rem;margin:.22rem 0}.evidence p:first-child{font-weight:675}.links{display:flex;gap:.35rem .85rem;flex-wrap:wrap;list-style:none;padding:0!important;margin:.55rem 0 0!important;font-size:.87rem}.links li{margin:0!important}.links a::after{content:' ↗';font-size:.83em}
.split{display:grid;grid-template-columns:1.1fr 1fr;gap:1.1rem 2rem}.holds{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.8rem;margin:1rem 0}.hold{border-left:3px solid #a95f72;padding:.55rem .75rem;background:#fbf4f4;border-radius:.15rem}.hold h3{font-size:1.02rem}.hold p{font-size:.91rem}.timeline{list-style:none;padding:0!important;margin:0!important}.timeline li{display:grid;grid-template-columns:8.5rem 1fr;gap:.7rem 1rem;padding:1rem 0;margin:0!important;border-top:1px solid var(--line)}.timeline time{color:var(--muted);font-size:.84rem;font-weight:630}.timeline h3{font-size:1.04rem}.timeline p{margin:.33rem 0}.footer{padding:1rem 0 2rem;color:var(--muted);font-size:.88rem}.footer p{margin:.5rem 0}
@media(max-width:54rem){.hero-layout,.split{grid-template-columns:1fr}.hero-layout{align-items:start}.hero h1{max-width:20ch}.hero-status{max-width:45rem}}
@media(max-width:39rem){.shell{width:calc(100% - 1.6rem)}.hero{padding:1.8rem 0}.grid,.holds{grid-template-columns:1fr}.legend{grid-template-columns:repeat(2,minmax(0,1fr));gap:.35rem .85rem}.timeline li{grid-template-columns:1fr;gap:.25rem}.section{padding:1.8rem 0}.card,.hero-status{padding:1rem}.hero h1{max-width:none}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
@media print{body{background:#fff;font-size:10pt}.shell{width:auto}.hero,.hero-status{background:#fff;color:#111;padding:0 0 .5rem;border-color:#aaa}.hero p,.hero h1,.hero-status h2,.hero-status h3,.hero-status ul{color:#111}.hero h1{font-size:26pt;max-width:none}.hero-layout,.grid,.split,.holds{display:block}.jump,.skip{display:none}.section{padding:.85rem 0}.card,.hold,.timeline li{break-inside:avoid;margin-bottom:.55rem;border-color:#aaa}.section h2,.section h3{break-after:avoid}.status{border:1px solid #a1a1a1;color:#111;background:#fff}.hero-status{border:none}.legend{grid-template-columns:repeat(3,minmax(0,1fr))}}
"""


def h(text):
    return escape(str(text), quote=True)


def badge(state):
    label, _ = STATES[state]
    return f'<span class="status {state}">{h(label)}</span>'


def safe_href(value):
    parts = urlsplit(value)
    if not value or any(char.isspace() or ord(char) < 32 or char == '\\' for char in value):
        raise ValueError(f'Use a relative URL or encoded local file URL: {value!r}')
    if value.startswith('//') or parts.netloc or parts.scheme not in ('', 'file') or (parts.scheme == 'file' and (not value.startswith('file:///') or parts.path.startswith('//'))):
        raise ValueError(f'Only repository-relative links and local file URLs are supported: {value!r}')
    return h(value)


def links(items):
    if not items:
        return ''
    rows = ''.join(f'<li><a href="{safe_href(item["href"])}">{h(item["label"])}</a></li>' for item in items)
    return f'<ul class="links">{rows}</ul>'


def bullets(items):
    return '<ul>' + ''.join(f'<li>{h(item)}</li>' for item in items) + '</ul>' if items else ''


def headed_list(heading, items):
    return f'<h4>{heading}</h4>{bullets(items)}' if items else ''


def cross_links(ids, package_ids):
    rows = []
    for package in ids:
        if package not in package_ids:
            raise ValueError(f'Unknown work package: {package}')
        rows.append(f'<a href="#{h(package)}">{h(package)}</a>')
    return ' '.join(rows)


def evidence(entry):
    revision = h(entry['revision'])
    return (f'<div class="evidence"><p>{h(entry["label"])}</p>'
            f'<p class="meta">{revision}</p><p>{h(entry["result"])}</p>{links(entry.get("links", []))}</div>')


def subtask_section(rows, wave_labels, page_ids):
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError('subtasks must be an array of objects')
    if not rows:
        return ''

    subtask_ids = set()
    for row in rows:
        row_id = row['id']
        if not isinstance(row_id, str) or not row_id or any(char.isspace() for char in row_id):
            raise ValueError(f'Invalid subtask ID: {row_id!r}')
        if row_id in subtask_ids or row_id in page_ids:
            raise ValueError(f'Duplicate roadmap ID: {row_id}')
        subtask_ids.add(row_id)

    cards = []
    dependency_ids = page_ids | subtask_ids
    for row in rows:
        row_id = row['id']
        wave = row['wave']
        if not isinstance(wave, str) or wave not in wave_labels:
            raise ValueError(f'Subtask {row_id} names an unknown wave: {wave!r}')
        dependencies = row['depends_on']
        if not isinstance(dependencies, list) or any(not isinstance(item, str) for item in dependencies):
            raise ValueError(f'Subtask {row_id} depends_on must be an array of strings')
        dep_view = ''.join(
            f'<li><a href="#{quote(item, safe="")}">{h(item)}</a></li>' if item in dependency_ids
            else f'<li>{h(item)}</li>'
            for item in dependencies
        )
        dep_view = f'<ul>{dep_view}</ul>' if dep_view else '<p>None</p>'
        cards.append(
            f'<article class="card" id="{h(row_id)}"><div class="card-heading">'
            f'<h3><span class="id">{h(row_id)}</span>{h(row["title"])}</h3>{badge(row["status"])}</div>'
            f'<p class="meta"><a href="#{quote(wave, safe="")}">{h(wave_labels[wave])}</a> | Owner: {h(row["owner"])}</p>'
            f'<p>{h(row["summary"])}</p><h4>Dependencies</h4>{dep_view}'
            f'<h4>Gate</h4><p>{h(row["gate"])}</p>{links(row.get("links", []))}</article>'
        )
    return (f'<section class="section" aria-labelledby="subtasks"><h2 id="subtasks">Subtasks</h2>'
            f'<div class="grid">{"".join(cards)}</div></section>\n')


def render(data):
    timestamp = datetime.fromisoformat(data['updated_at'])
    if timestamp.utcoffset() is None:
        raise ValueError('updated_at must include a UTC offset')
    date_label = timestamp.strftime('%Y-%m-%d · %H:%M UTC%z')
    date_label = date_label[:-2] + ':' + date_label[-2:]
    wave_ids = {row['id'] for row in data['waves']}
    package_ids = {row['id'] for row in data['packages']}
    if len(wave_ids) != len(data['waves']) or len(package_ids) != len(data['packages']) or wave_ids & package_ids:
        raise ValueError('Wave and package IDs must be unique')
    current = next((wave for wave in data['waves'] if wave['id'] == data['current_wave']), None)
    if current is None:
        raise ValueError('current_wave must name a wave ID')

    waves = []
    for row in data['waves']:
        row_id = h(row['id'])
        heading = h(row['label']) + ' · ' + h(row['title'])
        active = ' highlight' if row is current else ''
        dependencies = cross_links(row['packages'], package_ids)
        waves.append(f'<article class="card{active}" id="{row_id}"><div class="card-heading"><h3>{heading}</h3>{badge(row["status"])}</div>'
                     f'<p>{h(row["summary"])}</p><div class="deps">{dependencies}</div>'
                     f'{headed_list("Worker roles", row["roles"])}<h4>Gate</h4><p>{h(row["gate"])}</p>{links(row.get("links", []))}</article>')

    packages = []
    for row in data['packages']:
        row_id = h(row['id'])
        dependencies = cross_links(row['depends_on'], package_ids)
        dep_view = f'Depends on {dependencies}' if dependencies else 'Foundation package'
        proof = ''.join(evidence(entry) for entry in row.get('evidence', []))
        packages.append(f'<article class="card" id="{row_id}"><div class="card-heading"><h3><span class="id">{row_id}</span>'
                        f'{h(row["title"])}</h3>{badge(row["status"])}</div><div class="deps">{dep_view}</div>'
                        f'<p class="meta">{h(row["owner"])}</p><p>{h(row["summary"])}</p>'
                        f'{headed_list("Deliverables", row["deliverables"])}{headed_list("Remaining gates", row["gates"])}'
                        f'{proof}{links(row.get("links", []))}</article>')

    history = []
    for entry in data['milestones']:
        day = datetime.fromisoformat(entry['date']).date().isoformat()
        history.append(f'<li><time datetime="{day}">{day}</time><div><h3>{h(entry["title"])}</h3>'
                       f'<p>{h(entry["summary"])}</p>{links(entry.get("links", []))}</div></li>')

    holds = ''.join(f'<article class="hold"><h3>{h(row["id"])} · {h(row["title"])}</h3>'
                    f'<p>{h(row["reason"])}</p></article>' for row in data['scientific_holds'])
    legend = ''.join(f'<div><dt>{badge(state)}</dt><dd>{h(description)}</dd></div>' for state, (_, description) in STATES.items())
    raw = json.dumps(data, ensure_ascii=False, indent=2)
    embedded = raw.replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')
    nav = [('waves', 'Waves'), ('packages', 'Work packages'), ('research', 'Science and Project 2'),
           ('history', 'Milestones'), ('maintenance', 'Maintenance')]
    wave_labels = {row['id']: row['label'] for row in data['waves']}
    page_ids = wave_ids | package_ids | {key for key, _ in nav} | {
        'overview', 'current-wave', 'roadmap', 'roadmap-data', 'subtasks',
    }
    subtasks = subtask_section(data.get('subtasks', []), wave_labels, page_ids)
    if subtasks:
        nav.insert(2, ('subtasks', 'Subtasks'))
    navigation = ''.join(f'<a href="#{key}">{label}</a>' for key, label in nav)
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(data['title'])}</title>
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#roadmap">Skip to roadmap</a>
<header class="hero"><div class="shell hero-layout">
<div><h1>{h(data['title'])}</h1><p class="description">{h(data['overview'])}</p>
<p class="updated">Last updated <time datetime="{h(data['updated_at'])}">{h(date_label)}</time> · Source snapshot <code>{h(data['source_revision'])}</code></p></div>
<section class="hero-status" aria-labelledby="current-wave">{badge(current['status'])}<h2 id="current-wave">{h(current['label'])} · {h(current['title'])}</h2>
<p>{h(data['current_summary'])}</p><h3>Next acceptance gates</h3>{bullets(data['current_gates'])}</section>
</div></header>
<nav class="jump" aria-label="Roadmap sections"><div class="shell">{navigation}</div></nav>
<main class="shell" id="roadmap">
<section class="section" aria-labelledby="overview"><div class="split"><div><h2 id="overview">Delivery and ownership</h2>
<p>{h(data['delivery'])}</p>{bullets(data['coordination'])}{links(data['references'])}</div>
<div><h2>Status legend</h2><dl class="legend">{legend}</dl></div></div></section>
<section class="section" aria-labelledby="waves"><h2 id="waves">Six delivery waves</h2><div class="grid">{''.join(waves)}</div></section>
<section class="section" aria-labelledby="packages"><h2 id="packages">Work packages</h2><p class="intro">Evidence stays attached to its tested revision and scope. Checkpoints may exercise overlapping tests.</p>
<div class="grid">{''.join(packages)}</div></section>
{subtasks}<section class="section" aria-labelledby="research"><h2 id="research">Scientific holds and Project 2</h2><div class="split"><div>
<h3>Optional scientific mechanisms</h3><p>{h(data['science_summary'])}</p><div class="holds">{holds}</div>{links(data['science_links'])}</div>
<div><h3>Project 2 · Preserved backlog</h3><p>{h(data['project2']['summary'])}</p>{bullets(data['project2']['items'])}{links(data['project2']['links'])}</div></div></section>
<section class="section" aria-labelledby="history"><h2 id="history">Milestone history</h2><ol class="timeline">{''.join(history)}</ol></section>
</main>
<footer class="shell footer" id="maintenance"><p>{h(data['maintenance'])}</p><p><a href="roadmap-status.json">Status data</a> · <a href="handoffs/ROADMAP.md">Maintenance instructions</a></p></footer>
<script id="roadmap-data" type="application/json">
{embedded}
</script>
</body>
</html>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='fail if the generated HTML is missing or stale')
    parser.add_argument('--data', type=Path, default=ROOT / 'docs' / 'roadmap-status.json')
    parser.add_argument('--output', type=Path, default=ROOT / 'docs' / 'roadmap.html')
    args = parser.parse_args()
    try:
        data = json.loads(args.data.read_text(encoding='utf-8'))
        rendered = render(data).encode('utf-8')
        if args.check:
            if not args.output.is_file() or args.output.read_bytes() != rendered:
                parser.exit(1, f'Stale or missing roadmap: {args.output}\nRun scripts/update_roadmap.py to regenerate.\n')
            print(f'Current roadmap: {args.output}')
        else:
            args.output.write_bytes(rendered)
            print(f'Generated roadmap: {args.output}')
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f'Roadmap generation failed: {error}\n')


if __name__ == '__main__':
    # A legacy Windows console may not encode every character in a checkout path.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors='backslashreplace')
    main()
