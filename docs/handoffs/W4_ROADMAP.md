# Wave 4 subtask roadmap

The roadmap can display individual subtasks alongside its delivery waves and work packages. Update subtask entries in [roadmap-status.json](../roadmap-status.json) when their ownership, prerequisites, evidence, or gates change. The [roadmap maintenance instructions](ROADMAP.md) cover status updates and regeneration.

## Subtask fields

Add entries to the optional top-level `subtasks` array in the order they should appear. An omitted or empty array hides the Subtasks section and navigation link.

| Field | Contents |
| --- | --- |
| `id` | Unique roadmap anchor without whitespace, such as `W4-01`. Use `#W4-01` to link directly to the card. |
| `wave` | ID of an existing delivery wave. Wave 4 uses `wave-4`. |
| `title`, `owner`, `summary`, `gate` | Display title, responsible role or person, scope, and evidence needed to clear the task. |
| `status` | One of `accepted`, `integration`, `active`, `candidate`, `planned`, and `held`. The roadmap uses its existing status labels. |
| `depends_on` | Array of prerequisite strings. A roadmap ID links to its card or section. Other text displays inline as a prerequisite. Use an empty array if there are no dependencies. |
| `links` | Optional array of objects with `label` and `href`. Use roadmap anchors, repository-relative URLs, or encoded local file URLs. |

From the repository root, regenerate and verify the HTML with Python 3.

```powershell
python scripts/update_roadmap.py
python scripts/update_roadmap.py --check
```
