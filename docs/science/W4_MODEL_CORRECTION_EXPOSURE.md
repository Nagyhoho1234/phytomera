# W4 model correction exposure register

The retained inputs provide **zero admitted fresh cohorts** for W4-76. The [version 1 register](../../research/wave4/model_correction/contracts/exposure-v1.json) records file and archive-member hashes, sampling units, prior uses and exclusions before W4-74 fitting. It uses the frozen W4-71/72 study at base `167f613`. [Frozen evaluation handoff](../handoffs/W4_PUBLIC_DATASET_VALIDATION.md)

## Prior use and grouping

| Cohort | Published and analyst exposure | Group to carry forward |
|---|---|---|
| 4TU dwarf F12414 Red and F13469B Orange, folders 1–4 | Righini et al. used the 17.5 mol PAR m⁻² d⁻¹ folders for crop-model adaptation and calibration. CropSim inspected them in W4-70/71 and produced reference diagnostics in W4-72. Preserve the published calibration role. | Separate cultivar responses. Each Red/Orange pair shares a byte-identical climate stream. Keep dated destructive sampling and weekly harvest assay grouping inside the trial. |
| 4TU dwarf Red and Orange, folders 1a–3a | Righini et al. used the 35.1 mol PAR m⁻² d⁻¹ folders for published yield-model validation. W4-72 then evaluated all six cultivar-by-folder cohorts for ripe-fruit DMC, foliage capacity and standing fruit capacity. Use these as exposed high-DLI challenges. | Four chamber-year blocks across both DLI roles. Chamber 1 in 2022 links 1/1a, chamber 2 in 2022 links 2/2a, chamber 1 in 2021 links 3/3a and chamber 2 in 2021 contains 4. The fourteen cultivar folders have seven climate streams within one facility. |
| Hoogstraten, Belgium, 2020 fruit | The deposit accompanies a published xylem model. Detailed author calibration roles for these fruit endpoints remain unresolved. W4-72 published diameter and DW residuals for both the 8 June anthesis wave (82 summer reference fruit) and the 1 September anthesis wave (84 fall transfer fruit). | Cultivar unknown. Use date blocks within waves, retaining both zones and all sample positions. Two waves share a site-year and may share plants. The CSVs duplicate workbook observations. |
| Leuven, Belgium, 2021 leaf | The deposit accompanies the same xylem model. The exact leaf records' author calibration use remains unresolved. W4-72 exposed all 51 paired observations and the DAP-71 omission sensitivity. | Cultivar unknown. Leaves are subsamples of 13 plant-by-date groups across four dates in one greenhouse. The 2021 weights workbook duplicates the paired masses and leaves the DAP-71 tissue labels ambiguous. |
| Bleiswijk AGC edition 2, Axiany on Maxifort, 2019–2020 | Hemming et al. used the campaign for calibrated KASPRO–INTKAM yield comparison and published an aggregate fruit DMC. Fink et al. also used TheAutomators for production-model comparison. W4-70 selected Reference after inspecting the quality data. W4-72 extracted all six compartments and scored the six Reference DMC dates. | One Reference crop within one site-season. Preserve each compartment, date, and any documented sampling window, grade or ripeness. The quality CSV leaves fruit-level grade and ripeness subclass unresolved. Production grades and registrations refer to a separate sampling basis. |

The W4-72 results used fixed CropSim parameters and prespecified sensitivity values. The literature lineage for the baseline dry fraction is de Koning's earlier Dutch trials, and the foliage coefficient comes from the earlier Butturini Twiggy Red study. These sources establish separation from the named public-data measurements for the fixed transfer operators. The W4-72 discrepancies now motivate model-correction endpoint and candidate choices, so those results also create selection exposure at the study level. Future candidate manifests should record additional use of outcomes for family selection, tuning and diagnosis, including inspection of a challenge score. [Source provenance and independence](public_validation/PROVENANCE_INDEPENDENCE.md)

## Exclusions relevant to candidate contracts

- The dwarf register excludes 165 Stage I rows from scoring. Of 82 distinct recorded seedling signatures, 36 cross the original calibration/challenge roles. Keep all 84 terminal Stage V rows out of chronological analyses because forcing ends earlier. Preserve directly paired eligible terminal foliage for static screens. Withhold contradictory ripe/green class DW and calculated total DW. The complete audit found 25 total discrepancies over 0.6 g among 282 complete component-plus-total rows. Use the harvested ripe-fruit assay, with its published weekly sampling and frozen weekly aggregation, for DMC. Keep the primary count agreement rule and component-only sensitivity. [Dwarf admission](public_validation/DWARF_ADMISSION.md)
- The Hoogstraten complete-triplet sample excludes 199 diameter/FW-only records and 64 without measurements. The historical 75 g ceiling covers 12/82 summer and 22/84 fall fruit. The observed FW intervals in the register describe the sample. Candidate support needs its own contract and must be established within training data for retrospective scoring. Use measured whole-fruit FW, diameter and total DW in their original units. [Fruit admission](public_validation/FRUIT_ADMISSION.md)
- Leuven's 39 exact leaf-key and mass matches and 12 DAP-71 suffix matches establish shared evidence. Preserve the one-date omission and unresolved tissue/surface convention in interpreting the capacity screen. [Leaf admission](public_validation/LEAF_ADMISSION.md)
- AGC Reference contains eight quality dates and six measured DMC values. The first two DMC values are missing in every compartment. Keep DMC in percentage points for residuals. The reported roughly fortnightly lab results do not identify a harvest grade, individual ripeness class or sample size. Hold chronological mean FW until sampling matches the modeled harvest. TheAutomators stays outside primary evaluation and fitting, and AICU, Automatoes, Digilog and IUACAAS remain descriptive under the frozen admission. [AGC admission](public_validation/AGC_ADMISSION.md)

Retrospective assessment should keep model selection inside grouped training folds and report the small number of biological and environmental units. Using the three high-DLI folders after fitting on folders 1–4 can quantify retrospective challenge error conditional on the published split. A random-row partition, a new date split, another tissue from the same crop, or a duplicate format cannot supply prospective evidence. The separate 4TU 2023 greenhouse pretrial already figured in published yield evaluation. Its input coverage and endpoint-specific exposure require review before any new admission. [W4-70 inventory](W4_WHOLEPLANT_DATASET_CANDIDATES.md)

## Verify retained bytes

The register hashes **22 external files and 63 exact archive members**. It includes all frozen external input files, six supporting papers, all 42 dwarf CSVs, 12 Mendeley workbook/CSV members and nine AGC members. The retained AGC member copies match the corresponding archive bytes. Fifteen frozen Git blobs anchor the old manifests, contracts, report, and observation or audit sidecars.

Run the Python block from the software repository root with `CROPSIM_EVIDENCE_ROOT` pointing to the project directory containing `literature/` (here `E:/Paradicsom_fejlődés`). Use Python 3 and `tar.exe` with 7z support. The archive commands run with the archive directory as the working directory so the Windows tool receives an ASCII archive filename.

~~~python
import hashlib
import json
import os
import subprocess
import zipfile
from pathlib import Path

def verify(data, expected):
    assert len(data) == expected["size_bytes"]
    assert hashlib.sha256(data).hexdigest() == expected["sha256"]

root = Path(os.environ["CROPSIM_EVIDENCE_ROOT"])
path = Path("research/wave4/model_correction/contracts/exposure-v1.json")
manifest = json.loads(path.read_text(encoding="utf-8"))
custody = manifest["custody"]

for path, expected in custody["verified_files"].items():
    verify((root / path).read_bytes(), expected)

for source in custody["sources"].values():
    archive = root / source["archive"]
    members = source["verified_members"]
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as table:
            assert len(set(table.namelist())) == len(table.namelist())
            for path, expected in members.items():
                verify(table.read(path), expected)
    else:
        listing = subprocess.check_output(
            ["tar", "-tf", archive.name], cwd=archive.parent
        ).decode().splitlines()
        assert len(set(listing)) == len(listing)
        for path, expected in members.items():
            assert path in listing
            data = subprocess.check_output(
                ["tar", "-xOf", archive.name, path], cwd=archive.parent
            )
            verify(data, expected)
            if source["id"] == "agc":
                assert data == (archive.parent / path).read_bytes()

base = manifest["input_baseline_revision"]
for path, expected in manifest["frozen_study"]["verified_git_blobs"].items():
    verify(subprocess.check_output(["git", "show", f"{base}:{path}"]), expected)

print("Verified 22 source files, 63 archive members and 15 Git blobs.")
~~~
