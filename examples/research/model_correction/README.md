# W4 model correction report

The report assembles reviewed evidence for the source-specific observation
operators studied in W4-73–76. It presents fitted adequacy, retrospective
transfer, prospective validation, numerical parity, and unsupported
endpoints in separate sections. The renderer verifies file identities,
checks assessment declarations, and computes signed residuals. Scientific
assessment and source reconstruction are recorded in the accompanying reviews.

[Open the report](report/index.html) · [Scores](report/scores.json) ·
[Residual views](report/residuals.csv) · [Evidence envelope](report/evidence.json) ·
[Custody manifest](report/custody.json)

The CSV has 3,536 report residual rows across 75 assessments, including selected
policies, alternative estimators, fixed baselines and sensitivity views that can
reuse the same measurements. Use the individual assessment's cohort, grouping
and metric denominators when interpreting its scores.

## Reproduce the report

Use Python 3.10 or later from the repository root. Git is required for
candidate commits and repository artifact pins. Restore the named roots and
immutable input files specified in the reviewed evidence envelope.

```powershell
$project = "E:/Paradicsom_fejlődés"
$published = "examples/research/model_correction/report"
$custody = Get-Content -Raw -LiteralPath "$published/custody.json" | ConvertFrom-Json
$assemblyRevision = ($custody.artifacts | Where-Object id -eq "assembly-tool").revision
python -m research.wave4.model_correction.assemble --assembly-revision $assemblyRevision --output "$published/evidence.json" --check
python -m research.wave4.model_correction.report --input "$published/evidence.json" --output out/model-correction-report-replay --link-dir $published --evidence-root "project=$project"
python -m research.wave4.model_correction.report --input "$published/evidence.json" --output $published --evidence-root "project=$project" --check
python -m unittest -v research.wave4.model_correction.test_report research.wave4.model_correction.test_assemble
```

The evidence envelope is assembled directly from the pinned endpoint artifacts.
The assembly `--check` command regenerates the envelope in memory and checks
the committed bytes. Omit `--check` and use a new file to save a scratch
envelope. Use a fresh directory for every report build. The logical publication
directory passed via `--link-dir` keeps the replay's HTML links byte-identical
to the published report. The `--check` command compares existing files
without writing. Supply canonical output paths if the working path includes
a symlink or Windows junction.

The generated files are `index.html`, `scores.json`, `residuals.csv` and
`custody.json`. The custody manifest records the report envelope hash, tool
hashes, artifact identities, reproduction commands and hashes of the three
data and presentation outputs. Repository evidence links are relative.
External evidence paths are identified by their named roots.

## Evidence envelope v1

The JSON input contains `schema_version` (integer `1`), `artifacts`,
`candidates`, `assessments`, `reproduction` and an optional `summary`.
The reproduction field is an ordered
list of commands for recreating the evidence and report. Run the commands
from their documented working directories. Report generation displays the
commands as evidence.

| Record | Fields |
|---|---|
| Artifact | `id`, `role`, `root`, `path`, `sha256`, `size_bytes`, optional `revision` |
| Candidate | `id`, `endpoint`, `source`, `revision`, `disposition`, `decision`, `evidence` |
| Assessment | `id`, `kind`, `status`, `candidate`, `endpoint`, `cohort`, `grouping`, `selection`, `prior_exposure`, `scope`, `finding`, `evidence`, `metrics`, `residuals` |
| Metric | `metric`, `group`, `value`, `unit`, `n`, optional `criterion` and `met` together |
| Residual | `sample`, `group`, `unit`, `observed`, `predicted`, `source_ref`, optional `in_support` and `reason` |

Use unique lowercase IDs with digits, hyphens, underscores or periods.
Artifact roles are `contract`, `exposure`, `implementation`, `calibration`,
`input`, `result`, `review`, `tool`, and `native`. Include the frozen contract and
exposure register in every envelope. Use forward-slash paths relative to
their declared named roots. `repo` is the repository root. Add external roots via
`--evidence-root NAME=PATH`. Repository artifacts may name a full lowercase
Git revision, in which case both the file and the Git blob must match the pin.
Provide calibration manifests, model results, review receipts and input
archives as separate artifacts when available.

Provide candidate revisions as full lowercase Git commits available in the
repository. Each candidate evidence list includes an implementation,
calibration or result artifact pinned to that exact revision. Candidate
dispositions are `baseline`, `candidate`, `selected`, `rejected` and `held`.
Use the decision field to preserve the reasons for selections, rejections,
and holds. Each reported assessment refers to a matching candidate by ID
and cites at least one of its exact-revision artifacts. Pending or
unsupported assessments may use `null` for the candidate. Evidence lists
contain artifact IDs. Pin measured result artifacts to their own Git revisions.

| Assessment kind | Requirements for reported results |
|---|---|
| `fitted_adequacy` | Identify the fitted cohort and its grouping, scope, and exposure. Include the result artifact, metrics and residuals. |
| `retrospective_transfer` | Declare exposure, explain the grouping and selection, and set `selection_within_training` to `true`. Include the result artifact, metrics and residuals. |
| `prospective_validation` | Use `prior_exposure: false`, `candidate_frozen_before_assessment: true`, and an `independence` description of plant, trial or site disjointness. Include the result and independent review artifacts, metrics and residuals. |
| `numerical_parity` | Include the native witness artifact and metrics. The prospective validation rows are reserved for measured data. |
| `unsupported_endpoint` | Use `status: "unsupported"` and document the scope and evidence gap. |

Assessment status is `reported`, `pending`, or `unsupported`. A reported
measured assessment needs input and calibration artifacts in the envelope.
Pending and unsupported rows carry an explanation and empty metric and
residual lists. Use the same cohort label wherever a cohort is reused.
Scores retain the declared metrics and any threshold decisions. Numeric
residuals are prediction minus observation. Excluded and out-of-domain rows
require an explanation. The CSV leaves a numerical cell blank when the
corresponding observation or prediction is unavailable.
