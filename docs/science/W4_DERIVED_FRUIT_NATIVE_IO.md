# Derived-fruit/1 native request and output

The opt-in research command reads one UTF-8 request and publishes one complete
trajectory. Its request and JSON field definitions follow the frozen W4-82
reference at `76eed9a` and evidence at `5f0646a`.

```powershell
cropsim derived-fruit --input examples/research/derived_fruit/fixtures/coupled_refill.json --output ./derived-fruit-result.json
```

Supply a fresh output filename with an existing physical parent directory. Run
from a physical working directory when using a relative output path on Windows.
Output ancestors are checked individually, including ancestors before a
`..` component. Any existing destination entry, including an alias or the
input itself, is rejected. Publication writes, flushes, and closes an exclusive
staging file in the same directory. It then creates the final name with a
no-clobber hard link and removes the staging name. This requires a filesystem
that supports hard links. Concurrent publishers to the same fresh path have
one winner and the completed file contains that publisher's bytes.

The request reader enforces the frozen byte and container depth limits and
checks decoded object keys for duplicates. The reader accepts JSON numeric
tokens that round to a finite binary64 value and rejects nonzero tokens that
round to zero. Representable subnormals are admitted subject to field bounds.
The native validator checks every segment and sample time before advancement,
including on requests whose opening water stock is already zero.

Success publishes deterministic finite JSON with the ordered rows, sided
rates, cumulative amounts, and event evidence. The command writes runtime
diagnostics to standard error as JSON.

| Exit code | Status | Diagnostic contents |
|---|---|---|
| 0 | `completed` or `water_depleted` | Status appears in the published result. |
| 2 | `invalid_request` | Message for input read, syntax, or validation failure. |
| 3 | `numerical_failure` | Message, channel, time bracket, and last accepted numerical checkpoint. |
| 4 | `publication_failure` | Message for a rejected or unsuccessful publication. |

The shared CLI handles command-line usage errors, which exit with code 1. A
validation or numerical failure occurs before output is staged. A rejected
publication preserves existing destination bytes. The Catch2 tag
`[derived-fruit][io]` selects the native reader, encoder, and custody tests.
