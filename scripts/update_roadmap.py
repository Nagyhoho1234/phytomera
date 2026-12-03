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

SUBTASK_LANES = (
    ('Single-fruit Unity Research Lab', ('W4-89', 'W4-90', 'W4-91', 'W4-92')),
    ('Prescribed-architecture Unity Research Lab', ('W4-93', 'W4-94', 'W4-95', 'W4-96')),
    ('Derived fruit carbon and water model', ('W4-81', 'W4-82', 'W4-83', 'W4-84')),
    ('Explicit plant architecture and fruit lifecycle', ('W4-85', 'W4-86', 'W4-87', 'W4-88')),
    ('Cultivar-specific model correction', ('W4-73', 'W4-74', 'W4-75', 'W4-76')),
    ('Full-fruit model completion', ('W4-77', 'W4-78', 'W4-79', 'W4-80')),
    ('Controlled experiment', ('W4-47', 'W4-48', 'W4-49', 'W4-50')),
    ('Fine-resolution validation and claim decision', ('W4-51', 'W4-52', 'W4-53')),
    ('Public dataset validation', ('W4-70', 'W4-71', 'W4-72')),
    ('Source-specific evidence holds', ('W4-05', 'W4-29', 'W4-33', 'W4-10', 'W4-34')),
    ('Original empirical BIO qualification and evaluation', ('W4-30', 'W4-08', 'W4-31')),
    ('Conditional Unity promotion and release',
     ('W4-54', 'W4-55', 'W4-56', 'W4-57', 'W4-58', 'W4-59', 'W4-61', 'W4-62', 'W4-63',
      'W4-64', 'W4-65', 'W4-66', 'W4-67', 'W4-32', 'W4-68', 'W4-35', 'W4-69')),
)

CSS = """
:root{color-scheme:light;--ink:#172825;--muted:#415853;--paper:#f5f6ef;--surface:#fff;--line:#cbd6cb;--leaf:#143d34;--light:#daf1a7;--focus:#2c6e4a;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;font-size:16px;line-height:1.55}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:1rem}body{margin:0;color:var(--ink);background:var(--paper)}
a{color:#175b45;text-underline-offset:.2em;overflow-wrap:anywhere}a:hover{color:#0a3b2a}a:focus-visible,summary:focus-visible{outline:2px solid var(--focus);outline-offset:4px}.skip{position:absolute;left:1rem;top:1rem;transform:translateY(-200%);background:var(--surface);padding:.5rem .85rem;z-index:2}.skip:focus{transform:none}
.shell{width:min(77rem,calc(100% - 3rem));margin-inline:auto}.hero{background:#112e29;color:#f8faf2;padding:1.9rem 0;border-bottom:5px solid #99b968}.hero h1{font-size:clamp(1.95rem,4.7vw,3.8rem);font-weight:760;line-height:1.04;margin:0 0 .65rem;letter-spacing:-.045em}.hero a{color:var(--light)}.hero-status{display:flex;align-items:center;flex-wrap:wrap;gap:.35rem .7rem;margin:0 0 .65rem}.updated{color:#c1d5ca;font-size:.88rem;margin:0;overflow-wrap:anywhere}
.jump{background:#fff;border-bottom:1px solid var(--line)}.jump .shell{display:flex;flex-wrap:wrap;gap:.45rem 1.35rem;padding-block:.84rem}.jump a{font-weight:630;font-size:.89rem}.section{padding:1.85rem 0;border-bottom:1px solid var(--line)}.section h2{margin:0 0 .8rem;font-size:clamp(1.5rem,3vw,2.1rem);line-height:1.17;letter-spacing:-.035em}.section h3{margin:0 0 .65rem;font-size:1.24rem;line-height:1.24;letter-spacing:-.018em}.section h4{margin:0;font-size:1.075rem;line-height:1.28}.section h5{margin:1rem 0 .32rem;font-size:.88rem}.section p{margin:.5rem 0 .7rem}.section ul{margin:.4rem 0 0;padding-left:1.16rem}.section li+li{margin-top:.34rem}.count{color:var(--muted);font-size:.89rem;font-weight:450;letter-spacing:normal}
.queue>section+section,.disclosure-body>section+section{margin-top:1.55rem}.queue h3{border-left:3px solid #99b968;padding-left:.6rem}.disclosure>summary{cursor:pointer;color:var(--leaf)}.disclosure>summary h2{display:inline}.disclosure-body{padding-top:.95rem}.disclosure-body>p:first-child{margin-top:0}.evidence-history{margin-top:.9rem}.evidence-history>summary{cursor:pointer;color:var(--leaf);font-size:.91rem;font-weight:650}[id]:target{scroll-margin-block:1rem}.card:target{outline:2px solid var(--focus);outline-offset:3px}
.status{display:inline-block;font-size:.74rem;line-height:1.2;font-weight:720;letter-spacing:.015em;text-transform:uppercase;border-radius:.25rem;padding:.27rem .5rem;white-space:nowrap}.accepted{color:#114c33;background:#daf2dd}.integration{color:#694000;background:#ffeac4}.active{color:#234960;background:#deedf5}.candidate{color:#45347d;background:#ece5fb}.planned{color:#42544f;background:#e8eeea}.held{color:#74394a;background:#f6e5eb}
.legend{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.5rem 1.8rem;margin:0}.legend div{padding:.45rem 0}.legend dd{margin:.35rem 0 0;font-size:.88rem;color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem}.card{background:var(--surface);border:1px solid #4f865d;border-radius:.7rem;padding:1.15rem 1.25rem;min-width:0;overflow-wrap:anywhere}.card[data-status=held]{border-color:#b64646}.card.highlight{border-top-width:4px;padding-top:calc(1.15rem - 3px)}.card-heading{display:flex;flex-wrap:wrap;align-items:flex-start;justify-content:space-between;gap:.55rem .8rem}.card-heading h4{flex:1 1 11rem}.card .meta{color:var(--muted);font-size:.86rem}.id{color:#326052;font-weight:730;font-size:.78rem;letter-spacing:.065em;text-transform:uppercase;display:block;margin-bottom:.3rem}.deps{display:flex;gap:.4rem .65rem;flex-wrap:wrap;margin:.6rem 0;font-size:.86rem}.deps a{font-weight:650}.evidence{border-left:3px solid #bbd0c2;margin:.75rem 0 0;padding:.1rem 0 .1rem .75rem}.evidence p{font-size:.91rem;margin:.22rem 0}.evidence p:first-child{font-weight:675}.links{display:flex;gap:.35rem .85rem;flex-wrap:wrap;list-style:none;padding:0!important;margin:.55rem 0 0!important;font-size:.87rem}.links li{margin:0!important}.links a::after{content:' ↗';font-size:.83em}
.split{display:grid;grid-template-columns:1.1fr 1fr;gap:1.1rem 2rem}.holds{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.8rem;margin:1rem 0}.hold{border-left:3px solid #a95f72;padding:.55rem .75rem;background:#fbf4f4;border-radius:.15rem}.hold h3{font-size:1.02rem}.hold p{font-size:.91rem}.timeline{list-style:none;padding:0!important;margin:0!important}.timeline li{display:grid;grid-template-columns:8.5rem 1fr;gap:.7rem 1rem;padding:1rem 0;margin:0!important;border-top:1px solid var(--line)}.timeline time{color:var(--muted);font-size:.84rem;font-weight:630}.timeline h3{font-size:1.04rem}.timeline p{margin:.33rem 0}
.lede{font-size:1.07rem;max-width:62rem}.plan-link{font-weight:650}.tracks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem}.track-card{background:var(--surface);border:1px solid #4f865d;border-radius:.7rem;padding:1.1rem 1.25rem;min-width:0}.track-card[data-status=held]{border-color:#b64646}.track-card h3{margin:0 0 .3rem}.track-card .meta{color:var(--muted);font-size:.86rem;margin:.2rem 0}.progress{display:flex;align-items:center;gap:.6rem;margin:.55rem 0 .8rem}.bar{flex:1;height:.62rem;border-radius:.4rem;background:#e1e8e2;overflow:hidden}.bar span{display:block;height:100%;background:#4f865d}.progress-text{font-size:.84rem;font-weight:650;color:var(--muted);white-space:nowrap}.ms{list-style:none;padding:0!important;margin:0!important}.ms>li{margin:0!important;padding:.65rem 0;border-top:1px solid var(--line)}.ms-head{display:flex;flex-wrap:wrap;gap:.3rem .6rem;align-items:center;justify-content:space-between}.ms-head strong{flex:1 1 10rem}.ms p{margin:.25rem 0 0!important;font-size:.9rem}.demos{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem}
@media(max-width:54rem){.split{grid-template-columns:1fr}}
@media(max-width:39rem){.shell{width:calc(100% - 1.6rem)}.hero{padding:1.3rem 0}.grid,.holds,.tracks,.demos{grid-template-columns:1fr}.legend{grid-template-columns:repeat(2,minmax(0,1fr));gap:.35rem .85rem}.timeline li{grid-template-columns:1fr;gap:.25rem}.section{padding:1.3rem 0}.card{padding:1rem}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
@media print{body{background:#fff;font-size:10pt}.shell{width:auto}.hero{background:#fff;color:#111;padding:0 0 .5rem;border-color:#aaa}.hero p,.hero a{color:#111}.hero h1{font-size:26pt}.grid,.split,.holds,.tracks,.demos{display:block}.jump,.skip{display:none}.section{padding:.85rem 0}.card,.track-card,.hold,.timeline li{break-inside:avoid;margin-bottom:.55rem}.hold,.timeline li{border-color:#aaa}.section h2,.section h3,summary{break-after:avoid}.status{border:1px solid #a1a1a1;color:#111;background:#fff}.legend{grid-template-columns:repeat(3,minmax(0,1fr))}}
"""

SCRIPT = """
function revealFragment() {
  let id;
  try {
    id = decodeURIComponent(location.hash.slice(1));
  } catch {
    return;
  }
  const target = document.getElementById(id);
  if (!target || target.hidden || target.matches('script')) return;
  for (let details = target.closest('details'); details; details = details.parentElement.closest('details')) {
    details.open = true;
  }
  if (!target.matches('summary, [tabindex]')) target.tabIndex = -1;
  target.focus({preventScroll: true});
  target.scrollIntoView();
}

revealFragment();
addEventListener('hashchange', revealFragment);
document.addEventListener('click', event => {
  const anchor = event.target.closest('a[href^="#"]');
  if (anchor && anchor.hash === location.hash && !event.defaultPrevented &&
      event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
    event.preventDefault();
    revealFragment();
  }
});

const printStates = new Map();
addEventListener('beforeprint', () => {
  for (const details of document.querySelectorAll('details')) {
    if (!printStates.has(details)) printStates.set(details, details.open);
    details.open = true;
  }
});
addEventListener('afterprint', () => {
  for (const [details, wasOpen] of printStates) details.open = wasOpen;
  printStates.clear();
});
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
    return f'<h5>{heading}</h5>{bullets(items)}' if items else ''


def disclosure(anchor, title, body, count='', *, open_by_default=False):
    state = ' open' if open_by_default else ''
    count_text = f' <span class="count">{h(count)}</span>' if count else ''
    return (f'<details class="section disclosure"{state}><summary id="{anchor}">'
            f'<h2>{title}{count_text}</h2></summary><div class="disclosure-body">{body}</div></details>\n')


def card_group(anchor, title, cards, empty=''):
    if not cards:
        return empty
    return (f'<section aria-labelledby="{anchor}"><h3 id="{anchor}">{title}</h3>'
            f'<div class="grid">{"".join(cards)}</div></section>\n')


def cross_links(ids, package_ids):
    rows = []
    for package in ids:
        if package not in package_ids:
            raise ValueError(f'Unknown work package: {package}')
        rows.append(f'<a href="#{quote(package, safe="")}">{h(package)}</a>')
    return ' '.join(rows)


def evidence(entry):
    revision = h(entry['revision'])
    return (f'<div class="evidence"><p>{h(entry["label"])}</p>'
            f'<p class="meta">{revision}</p><p>{h(entry["result"])}</p>{links(entry.get("links", []))}</div>')


def subtask_cards(rows, wave_labels, page_ids):
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError('subtasks must be an array of objects')

    subtask_ids = set()
    for row in rows:
        row_id = row['id']
        if not isinstance(row_id, str) or not row_id or any(char.isspace() for char in row_id):
            raise ValueError(f'Invalid subtask ID: {row_id!r}')
        if row_id in subtask_ids or row_id in page_ids:
            raise ValueError(f'Duplicate roadmap ID: {row_id}')
        subtask_ids.add(row_id)

    cards = {}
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
        gate_heading = 'Acceptance gate' if row['status'] == 'accepted' else 'Gate'
        cards[row_id] = (
            f'<article class="card" data-status="{h(row["status"])}" id="{h(row_id)}"><div class="card-heading">'
            f'<h4><span class="id">{h(row_id)}</span>{h(row["title"])}</h4>{badge(row["status"])}</div>'
            f'<p class="meta"><a href="#{quote(wave, safe="")}">{h(wave_labels[wave])}</a> | Owner: {h(row["owner"])}</p>'
            f'<p>{h(row["summary"])}</p><h5>Dependencies</h5>{dep_view}'
            f'<h5>{gate_heading}</h5><p>{h(row["gate"])}</p>{links(row.get("links", []))}</article>'
        )
    return cards


def remaining_subtasks(cards, accepted_ids):
    lane_ids = set()
    sections = []
    lanes = SUBTASK_LANES if cards else ()
    for index, (title, ids) in enumerate(lanes, start=1):
        for row_id in ids:
            if row_id in lane_ids:
                raise ValueError(f'Subtask assigned to more than one roadmap lane: {row_id}')
            if row_id not in cards:
                raise ValueError(f'Roadmap lane names an unknown subtask: {row_id}')
            lane_ids.add(row_id)
        sections.append(card_group(f'lane-{index}', title, [
            cards[row_id] for row_id in ids if row_id not in accepted_ids
        ]))
    sections.append(card_group('lane-other', 'Other unfinished work', [
        card for row_id, card in cards.items() if row_id not in lane_ids and row_id not in accepted_ids
    ]))
    count = len(cards) - len(accepted_ids)
    if count == 0:
        sections.append('<p>All listed subtasks are accepted.</p>' if cards else '<p>No subtasks are listed.</p>')
    return (f'<section class="section queue" aria-labelledby="subtasks"><h2 id="subtasks">Unfinished work '
            f'<span class="count">{count} subtasks</span></h2>{"".join(sections)}</section>\n')


def wave_card(row, current, package_ids):
    heading = h(row['label']) + ' · ' + h(row['title'])
    highlight = ' highlight' if row is current else ''
    dependencies = cross_links(row['packages'], package_ids)
    gate_heading = 'Acceptance gate' if row['status'] == 'accepted' else 'Gate'
    return (f'<article class="card{highlight}" data-status="{h(row["status"])}" id="{h(row["id"])}"><div class="card-heading">'
            f'<h4>{heading}</h4>{badge(row["status"])}</div><p>{h(row["summary"])}</p>'
            f'<div class="deps">{dependencies}</div>{headed_list("Worker roles", row["roles"])}'
            f'<h5>{gate_heading}</h5><p>{h(row["gate"])}</p>{links(row.get("links", []))}</article>')


def package_card(row, package_ids):
    row_id = h(row['id'])
    accepted = row['status'] == 'accepted'
    dependencies = cross_links(row['depends_on'], package_ids)
    dep_view = f'Depends on {dependencies}' if dependencies else 'Foundation package'
    entries = row.get('evidence', [])
    proof = ''.join(evidence(entry) for entry in entries)
    if proof and not accepted:
        proof = f'<details class="evidence-history"><summary>Evidence history ({len(entries)} entries)</summary>{proof}</details>'
    gate_heading = 'Acceptance record' if accepted else 'Gate status'
    return (f'<article class="card" data-status="{h(row["status"])}" id="{row_id}"><div class="card-heading"><h4><span class="id">{row_id}</span>'
            f'{h(row["title"])}</h4>{badge(row["status"])}</div><div class="deps">{dep_view}</div>'
            f'<p class="meta">{h(row["owner"])}</p><p>{h(row["summary"])}</p>'
            f'{headed_list("Deliverables", row["deliverables"])}{headed_list(gate_heading, row["gates"])}'
            f'{proof}{links(row.get("links", []))}</article>')


PRODUCT_STATES = ('planned', 'active', 'accepted', 'held')


def check_product(product):
    """Validate the product block: unique IDs, known statuses, existing local link targets."""
    docs = ROOT / 'docs'

    def check_links(items, owner):
        for item in items:
            safe_href(item['href'])
            parts = urlsplit(item['href'])
            if parts.scheme == '':
                target = (docs / parts.path) if parts.path else None
                if target is None or not target.exists():
                    raise ValueError(f'{owner}: link target does not exist: {item["href"]!r}')

    check_links([product['plan_link']], 'product')
    milestone_ids = set()
    track_ids = set()
    for track in product['tracks']:
        if track['id'] in track_ids:
            raise ValueError(f'Duplicate track ID: {track["id"]}')
        track_ids.add(track['id'])
        for ms in track['milestones']:
            if ms['id'] in milestone_ids:
                raise ValueError(f'Duplicate milestone ID: {ms["id"]}')
            milestone_ids.add(ms['id'])
            if ms['status'] not in PRODUCT_STATES:
                raise ValueError(f'Milestone {ms["id"]} has invalid status {ms["status"]!r}')
            if not ms['links']:
                raise ValueError(f'Milestone {ms["id"]} must link something openable')
            check_links(ms['links'], ms['id'])
    demo_ids = set()
    for demo in product['acceptance']:
        if demo['id'] in demo_ids:
            raise ValueError(f'Duplicate acceptance demo ID: {demo["id"]}')
        demo_ids.add(demo['id'])
        if demo['status'] not in PRODUCT_STATES:
            raise ValueError(f'Demo {demo["id"]} has invalid status {demo["status"]!r}')
        check_links(demo.get('links', []), demo['id'])
    for key in ('delivered', 'shelved'):
        for item in product[key]:
            check_links(item.get('links', []), key)


def text_items(items):
    rows = ''.join(f'<li>{h(item["text"])}{links(item.get("links", []))}</li>' for item in items)
    return f'<ul>{rows}</ul>'


def product_sections(product):
    tracks = []
    for track in product['tracks']:
        ms = track['milestones']
        done = sum(1 for m in ms if m['status'] == 'accepted')
        pct = round(100 * done / len(ms)) if ms else 0
        if any(m['status'] == 'held' for m in ms):
            status = 'held'
        elif done == len(ms):
            status = 'accepted'
        elif any(m['status'] in ('active', 'accepted') for m in ms):
            status = 'active'
        else:
            status = 'planned'
        rows = ''.join(
            f'<li id="ms-{h(m["id"])}"><div class="ms-head"><strong><span class="id">{h(m["id"])}</span>{h(m["title"])}</strong>'
            f'{badge(m["status"])}</div><p>{h(m["accept"])}</p>{links(m["links"])}</li>' for m in ms)
        tracks.append(
            f'<article class="track-card" id="track-{h(track["id"])}" data-status="{status}"><h3>Track {h(track["id"])} · {h(track["title"])}</h3>'
            f'<p class="meta">{h(track["summary"])}</p>'
            f'<p class="meta">Coordinator: {h(track["owner_model"])} · Owns: {h(", ".join(track["owned_paths"]))}</p>'
            f'<div class="progress"><div class="bar" role="img" aria-label="{done} of {len(ms)} milestones accepted"><span style="width:{pct}%"></span></div>'
            f'<span class="progress-text">{done} / {len(ms)} accepted</span></div><ul class="ms">{rows}</ul></article>')
    demos = ''.join(
        f'<article class="track-card" id="demo-{h(d["id"])}" data-status="{h(d["status"])}"><div class="ms-head"><h3><span class="id">Acceptance demo {h(d["id"])}</span>{h(d["title"])}</h3>'
        f'{badge(d["status"])}</div><p>{h(d["accept"])}</p>{links(d.get("links", []))}</article>' for d in product['acceptance'])
    all_ms = [m for t in product['tracks'] for m in t['milestones']]
    accepted = sum(1 for m in all_ms if m['status'] == 'accepted')
    return (
        f'<section class="section" aria-labelledby="tracks"><h2 id="tracks">Product tracks <span class="count">{accepted} of {len(all_ms)} milestones accepted</span></h2>'
        f'<div class="tracks">{"".join(tracks)}</div></section>\n'
        f'<section class="section" aria-labelledby="acceptance"><h2 id="acceptance">Acceptance demos</h2><div class="demos">{demos}</div></section>\n'
        f'<section class="section" aria-labelledby="delivered"><h2 id="delivered">Already delivered <span class="count">reused by 1.0</span></h2>{text_items(product["delivered"])}</section>\n'
        f'<section class="section" aria-labelledby="shelved"><h2 id="shelved">Shelved and preserved</h2>{text_items(product["shelved"])}</section>\n')


def render(data):
    product = data['product']
    check_product(product)
    timestamp = datetime.fromisoformat(data['updated_at'])
    if timestamp.utcoffset() is None:
        raise ValueError('updated_at must include a UTC offset')
    date_label = timestamp.strftime('%Y-%m-%d · %H:%M UTC%z')
    date_label = date_label[:-2] + ':' + date_label[-2:]
    wave_ids = {row['id'] for row in data['waves']}
    package_ids = {row['id'] for row in data['packages']}
    if len(wave_ids) != len(data['waves']) or len(package_ids) != len(data['packages']) or wave_ids & package_ids:
        raise ValueError('Wave and package IDs must be unique')
    nav = [('tracks', 'Tracks'), ('acceptance', 'Acceptance demos'), ('delivered', 'Delivered'),
           ('shelved', 'Shelved'), ('maintenance', 'Maintenance'), ('engineering-history', 'Engineering history')]
    old_nav = ('subtasks', 'current-context', 'completed', 'history', 'project-2', 'legacy-maintenance')
    reserved_ids = {key for key, _ in nav} | set(old_nav) | {
        'overview', 'current-wave', 'roadmap', 'roadmap-data', 'waves', 'packages', 'research', 'maintenance',
        'completed-subtasks', 'completed-waves', 'completed-packages', 'lane-other',
    } | {f'lane-{index}' for index in range(1, len(SUBTASK_LANES) + 1)}
    if reserved_ids & (wave_ids | package_ids):
        raise ValueError('Wave and package IDs cannot reuse section IDs')
    current = next((wave for wave in data['waves'] if wave['id'] == data['current_wave']), None)
    if current is None:
        raise ValueError('current_wave must name a wave ID')

    current_waves = []
    accepted_waves = []
    for row in data['waves']:
        group = accepted_waves if row['status'] == 'accepted' else current_waves
        group.append(wave_card(row, current, package_ids))
    current_packages = []
    accepted_packages = []
    for row in data['packages']:
        group = accepted_packages if row['status'] == 'accepted' else current_packages
        group.append(package_card(row, package_ids))

    subtask_rows = data.get('subtasks', [])
    wave_labels = {row['id']: row['label'] for row in data['waves']}
    subtasks = subtask_cards(subtask_rows, wave_labels, reserved_ids | wave_ids | package_ids)
    accepted_ids = {row['id'] for row in subtask_rows if row['status'] == 'accepted'}
    accepted_subtasks = [card for row_id, card in subtasks.items() if row_id in accepted_ids]
    queue = remaining_subtasks(subtasks, accepted_ids)

    context = disclosure('current-context', 'Current context',
                         f'<p>{h(data["current_summary"])}</p><h3>Next acceptance gates</h3>'
                         f'{bullets(data["current_gates"])}'
                         + card_group('waves', 'Unfinished delivery waves', current_waves,
                                      '<p id="waves">All delivery waves are in <a href="#completed">completed work</a>.</p>')
                         + card_group('packages', 'Unfinished work packages', current_packages,
                                      '<p id="packages">All work packages are in <a href="#completed">completed work</a>.</p>')
                         + '<p>Evidence stays attached to its tested revision and scope. Checkpoints may exercise overlapping tests.</p>',
                         open_by_default=True)
    completed = disclosure('completed', 'Completed work',
                           card_group('completed-subtasks', 'Accepted subtasks', accepted_subtasks)
                           + card_group('completed-waves', 'Accepted delivery waves', accepted_waves)
                           + card_group('completed-packages', 'Accepted work packages', accepted_packages),
                           f'{len(accepted_subtasks)} completed subtasks · {len(accepted_waves)} accepted waves · '
                           f'{len(accepted_packages)} accepted work packages')

    history = []
    for entry in data['milestones']:
        day = datetime.fromisoformat(entry['date']).date().isoformat()
        history.append(f'<li><time datetime="{day}">{day}</time><div><h3>{h(entry["title"])}</h3>'
                       f'<p>{h(entry["summary"])}</p>{links(entry.get("links", []))}</div></li>')

    holds = ''.join(f'<article class="hold"><h3>{h(row["id"])} · {h(row["title"])}</h3>'
                    f'<p>{h(row["reason"])}</p></article>' for row in data['scientific_holds'])
    legend = ''.join(f'<div><dt>{badge(state)}</dt><dd>{h(description)}</dd></div>' for state, (_, description) in STATES.items())
    research = disclosure('research', 'Scientific evidence and sources',
                          f'<h3>Optional scientific mechanisms</h3><p>{h(data["science_summary"])}</p>'
                          f'<div class="holds">{holds}</div>{links(data["science_links"])}')
    milestones = disclosure('history', 'Milestone history', f'<ol class="timeline">{"".join(history)}</ol>')
    ownership = disclosure('overview', 'Delivery and ownership',
                           f'<p>{h(data["legacy_header"]["overview"])}</p><div class="split"><div><p>{h(data["delivery"])}</p>'
                           f'{bullets(data["coordination"])}{links(data["references"])}</div>'
                           f'<div><h3>Status legend</h3><dl class="legend">{legend}</dl></div></div>')
    maintenance = (f'<section class="section" aria-labelledby="maintenance"><h2 id="maintenance">Maintenance</h2>'
                   f'<p>{h(data["maintenance"])}</p><p><a href="roadmap-status.json">Status data</a> · '
                   f'<a href="handoffs/ROADMAP.md">Maintenance instructions</a></p></section>\n')
    old_maintenance = disclosure('legacy-maintenance', 'Earlier maintenance note', f'<p>{h(data["legacy_header"]["maintenance"])}</p>')
    project2 = (f'<section class="section" aria-labelledby="project-2"><h2 id="project-2">Project 2 · Deferred backlog</h2>'
                f'<p>{h(data["project2"]["summary"])}</p>{bullets(data["project2"]["items"])}{links(data["project2"]["links"])}</section>\n')
    history_body = ('<p>Historical agent labels (Sol/Astra) refer to the previous Codex environment. Records are preserved unchanged; '
                    'the Wave 4 lab plans and BIO holds below are shelved by the product plan.</p>'
                    + queue + context + completed + research + milestones + ownership + old_maintenance + project2)
    history_all = disclosure('engineering-history', 'Engineering history (Waves 0–5, W4 tasks)', history_body,
                             f'{len(subtask_rows)} subtasks · historical agent labels (Sol/Astra) refer to the previous Codex environment')
    product_html = product_sections(product)
    raw = json.dumps(data, ensure_ascii=False, indent=2)
    embedded = raw.replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')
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
<header class="hero"><div class="shell">
<h1>{h(data['title'])}</h1>
<p class="lede">{h(product['objective'])}</p>
<p class="plan-link"><a href="{safe_href(product['plan_link']['href'])}">{h(product['plan_link']['label'])}</a></p>
<p class="updated">Last updated <time datetime="{h(data['updated_at'])}">{h(date_label)}</time> · Source snapshot <code>{h(data['source_revision'])}</code></p>
</div></header>
<nav class="jump" aria-label="Roadmap sections"><div class="shell">{navigation}</div></nav>
<main class="shell" id="roadmap">
{product_html}{maintenance}{history_all}
</main>
<script id="roadmap-data" type="application/json">
{embedded}
</script>
<script>{SCRIPT}</script>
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
