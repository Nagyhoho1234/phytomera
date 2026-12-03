# Maintain the CropSim roadmap

Open [roadmap.html](../roadmap.html) in a browser. The page renders from its saved HTML and CSS over `file://`. Its evidence links open repository documents and local output logs when the checkout contains them.

## Milestone updates

The coordinator updates [roadmap-status.json](../roadmap-status.json) when a work package or wave is accepted. Update it sooner when reviewed work merges, verification finds a release blocker, or a new decision changes the active gate. Use the reviewed handoff and execution ledger for the status. Keep isolated candidate results attached to their exact tested revisions. Record the combined gate separately and use counts from their stated test scopes.

1. Change the affected wave and package status, headings, summaries and remaining gates. Refresh `current_wave`, `current_summary` and `current_gates` if the next gate changed.
2. Record the tested revisions and concrete evidence. Add a milestone at the front of `milestones`. Set `source_revision` to the main checkpoint being described and `updated_at` to the current ISO 8601 timestamp with its UTC offset.
3. Regenerate the page, then check it and commit both files with the milestone evidence. Run these commands from the repository root with Python 3 available:

```powershell
python scripts/update_roadmap.py
python scripts/update_roadmap.py --check
```

The generator is deterministic and uses the Python standard library. `--check` exits `1` for missing or stale output. Invalid input or an I/O failure exits `2`. Use `--data` and `--output` with alternate paths to inspect a temporary draft without changing the saved roadmap.

## Status data fields

| Field | Contents |
|---|---|
| `title`, `overview`, `delivery`, `coordination`, `references` | Scope, ownership and links to the governing documents. |
| `updated_at`, `source_revision`, `current_wave`, `current_summary`, `current_gates` | Last reviewed main checkpoint and its active decisions. `current_wave` references a wave `id`. |
| `waves` | Each entry has `id`, `label`, `title`, `status`, `summary`, `packages`, `roles` and `gate`. Optional `links` hold local evidence links. `packages` holds work-package IDs. |
| `packages` | Each entry has `id`, `title`, `status`, `depends_on`, `owner`, `summary`, `deliverables` and `gates`. Optional `evidence` entries contain `label`, `revision`, `result` and optional `links`. Use `links` for general package references. |
| `science_summary`, `scientific_holds`, `science_links`, `project2` | Scope and evidence holds. Each hold has `id`, `title` and `reason`. Project 2 has `summary`, `items` and `links`. |
| `milestones`, `maintenance` | Newest-first dated entries with `date`, `title`, `summary` and optional `links`, plus the overview maintenance note. |

Use the status codes `accepted`, `integration`, `active`, `candidate`, `planned` and `held`. Mark `accepted` at the scope whose gate actually passed. A merged component can contribute accepted evidence to a package or wave still in `integration`.

Each link is an object with `label` and `href`. Prefer paths relative to `docs/`. Use `#SP-03` or `#wave-2` for roadmap anchors and an encoded `file:///E:/...` URL if supporting evidence exists only in an isolated worktree. The generator escapes visible text, restricts links to local paths, and embeds the source JSON in an inert data block.
