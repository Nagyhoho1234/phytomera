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
:root{color-scheme:light dark;--ink:#16231f;--muted:#4a5f59;--paper:#f3f5ee;--surface:#fff;--line:#cdd8cd;--head:#112e29;--headink:#f4f8ee;--link:#175b45;--focus:#1d6fb8;
--p-planned-bg:#e6eae7;--p-planned-fg:#3c4a45;--p-active-bg:#d6e8f8;--p-active-fg:#0f3f6b;--p-accepted-bg:#4f865d;--p-accepted-fg:#fff;--p-held-bg:#b64646;--p-held-fg:#fff;
--c-planned:#8a9690;--c-active:#2f7fc1;--c-accepted:#4f865d;--c-held:#b64646;--soft:#eef2ea;
font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;font-size:15px;line-height:1.45}
@media(prefers-color-scheme:dark){:root{--ink:#e4ebe6;--muted:#a5b5ae;--paper:#101614;--surface:#1a2320;--line:#33423c;--head:#0b1311;--link:#8fd2b0;--focus:#7db8ee;--soft:#212c28;
--p-planned-bg:#34413c;--p-planned-fg:#d3ddd8;--p-active-bg:#1f4d78;--p-active-fg:#d8ebfb;--p-accepted-bg:#3f7a50;--p-held-bg:#a23c3c;--c-planned:#71807a}}
*{box-sizing:border-box}[hidden]{display:none!important}html{scroll-behavior:smooth;scroll-padding-top:6.5rem}body{margin:0;color:var(--ink);background:var(--paper)}
a{color:var(--link);text-underline-offset:.18em;overflow-wrap:anywhere}a:focus-visible,summary:focus-visible,button:focus-visible,input:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
.skip{position:absolute;left:.5rem;top:.5rem;transform:translateY(-300%);background:var(--surface);padding:.4rem .7rem;z-index:20}.skip:focus{transform:none}
.shell{width:min(96rem,calc(100% - 2rem));margin-inline:auto}
.topbar{position:sticky;top:0;z-index:10;background:var(--head);color:var(--headink);border-bottom:3px solid #99b968}
.topbar .top1{display:flex;flex-wrap:wrap;align-items:center;gap:.3rem 1.1rem;padding-top:.45rem}
.topbar h1{font-size:1.3rem;line-height:1.2;margin:0;font-weight:700;letter-spacing:-.01em}
.topbar a{color:#daf1a7}.topbar .upd{font-size:.82rem;color:#c3d5cb}
.overall{display:flex;align-items:center;gap:.5rem;font-size:.85rem;font-weight:600;margin-left:auto}.overall .bar{width:9rem;background:#ffffff2e}
.search{font:inherit;font-size:.85rem;padding:.3rem .55rem;border-radius:.35rem;border:1px solid #6d8a7e;background:#ffffff1a;color:#fff;width:13rem}.search::placeholder{color:#b9cbc1}
.bar{display:block;height:.5rem;border-radius:.3rem;background:var(--line);overflow:hidden}.bar span{display:block;height:100%;background:var(--c-accepted)}
main{padding-bottom:1.5rem}
.strip{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem 1.2rem;margin:.8rem 0;padding:.55rem .8rem;background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--c-active);border-radius:.4rem;font-size:.9rem}
.strip .sl{font-size:.74rem;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}.strip ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:.35rem .7rem}.strip .none{color:var(--muted)}
.chip{font-weight:650;text-decoration:none;border:1px solid var(--line);border-radius:.3rem;padding:.08rem .4rem;background:var(--soft)}.chip:hover{border-color:var(--link)}
.toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .6rem;margin:.2rem 0 .7rem}.toolbar .lbl{font-size:.8rem;color:var(--muted);font-weight:650}
.fbtn{font:inherit;font-size:.82rem;font-weight:650;border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:2rem;padding:.2rem .7rem;cursor:pointer}.fbtn:hover{border-color:var(--link)}.fbtn[aria-pressed=true]{background:var(--head);color:var(--headink);border-color:var(--head)}
.nojs .toolbar,.nojs .search{display:none}
.legend{display:flex;flex-wrap:wrap;gap:.2rem 1rem;margin:0 0 .8rem;font-size:.78rem;color:var(--muted)}.legend span{display:inline-flex;align-items:center;gap:.35rem}
.pill{display:inline-block;font-size:.72rem;line-height:1.2;font-weight:700;border-radius:.8rem;padding:.14rem .55rem;white-space:nowrap}
.pill.planned{background:var(--p-planned-bg);color:var(--p-planned-fg)}.pill.active{background:var(--p-active-bg);color:var(--p-active-fg)}.pill.accepted{background:var(--p-accepted-bg);color:var(--p-accepted-fg)}.pill.held{background:var(--p-held-bg);color:var(--p-held-fg)}
.board{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.8rem;align-items:start}
.col{background:var(--soft);border:1px solid var(--line);border-radius:.5rem;padding:.6rem}
.col>header h3{font-size:1.05rem;line-height:1.25;margin:0 0 .3rem;display:flex;gap:.45rem;align-items:baseline}.col .tl{background:var(--head);color:var(--headink);border-radius:.3rem;padding:0 .4rem;font-size:.95rem}
.prog{display:flex;align-items:center;gap:.5rem;font-size:.78rem;font-weight:700;color:var(--muted);margin-bottom:.5rem}.prog .bar{flex:1}
.about{font-size:.8rem;color:var(--muted);margin:0 0 .5rem}.about summary{cursor:pointer}.about p{margin:.3rem 0}
.cards{display:flex;flex-direction:column;gap:.4rem}
.mc{background:var(--surface);border:1px solid var(--line);border-left:5px solid var(--c-planned);border-radius:.35rem}
.mc[data-status=active]{border-left-color:var(--c-active)}.mc[data-status=accepted]{border-left-color:var(--c-accepted)}.mc[data-status=held]{border-left-color:var(--c-held)}
.mc>summary{cursor:pointer;list-style:none;display:grid;grid-template-columns:auto 1fr;gap:.15rem .5rem;align-items:center;padding:.45rem .55rem}.mc>summary::-webkit-details-marker{display:none}
.mc[open]>summary{border-bottom:1px solid var(--line)}
.idb{font-size:.74rem;font-weight:800;background:var(--soft);border:1px solid var(--line);border-radius:.25rem;padding:.02rem .35rem;letter-spacing:.04em}
.mt{font-size:.88rem;font-weight:600;line-height:1.3;overflow-wrap:anywhere}.mc .pill{grid-column:2;justify-self:start}
.det{padding:.5rem .6rem;font-size:.85rem}.det p{margin:0 0 .4rem}
.links{display:flex;gap:.2rem .8rem;flex-wrap:wrap;list-style:none;padding:0;margin:.3rem 0 0;font-size:.82rem}.links li{margin:0}.links a::after{content:' \\2197';font-size:.8em}
.sech{font-size:1rem;margin:1.1rem 0 .5rem;display:flex;gap:.6rem;align-items:baseline}.sech .count{font-size:.8rem;font-weight:500;color:var(--muted)}
.demos{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.6rem;align-items:start}
.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem;margin-top:1rem;align-items:start}
.fold{background:var(--surface);border:1px solid var(--line);border-radius:.4rem;padding:.1rem .7rem}.fold>summary{cursor:pointer;font-weight:650;font-size:.95rem;padding:.4rem 0}.fold ul{margin:.1rem 0 .5rem;padding-left:1.1rem;font-size:.86rem}.fold li+li{margin-top:.25rem}
.maint{font-size:.82rem;color:var(--muted);margin:.8rem 0 .5rem}
.nores{color:var(--muted);font-size:.9rem;margin:.5rem 0}
/* engineering history: compact typography */
#engineering-history{background:var(--surface);border:1px solid var(--line);border-radius:.4rem;padding:.2rem .8rem;margin-top:.6rem;font-size:.82rem;line-height:1.4}
#engineering-history>summary{cursor:pointer;padding:.35rem 0}#engineering-history h2{font-size:1rem;margin:0;display:inline}
#engineering-history .section{padding:.5rem 0;border-top:1px solid var(--line)}#engineering-history .section h2{font-size:.95rem;margin:0}
#engineering-history .disclosure>summary{cursor:pointer}.count{color:var(--muted);font-size:.78rem;font-weight:450}
#engineering-history h3{font-size:.9rem;margin:.9rem 0 .4rem}#engineering-history h4{font-size:.85rem;margin:0}#engineering-history h5{font-size:.74rem;margin:.55rem 0 .15rem;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
#engineering-history p{margin:.25rem 0}#engineering-history ul{margin:.2rem 0;padding-left:1.05rem}#engineering-history li+li{margin-top:.15rem}
.disclosure-body{padding-top:.4rem}.evidence-history>summary{cursor:pointer;font-weight:650}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(19rem,1fr));gap:.5rem}
.card{background:var(--paper);border:1px solid var(--line);border-left:4px solid var(--c-accepted);border-radius:.3rem;padding:.45rem .6rem;min-width:0;overflow-wrap:anywhere}.card[data-status=held]{border-left-color:var(--c-held)}.card[data-status=planned],.card[data-status=candidate]{border-left-color:var(--c-planned)}.card[data-status=active],.card[data-status=integration]{border-left-color:var(--c-active)}
.card.highlight{outline:1px solid var(--c-active)}.card:target{outline:2px solid var(--focus)}[id]:target{scroll-margin-block:5rem}
.card-heading{display:flex;flex-wrap:wrap;justify-content:space-between;gap:.3rem .6rem;align-items:flex-start}.card-heading h4{flex:1 1 9rem}
.card .meta,.meta{color:var(--muted);font-size:.78rem}.id{font-weight:800;font-size:.72rem;letter-spacing:.05em;display:block;color:var(--muted)}
.deps{display:flex;gap:.25rem .5rem;flex-wrap:wrap;font-size:.78rem}.evidence{border-left:2px solid var(--line);margin:.4rem 0 0;padding-left:.5rem}.evidence p:first-child{font-weight:650}
.status{display:inline-block;font-size:.66rem;line-height:1.2;font-weight:700;text-transform:uppercase;border-radius:.8rem;padding:.12rem .5rem;white-space:nowrap;background:var(--p-planned-bg);color:var(--p-planned-fg)}
.status.accepted{background:var(--p-accepted-bg);color:#fff}.status.active,.status.integration{background:var(--p-active-bg);color:var(--p-active-fg)}.status.held{background:var(--p-held-bg);color:#fff}.status.candidate{background:#e4dcf7;color:#3d2c78}
.holds{display:grid;grid-template-columns:repeat(auto-fill,minmax(18rem,1fr));gap:.4rem;margin:.5rem 0}.hold{border-left:3px solid var(--c-held);padding:.3rem .6rem;background:var(--paper)}.hold h3{margin:0 0 .2rem!important}
.split{display:grid;grid-template-columns:1.1fr 1fr;gap:.5rem 1.5rem}.timeline{list-style:none;padding:0!important;margin:0!important}.timeline li{display:grid;grid-template-columns:6.5rem 1fr;gap:.5rem;padding:.4rem 0;border-top:1px solid var(--line)}.timeline h3{margin:0!important}
.legend-hist{display:grid;gap:.2rem}.legend-hist dd{margin:0 0 .3rem}
@media(max-width:75rem){.board,.demos{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:44rem){.board,.demos,.pair,.split{grid-template-columns:1fr}.shell{width:calc(100% - 1rem)}.overall{margin-left:0}.search{width:100%}.timeline li{grid-template-columns:1fr}html{scroll-padding-top:8rem}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
@media print{:root{color-scheme:light;--ink:#000;--paper:#fff;--surface:#fff;--soft:#fff;--line:#aaa}body{font-size:9.5pt}.topbar{position:static;background:#fff;color:#000;border-bottom:1px solid #999}.topbar a,.topbar .upd{color:#000}.search,.toolbar,.skip{display:none}.board,.demos,.pair,.split,.grid,.holds{display:block}.mc,.card,.col,.hold{break-inside:avoid;margin-bottom:.35rem}.pill,.status{border:1px solid #666;background:#fff!important;color:#000!important}}

:root{--p-ready-bg:#c9ece8;--p-ready-fg:#0b4a46;--p-blocked-bg:#fff0cf;--p-blocked-fg:#6e4300;--c-ready:#1b8f8a;--c-blocked:#d08a1e;--edge:#8a9690}
@media(prefers-color-scheme:dark){:root{--p-ready-bg:#1c5a56;--p-ready-fg:#d2f3ef;--p-blocked-bg:#4a3612;--p-blocked-fg:#ffe2a8;--c-ready:#4fc2bb;--c-blocked:#e0a040;--edge:#6f7f79}}
.pill.ready{background:var(--p-ready-bg);color:var(--p-ready-fg)}.pill.blocked{background:var(--p-blocked-bg);color:var(--p-blocked-fg);box-shadow:inset 0 0 0 1px #c0562f}
.mc[data-status=ready]{border-left-color:var(--c-ready)}.mc[data-status=blocked]{border-left-color:var(--c-blocked)}
.bb{grid-column:2;font-size:.74rem;color:var(--muted)}
.tabs{display:flex;gap:.15rem;overflow-x:auto;padding-top:.3rem}
.tabs a{color:#dfeadf;text-decoration:none;font-size:.88rem;font-weight:650;padding:.4rem .9rem;border-radius:.45rem .45rem 0 0;white-space:nowrap}
.tabs a:hover{background:#ffffff1f}.tabs a[aria-current=page]{background:var(--paper);color:var(--ink)}
.tabs .n{display:inline-block;min-width:1.3rem;text-align:center;font-size:.72rem;font-weight:800;border-radius:.8rem;padding:0 .35rem;background:var(--c-blocked);color:#1b1200}
.topbar{border-bottom:0;box-shadow:0 2px 0 #99b968}
.topbar a:focus-visible{outline-color:#fff}
.vh{margin:0}html:not(.nojs) .vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.nojs .view{margin-bottom:2rem}.nojs .vh{font-size:1.2rem;margin:1rem 0 .4rem}.nojs .tabs{flex-wrap:wrap}
main{padding-top:.2rem}
.stats{display:flex;flex-wrap:wrap;gap:.5rem;margin:.8rem 0 0}
.stat{text-decoration:none;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-top:4px solid var(--c-planned);border-radius:.4rem;padding:.35rem .8rem;font-size:.85rem}.stat b{font-size:1.15rem;margin-right:.15rem}
.stat:hover{border-color:var(--link)}.stat.st-accepted{border-top-color:var(--c-accepted)}.stat.st-active{border-top-color:var(--c-active)}.stat.st-ready{border-top-color:var(--c-ready)}.stat.st-blocked{border-top-color:var(--c-blocked)}.stat.st-held{border-top-color:var(--c-held)}
.minis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.6rem}
.mini{background:var(--surface);border:1px solid var(--line);border-radius:.4rem;padding:.5rem .65rem}.mini .mh{display:flex;gap:.45rem;align-items:baseline;font-weight:650;font-size:.92rem}.mini .tl{background:var(--head);color:var(--headink);border-radius:.3rem;padding:0 .4rem;font-size:.9rem}
.mini .prog{margin:.4rem 0 .35rem}
.dots{display:flex;gap:.3rem;flex-wrap:wrap}.dot{font-size:.72rem;font-weight:800;text-decoration:none;border-radius:.3rem;padding:.05rem .4rem;border:1px solid var(--line);background:var(--soft);color:var(--ink)}
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.6rem}
.tile{display:grid;grid-template-columns:auto 1fr;gap:.2rem .5rem;align-items:center;text-decoration:none;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-left:5px solid var(--c-planned);border-radius:.35rem;padding:.5rem .6rem}
.tile .pill{grid-column:2;justify-self:start}.tile.st-ready{border-left-color:var(--c-ready)}.tile.st-blocked{border-left-color:var(--c-blocked)}.tile.st-active{border-left-color:var(--c-active)}.tile.st-accepted{border-left-color:var(--c-accepted)}.tile.st-held{border-left-color:var(--c-held)}.tile:hover{border-color:var(--link)}
.chip.st-ready{border-color:var(--c-ready)}.chip.st-blocked{border-color:var(--c-blocked)}.chip.st-active{border-color:var(--c-active)}.chip.st-accepted{border-color:var(--c-accepted)}.chip.st-held{border-color:var(--c-held)}
.dot.st-ready{border-color:var(--c-ready)}.dot.st-blocked{border-color:var(--c-blocked)}.dot.st-active{border-color:var(--c-active)}.dot.st-accepted{background:var(--c-accepted);color:#fff}.dot.st-held{border-color:var(--c-held)}
.det .lbl{font-size:.7rem;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);margin-right:.3rem}.bl{margin:.2rem 0 .4rem;padding-left:1rem}
.kind{display:inline-block;font-size:.68rem;font-weight:800;text-transform:uppercase;border-radius:.25rem;padding:0 .35rem;background:var(--soft);border:1px solid var(--line)}.kind.user{background:#fde3c8;color:#6a3500;border-color:#d9955a}.kind.external{background:#e0e4fb;color:#25327a;border-color:#8c98d6}.kind.technical{background:#f6dfe6;color:#6e2340;border-color:#cc829b}
.gates{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem;align-items:start}
.life{list-style:none;display:flex;flex-wrap:wrap;gap:.4rem 1.1rem;margin:.9rem 0 .3rem;padding:0}.life li{flex:1 1 9rem;background:var(--surface);border:1px solid var(--line);border-top:4px solid var(--c-planned);border-radius:.35rem;padding:.4rem .6rem;display:flex;flex-direction:column;font-size:.8rem}.life li b{font-size:.88rem}.life li span,.lifeheld span{color:var(--muted)}
.life li+li::before{content:none}.life li.st-ready{border-top-color:var(--c-ready)}.life li.st-blocked{border-top-color:var(--c-blocked)}.life li.st-active{border-top-color:var(--c-active)}.life li.st-review{border-top-color:#8a6fd1}.life li.st-accepted{border-top-color:var(--c-accepted)}
.life li:not(:last-child){position:relative}.life li:not(:last-child)::after{content:'\\2192';position:absolute;right:-.95rem;top:.5rem;color:var(--muted);font-weight:800;background:var(--paper);z-index:1;line-height:1}
.lifeheld{margin:.3rem 0 0;font-size:.8rem;border-left:4px solid var(--c-held);padding:.1rem .6rem}
.graphwrap{overflow-x:auto;background:var(--surface);border:1px solid var(--line);border-radius:.4rem;padding:.4rem}
.graph{display:block;width:100%;min-width:56rem;height:auto}
.graph .band{fill:var(--soft)}.graph .lane{font-size:20px;font-weight:800;fill:var(--muted)}.graph .lane2{font-size:12px;font-weight:700;fill:var(--muted)}
.graph .e{fill:none;stroke:var(--edge);stroke-width:1.5;opacity:.75}.graph .e.done{stroke:var(--c-accepted)}.graph .arrow{fill:var(--edge)}
.graph.hl .e{opacity:.15}.graph.hl .e.on{opacity:1;stroke-width:2.5;stroke:var(--focus)}
.gnode{cursor:pointer;outline:none}.gnode rect{fill:var(--p-planned-bg);stroke:var(--c-planned);stroke-width:1.5}.gnode .gid{font-size:11px;font-weight:800;fill:var(--ink)}.gnode .gt{font-size:11px;fill:var(--ink)}
.gnode.gate rect{stroke-width:2.5;stroke-dasharray:none}
.gnode.st-ready rect{fill:var(--p-ready-bg);stroke:var(--c-ready)}.gnode.st-blocked rect{fill:var(--p-blocked-bg);stroke:var(--c-blocked)}.gnode.st-active rect{fill:var(--p-active-bg);stroke:var(--c-active)}.gnode.st-accepted rect{fill:var(--p-accepted-bg);stroke:var(--c-accepted)}.gnode.st-accepted text{fill:#fff}.gnode.st-held rect{fill:var(--p-held-bg);stroke:var(--c-held)}.gnode.st-held text{fill:#fff}
.gnode:hover rect,.gnode:focus-visible rect{stroke:var(--focus);stroke-width:3}
.tablewrap{overflow-x:auto}.btable{border-collapse:collapse;width:100%;font-size:.85rem;background:var(--surface)}.btable th,.btable td{border:1px solid var(--line);padding:.35rem .55rem;text-align:left;vertical-align:top}.btable thead th{background:var(--soft);font-size:.75rem;text-transform:uppercase;letter-spacing:.04em}.btable tbody th{font-weight:600}
@media(max-width:75rem){.minis,.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:44rem){.minis,.tiles,.gates{grid-template-columns:1fr}html{scroll-padding-top:10rem}.tabs a{padding:.4rem .6rem}}
@media print{.view{break-inside:auto;display:block!important}[hidden].view{display:block!important}.tabs{display:none}.graph{min-width:0}.minis,.tiles,.gates{display:block}.stat{border:1px solid #666}}
"""

SCRIPT = """
document.documentElement.classList.remove('nojs');
const state = {status: 'all', query: ''};
const VIEWS = ['overview', 'board', 'workflow', 'blockers', 'acceptance', 'history'];
let currentView = 'overview';

function showView(name) {
  currentView = name;
  for (const view of document.querySelectorAll('.view')) view.hidden = view.dataset.view !== name;
  for (const tab of document.querySelectorAll('.tabs a')) {
    if (tab.dataset.tab === name) tab.setAttribute('aria-current', 'page'); else tab.removeAttribute('aria-current');
  }
}

function setFilter(name) {
  state.status = name;
  for (const btn of document.querySelectorAll('.fbtn')) btn.setAttribute('aria-pressed', String(btn.dataset.filter === name));
  applyFilters();
}

function applyFilters() {
  const q = state.query.trim().toLowerCase();
  const useQuery = q.length >= 2;
  let shown = 0;
  for (const card of document.querySelectorAll('[data-ms]')) {
    const ok = (state.status === 'all' || card.dataset.status === state.status) &&
      (!useQuery || card.textContent.toLowerCase().includes(q));
    card.hidden = !ok;
    if (ok) shown++;
  }
  for (const col of document.querySelectorAll('.col')) {
    const none = ![...col.querySelectorAll('[data-ms]')].some(c => !c.hidden);
    col.querySelector('.nores').hidden = !none;
  }
  const hist = document.getElementById('engineering-history');
  if (hist) {
    let hits = 0;
    for (const card of hist.querySelectorAll('.card')) {
      const ok = !useQuery || card.textContent.toLowerCase().includes(q);
      card.hidden = !ok;
      if (ok && useQuery) {
        hits++;
        for (let d = card.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;
      }
    }
    for (const group of hist.querySelectorAll('section[aria-labelledby]')) {
      if (group.querySelector('.grid')) group.hidden = useQuery && !group.querySelector('.card:not([hidden])');
    }
    const note = document.getElementById('hist-hits');
    if (note) note.textContent = useQuery ? hits + ' history task(s) match' : '';
  }
  const out = document.getElementById('result-count');
  if (out) out.textContent = (state.status !== 'all' || useQuery) ? shown + ' milestone(s) shown' : '';
}

for (const btn of document.querySelectorAll('.fbtn')) btn.addEventListener('click', () => setFilter(btn.dataset.filter));
for (const stat of document.querySelectorAll('[data-filter].stat')) stat.addEventListener('click', () => setFilter(stat.dataset.filter));
const search = document.getElementById('search');
if (search) search.addEventListener('input', () => {
  state.query = search.value;
  applyFilters();
  if (state.query.trim().length >= 2 && currentView !== 'board' && currentView !== 'history') location.hash = '#view-board';
});

const graph = document.querySelector('.graph');
if (graph) {
  const light = id => {
    for (const edge of graph.querySelectorAll('.e')) edge.classList.toggle('on', !!id && (edge.dataset.from === id || edge.dataset.to === id));
    graph.classList.toggle('hl', !!id);
  };
  for (const node of graph.querySelectorAll('.gnode')) {
    node.addEventListener('mouseenter', () => light(node.dataset.id));
    node.addEventListener('focus', () => light(node.dataset.id));
    node.addEventListener('mouseleave', () => light(null));
    node.addEventListener('blur', () => light(null));
  }
}

function route() {
  let id;
  try {
    id = decodeURIComponent(location.hash.slice(1));
  } catch {
    return;
  }
  if (!id) { showView('overview'); return; }
  const viewName = id.startsWith('view-') ? id.slice(5) : '';
  if (VIEWS.includes(viewName)) { showView(viewName); window.scrollTo(0, 0); return; }
  const target = document.getElementById(id);
  if (!target || target.matches('script')) return;
  const owner = target.closest('.view');
  if (owner) showView(owner.dataset.view);
  if (target.hidden) {
    setFilter('all');
    if (search) { search.value = ''; state.query = ''; applyFilters(); }
    if (target.hidden) return;
  }
  if (target.matches('details')) target.open = true;
  for (let details = target.closest('details'); details; details = details.parentElement.closest('details')) {
    details.open = true;
  }
  if (!target.matches('summary, [tabindex]')) target.tabIndex = -1;
  target.focus({preventScroll: true});
  target.scrollIntoView();
}

route();
addEventListener('hashchange', route);
document.addEventListener('click', event => {
  const anchor = event.target.closest('a[href^="#"]');
  if (anchor && anchor.hash === location.hash && !event.defaultPrevented &&
      event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
    event.preventDefault();
    route();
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


PRODUCT_LEGEND = {
    'ready': ('Ready', 'all dependencies accepted, no blockers: can start now'),
    'blocked': ('Blocked', 'waiting on dependencies or an explicit blocker'),
    'active': ('Active', 'being worked on now'),
    'accepted': ('Accepted', 'reviewed and merged'),
    'held': ('Held', 'stopped by a scientific or external decision'),
}
STATE_ORDER = ('active', 'ready', 'blocked', 'accepted', 'held')
BLOCKER_KINDS = ('user', 'external', 'technical')


def pill(state):
    return f'<span class="pill {state}">{h(PRODUCT_LEGEND[state][0])}</span>'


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


def check_graph(product):
    """Validate dependencies (known IDs, no cycles) and blocker records."""
    ms = {m['id']: m for t in product['tracks'] for m in t['milestones']}
    items = list(ms.values()) + list(product['acceptance'])
    for item in items:
        if not isinstance(item.get('depends_on'), list) or not isinstance(item.get('blockers'), list):
            raise ValueError(f'{item["id"]}: depends_on and blockers must be arrays')
        for dep in item['depends_on']:
            if dep not in ms:
                raise ValueError(f'{item["id"]}: depends_on names unknown milestone {dep!r}')
            if dep == item['id']:
                raise ValueError(f'{item["id"]}: depends on itself')
        for blocker in item['blockers']:
            if blocker.get('kind') not in BLOCKER_KINDS:
                raise ValueError(f'{item["id"]}: invalid blocker kind {blocker.get("kind")!r}')
            if not blocker.get('text'):
                raise ValueError(f'{item["id"]}: blocker needs text')
            datetime.fromisoformat(blocker['since'])
    state = {}

    def visit(node):
        if state.get(node) == 2:
            return
        if state.get(node) == 1:
            raise ValueError(f'Dependency cycle through {node}')
        state[node] = 1
        for dep in ms[node]['depends_on']:
            visit(dep)
        state[node] = 2
    for node in ms:
        visit(node)


def derive(product):
    """Derived state per milestone/gate: planned becomes ready or blocked."""
    ms = {m['id']: m for t in product['tracks'] for m in t['milestones']}
    info = {}
    for item in list(ms.values()) + list(product['acceptance']):
        unmet = [d for d in item['depends_on'] if ms[d]['status'] != 'accepted']
        state = item['status']
        if state == 'planned':
            state = 'blocked' if (unmet or item['blockers']) else 'ready'
        info[item['id']] = {'state': state, 'unmet': unmet, 'blockers': item['blockers'], 'item': item}
    return info


def text_items(items):
    rows = ''.join(f'<li>{h(item["text"])}{links(item.get("links", []))}</li>' for item in items)
    return f'<ul>{rows}</ul>'


def anchor_of(item_id):
    return ('demo-' if item_id.startswith('G') else 'ms-') + item_id


def short(text, limit=24):
    return text if len(text) <= limit else text[:limit - 1].rstrip() + '…'


def id_chip(item_id, info):
    state = info[item_id]['state']
    return f'<a class="chip st-{state}" href="#{h(anchor_of(item_id))}">{h(item_id)}</a>'


def card_details(item, info, element_id, filterable):
    own = info[item['id']]
    summary_extra = ''
    if own['state'] == 'blocked':
        parts = []
        if own['unmet']:
            parts.append('blocked by ' + ' '.join(own['unmet']))
        if own['blockers']:
            parts.append('blocker: ' + ', '.join(sorted({b['kind'] for b in own['blockers']})))
        summary_extra = f'<span class="bb">{h(" · ".join(parts))}</span>'
    body = f'<p>{h(item["accept"])}</p>'
    if item['depends_on']:
        body += '<p><span class="lbl">Depends on</span> ' + ' '.join(id_chip(d, info) for d in item['depends_on']) + '</p>'
    if own['unmet']:
        body += '<p><span class="lbl">Blocked by (not yet accepted)</span> ' + ' '.join(id_chip(d, info) for d in own['unmet']) + '</p>'
    if own['blockers']:
        body += '<p><span class="lbl">Blockers</span></p><ul class="bl">' + ''.join(
            f'<li><span class="kind {h(b["kind"])}">{h(b["kind"])}</span> {h(b["text"])} <span class="meta">since {h(b["since"])}</span></li>'
            for b in own['blockers']) + '</ul>'
    data = ' data-ms' if filterable else ''
    return (f'<details class="mc"{data} data-status="{own["state"]}" id="{element_id}"><summary>'
            f'<span class="idb">{h(item["id"])}</span><span class="mt">{h(item["title"])}</span>{pill(own["state"])}{summary_extra}</summary>'
            f'<div class="det">{body}{links(item.get("links", []))}</div></details>')


def compact_list(summary, items):
    return (f'<details class="fold"><summary>{summary} <span class="count">{len(items)}</span></summary>'
            f'{text_items(items)}</details>')


def lifecycle():
    steps = (
        ('blocked', 'Planned / Blocked', 'dependencies or a blocker still open'),
        ('ready', 'Ready', 'dependencies accepted, no blockers'),
        ('active', 'Active', 'Sonnet implements in a worktree'),
        ('review', 'Review', 'Opus review, screenshots and tests'),
        ('accepted', 'Accepted', 'merged to main, roadmap updated, openable link'),
    )
    rows = ''.join(f'<li class="st-{k}"><b>{h(t)}</b><span>{h(d)}</span></li>' for k, t, d in steps)
    return (f'<ol class="life" aria-label="Milestone lifecycle">{rows}</ol>'
            f'<p class="lifeheld st-held"><b>Held</b> <span>scientific or external stop; leaves the flow until the named prerequisite is resolved</span></p>')


def dep_graph(product, info):
    tracks = product['tracks']
    lane = {t['id']: i for i, t in enumerate(tracks)}
    ms = {m['id']: (m, t['id']) for t in tracks for m in t['milestones']}
    layers = {}

    def layer(node):
        if node not in layers:
            deps = ms[node][0]['depends_on']
            layers[node] = 0 if not deps else 1 + max(layer(d) for d in deps)
        return layers[node]
    for node in ms:
        layer(node)
    nw, nh, px, py, lx, top = 150, 42, 190, 66, 40, 34
    maxl = max(layers.values())
    pos = {n: (lx + layers[n] * px, top + lane[ms[n][1]] * py) for n in ms}
    gates = sorted(product['acceptance'], key=lambda g: sum(lane[ms[d][1]] for d in g['depends_on']) / max(1, len(g['depends_on'])))
    last_y = None
    for g in gates:
        want = top + py * sum(lane[ms[d][1]] for d in g['depends_on']) / max(1, len(g['depends_on']))
        want = want if last_y is None else max(want, last_y + nh + 8)
        pos[g['id']] = (lx + (maxl + 1) * px, want)
        last_y = want
    width = lx + (maxl + 1) * px + nw + 12
    height = int(max(y for _, y in pos.values()) + nh + 14)
    parts = [f'<svg class="graph" viewBox="0 0 {width} {height}" role="group" aria-label="Milestone dependency graph. The Blockers view lists the same dependencies as text.">',
             '<defs><marker id="arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8z" class="arrow"/></marker></defs>']
    for t in tracks:
        y = top - 8 + lane[t['id']] * py
        parts.append(f'<g><title>Track {h(t["id"])}: {h(t["title"])}</title><rect class="band" x="0" y="{y}" width="{width}" height="{py - 8}" rx="6"/>'
                     f'<text class="lane" x="18" y="{y + (py - 8) / 2 + 6}" text-anchor="middle">{h(t["id"])}</text></g>')
    gx = lx + (maxl + 1) * px
    parts.append(f'<text class="lane2" x="{gx}" y="16">Acceptance gates</text>')
    edges = []
    for node, own in info.items():
        item = own['item']
        for dep in item['depends_on']:
            sx, sy = pos[dep]
            tx, ty = pos[node]
            x1, y1, x2, y2 = sx + nw, sy + nh / 2, tx, ty + nh / 2
            if y1 == y2 and x2 - x1 > px * 0.6:
                path = f'M{x1} {y1}C{x1 + 30} {y1 - 50} {x2 - 30} {y2 - 50} {x2} {y2}'
            else:
                path = f'M{x1} {y1}C{x1 + 45} {y1} {x2 - 45} {y2} {x2} {y2}'
            done = ' done' if info[dep]['state'] == 'accepted' else ''
            edges.append(f'<path class="e{done}" data-from="{h(dep)}" data-to="{h(node)}" d="{path}" marker-end="url(#arr)"/>')
    parts.append('<g class="edges">' + ''.join(edges) + '</g>')
    for node, (x, y) in pos.items():
        own = info[node]
        item = own['item']
        gate = ' gate' if node.startswith('G') else ''
        label = {'blocked': 'Blocked', 'ready': 'Ready'}.get(own['state'], PRODUCT_LEGEND[own['state']][0])
        parts.append(
            f'<a class="gnode st-{own["state"]}{gate}" data-id="{h(node)}" href="#{h(anchor_of(node))}">'
            f'<title>{h(node)} {h(item["title"])} ({label})</title>'
            f'<rect x="{x}" y="{y}" width="{nw}" height="{nh}" rx="7"/>'
            f'<text class="gid" x="{x + 9}" y="{y + 17}">{h(node)} · {label}</text>'
            f'<text class="gt" x="{x + 9}" y="{y + 33}">{h(short(item["title"], 26))}</text></a>')
    parts.append('</svg>')
    return f'<div class="graphwrap">{"".join(parts)}</div>'


def blockers_table(product, info):
    rows = []
    for node, own in info.items():
        if own['state'] not in ('blocked', 'held'):
            continue
        item = own['item']
        unblock = []
        if own['unmet']:
            unblock.append('accept ' + ', '.join(own['unmet']))
        for b in own['blockers']:
            unblock.append(f'resolve: {b["text"]}')
        if not unblock:
            unblock.append('named prerequisite decision')
        rows.append((0 if own['blockers'] else 1, node, own, item, unblock))
    rows.sort(key=lambda r: (r[0], r[1]))
    body = ''
    for _, node, own, item, unblock in rows:
        by = ' '.join(id_chip(d, info) for d in own['unmet']) or '<span class="meta">none</span>'
        texts = ''.join(f'<div>{h(b["text"])}</div>' for b in own['blockers']) or '<span class="meta">none</span>'
        kinds = ''.join(f'<div><span class="kind {h(b["kind"])}">{h(b["kind"])}</span></div>' for b in own['blockers']) or '<span class="meta">dependency only</span>'
        since = ''.join(f'<div>{h(b["since"])}</div>' for b in own['blockers']) or '<span class="meta">-</span>'
        body += (f'<tr data-state="{own["state"]}"><th scope="row"><a class="chip st-{own["state"]}" href="#{h(anchor_of(node))}">{h(node)}</a> {h(item["title"])}</th>'
                 f'<td>{by}</td><td>{texts}</td><td>{kinds}</td><td>{since}</td><td>{h("; ".join(unblock))}</td></tr>')
    kinds_count = {k: sum(1 for o in info.values() for b in o['blockers'] if b['kind'] == k) for k in BLOCKER_KINDS}
    summary = ' · '.join(f'{n} {k}' for k, n in kinds_count.items())
    if not rows:
        return '<p class="nores">Nothing is blocked.</p>', 0
    return (f'<p class="meta">Explicit blockers: {h(summary)}. Rows with explicit blockers come first; the rest wait only on dependencies.</p>'
            f'<div class="tablewrap"><table class="btable"><thead><tr><th scope="col">Item</th><th scope="col">Blocked by</th><th scope="col">Blockers</th>'
            f'<th scope="col">Kind</th><th scope="col">Since</th><th scope="col">Unblocks when</th></tr></thead><tbody>{body}</tbody></table></div>'), len(rows)


def product_views(product):
    info = derive(product)
    tracks = product['tracks']
    all_ms = [m for t in tracks for m in t['milestones']]
    counts = {s: sum(1 for m in all_ms if info[m['id']]['state'] == s) for s in STATE_ORDER}
    open_blockers = sum(len(info[m['id']]['blockers']) for m in all_ms)

    cols, minis = [], []
    for track in tracks:
        ms = track['milestones']
        done = sum(1 for m in ms if m['status'] == 'accepted')
        pct = round(100 * done / len(ms)) if ms else 0
        cards = ''.join(card_details(m, info, f'ms-{h(m["id"])}', True) for m in ms)
        bar = (f'<span class="bar" role="img" aria-label="{done} of {len(ms)} milestones accepted"><span style="width:{pct}%"></span></span>')
        cols.append(
            f'<section class="col" id="track-{h(track["id"])}" aria-labelledby="h-{h(track["id"])}"><header>'
            f'<h3 id="h-{h(track["id"])}"><span class="tl">{h(track["id"])}</span>{h(track["title"])}</h3>'
            f'<div class="prog">{bar}<span>{done}/{len(ms)}</span></div>'
            f'<details class="about"><summary>About this track</summary><p>{h(track["summary"])}</p>'
            f'<p>Coordinator: {h(track["owner_model"])} · Owns: {h(", ".join(track["owned_paths"]))}</p></details></header>'
            f'<div class="cards">{cards}</div><p class="nores" hidden>No matching milestones.</p></section>')
        dots = ''.join(f'<a class="dot st-{info[m["id"]]["state"]}" href="#ms-{h(m["id"])}" title="{h(m["id"])} {h(m["title"])}: {PRODUCT_LEGEND[info[m["id"]]["state"]][0]}">{h(m["id"])}</a>' for m in ms)
        minis.append(f'<div class="mini"><div class="mh"><span class="tl">{h(track["id"])}</span><a href="#track-{h(track["id"])}">{h(track["title"])}</a></div>'
                     f'<div class="prog">{bar}<span>{done}/{len(ms)}</span></div><div class="dots">{dots}</div></div>')

    now = [m for m in all_ms if info[m['id']]['state'] == 'active']
    ready = [m for m in all_ms if info[m['id']]['state'] == 'ready']
    waiting = [m for m in all_ms if info[m['id']]['state'] == 'blocked' and not info[m['id']]['unmet'] and info[m['id']]['blockers']]

    def chips(items):
        return ''.join(f'<li>{id_chip(m["id"], info)} {h(m["title"])}</li>' for m in items)
    strip = ('<div class="strip" id="now"><span class="sl">Now</span><ul>' + (chips(now) or '<li class="none">Nothing active yet</li>') + '</ul>'
             '<span class="sl">Can start now</span><ul>' + (chips(ready) or '<li class="none">Nothing ready</li>') + '</ul>')
    if waiting:
        reasons = ' / '.join(sorted({b['text'] for m in waiting for b in info[m['id']]['blockers']}))
        strip += (f'<span class="sl">Waiting on a decision</span><ul>{chips(waiting)}</ul><span class="meta">{h(reasons)}</span>')
    strip += '</div>'

    accepted_total = counts['accepted']
    stat_defs = [('accepted', f'{accepted_total} / {len(all_ms)}', 'accepted')] + [
        (s, str(counts[s]), PRODUCT_LEGEND[s][0].lower()) for s in ('active', 'ready', 'blocked', 'held')]
    stats = ''.join(f'<a class="stat st-{s}" href="#view-board" data-filter="{s}"><b>{h(v)}</b> {h(lbl)}</a>' for s, v, lbl in stat_defs)
    stats += f'<a class="stat st-blocked" href="#view-blockers"><b>{open_blockers}</b> open blockers</a>'

    gate_tiles = ''.join(
        f'<a class="tile st-{info[g["id"]]["state"]}" href="#{anchor_of(g["id"])}"><span class="idb">{h(g["id"])}</span>'
        f'<span class="mt">{h(g["title"])}</span>{pill(info[g["id"]]["state"])}</a>' for g in product['acceptance'])
    gates = ''.join(card_details(g, info, anchor_of(g['id']), False) for g in product['acceptance'])

    buttons = f'<button type="button" class="fbtn" data-filter="all" aria-pressed="true">All {len(all_ms)}</button>' + ''.join(
        f'<button type="button" class="fbtn" data-filter="{s}" aria-pressed="false">{PRODUCT_LEGEND[s][0]} {counts[s]}</button>' for s in STATE_ORDER)
    legend = ''.join(f'<span>{pill(s)} {h(PRODUCT_LEGEND[s][1])}</span>' for s in STATE_ORDER)
    toolbar = (f'<div class="toolbar" role="group" aria-label="Filter milestones by status"><span class="lbl">Show</span>{buttons}'
               f'<span class="lbl" id="result-count" aria-live="polite"></span></div>'
               f'<div class="legend" aria-label="Status legend">{legend}</div>')
    table, blocked_rows = blockers_table(product, info)

    def view(name, title, body):
        return (f'<section class="view" id="view-{name}" data-view="{name}" aria-labelledby="vh-{name}">'
                f'<h2 class="vh" id="vh-{name}">{title}</h2>{body}</section>\n')
    views = {
        'overview': view('overview', 'Overview',
                         f'<div class="stats">{stats}</div>{strip}'
                         f'<h3 class="sech">Tracks</h3><div class="minis">{"".join(minis)}</div>'
                         f'<h3 class="sech">Acceptance gates</h3><div class="tiles">{gate_tiles}</div>'
                         f'<div class="pair" id="delivered-shelved"><div id="delivered">{compact_list("Already delivered (reused by 1.0)", product["delivered"])}</div>'
                         f'<div id="shelved">{compact_list("Shelved and preserved", product["shelved"])}</div></div>'),
        'board': view('board', 'Board', f'{toolbar}<div class="board" id="tracks">{"".join(cols)}</div>'),
        'workflow': view('workflow', 'Workflow',
                         f'{lifecycle()}<h3 class="sech">Dependencies <span class="count">arrows point from prerequisite to dependent; click a node to open its card</span></h3>'
                         f'{dep_graph(product, info)}<div class="legend">{legend}</div>'),
        'blockers': view('blockers', 'Blockers', table),
        'acceptance': view('acceptance', 'Acceptance gates',
                           f'<p class="meta">What "done" means for CropSim 1.0. A gate is Ready once every milestone it needs is accepted.</p><div class="gates" id="acceptance">{gates}</div>'),
    }
    return views, blocked_rows, counts, len(all_ms)


def render(data):
    product = data['product']
    check_product(product)
    check_graph(product)
    timestamp = datetime.fromisoformat(data['updated_at'])
    if timestamp.utcoffset() is None:
        raise ValueError('updated_at must include a UTC offset')
    date_label = timestamp.strftime('%Y-%m-%d · %H:%M UTC%z')
    date_label = date_label[:-2] + ':' + date_label[-2:]
    wave_ids = {row['id'] for row in data['waves']}
    package_ids = {row['id'] for row in data['packages']}
    if len(wave_ids) != len(data['waves']) or len(package_ids) != len(data['packages']) or wave_ids & package_ids:
        raise ValueError('Wave and package IDs must be unique')
    nav = [('view-overview', ''), ('view-board', ''), ('view-workflow', ''), ('view-blockers', ''),
           ('view-acceptance', ''), ('view-history', ''), ('tracks', ''), ('acceptance', ''), ('delivered', ''),
           ('shelved', ''), ('maintenance', ''), ('engineering-history', ''), ('now', ''), ('delivered-shelved', ''),
           ('search', ''), ('hist-hits', ''), ('result-count', '')]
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
                           f'<div><h3>Status legend</h3><dl class="legend-hist">{legend}</dl></div></div>')
    maintenance = (f'<p class="maint" id="maintenance"><strong>Maintenance.</strong> {h(data["maintenance"])} '
                   f'<a href="roadmap-status.json">Status data</a> · <a href="handoffs/ROADMAP.md">Instructions</a></p>\n')
    old_maintenance = disclosure('legacy-maintenance', 'Earlier maintenance note', f'<p>{h(data["legacy_header"]["maintenance"])}</p>')
    project2 = (f'<section class="section" aria-labelledby="project-2"><h2 id="project-2">Project 2 · Deferred backlog</h2>'
                f'<p>{h(data["project2"]["summary"])}</p>{bullets(data["project2"]["items"])}{links(data["project2"]["links"])}</section>\n')
    history_body = ('<p>Historical agent labels (Sol/Astra) refer to the previous Codex environment. Records are preserved unchanged; '
                    'the Wave 4 lab plans and BIO holds below are shelved by the product plan.</p>'
                    + queue + context + completed + research + milestones + ownership + old_maintenance + project2)
    history_all = (f'<details class="history" id="engineering-history"><summary><h2>Engineering history (Waves 0–5, W4 tasks)</h2> '
                   f'<span class="count">{len(subtask_rows)} subtasks · <span id="hist-hits" aria-live="polite"></span></span></summary>'
                   f'<div class="disclosure-body">{history_body}</div></details>\n')
    views, blocked_rows, counts, total_ms = product_views(product)
    views['history'] = (f'<section class="view" id="view-history" data-view="history" aria-labelledby="vh-history">'
                        f'<h2 class="vh" id="vh-history">History</h2>{maintenance}{history_all}</section>\n')
    raw = json.dumps(data, ensure_ascii=False, indent=2)
    embedded = raw.replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')
    accepted_n = counts['accepted']
    overall_pct = round(100 * accepted_n / total_ms) if total_ms else 0
    tab_defs = [('overview', 'Overview'), ('board', 'Board'), ('workflow', 'Workflow'), ('blockers', 'Blockers'),
                ('acceptance', 'Acceptance'), ('history', 'History')]
    tabs = ''.join(
        f'<a href="#view-{k}" data-tab="{k}">{label}' + (f' <span class="n" title="{blocked_rows} blocked items">{blocked_rows}</span>' if k == 'blockers' else '') + '</a>'
        for k, label in tab_defs)
    body = ''.join(views[k] for k, _ in tab_defs)
    return f"""<!doctype html>
<html lang="en" class="nojs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(data['title'])}</title>
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#roadmap">Skip to roadmap</a>
<header class="topbar"><div class="shell top1">
<h1>{h(data['title'])}</h1>
<span class="upd">Updated <time datetime="{h(data['updated_at'])}">{h(date_label)}</time> · <code>{h(data['source_revision'])}</code></span>
<a href="{safe_href(product['plan_link']['href'])}">{h(product['plan_link']['label'])}</a>
<span class="overall"><span class="bar" role="img" aria-label="{accepted_n} of {total_ms} milestones accepted"><span style="width:{overall_pct}%"></span></span>{accepted_n} / {total_ms} milestones</span>
<input class="search" id="search" type="search" placeholder="Search milestones and history" aria-label="Search milestones and history tasks">
</div><nav class="shell tabs" aria-label="Roadmap views">{tabs}</nav></header>
<main class="shell" id="roadmap">
{body}</main>
<script id="roadmap-data" type="application/json">
{embedded}
</script>
<script>{SCRIPT}</script>
</body>
</html>
"""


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
