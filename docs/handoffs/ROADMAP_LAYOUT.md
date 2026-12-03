# Roadmap layout handoff

The roadmap opens on 17 unfinished subtasks in the five lanes from section 0 of the single-plant plan. Current Wave 4 and SP-07 context follows the queue. Open **Completed work** for 36 accepted subtasks, five accepted waves and seven accepted work packages. SP-07 evidence and milestone history have their own disclosures. The deferred Project 2 backlog appears at the end.

`SUBTASK_LANES` in the generator sets presentation order. The existing status codes determine where cards appear. New unfinished tasks without a lane appear in source order under **Other unfinished work**. The status JSON, scientific gates and evidence records are unchanged.

Verification on the generated local file passed with Chrome 158 in headless mode. The checks covered record counts, unique anchors, default visibility, keyboard disclosure controls, fragment navigation and focus, print output and restoration, and horizontal overflow at 320, 390, 768 and 1366 pixels. Temporary checks and the log are in `E:/Paradicsom_fejlődés/out/roadmap-layout/`. Commands for the generated file and whitespace check follow.

```powershell
python scripts/update_roadmap.py --check
git diff --check
```
