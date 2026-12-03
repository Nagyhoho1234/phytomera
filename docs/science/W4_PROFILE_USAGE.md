# Twiggy Red leaf and internode research runs

The normal `cropsim run` command accepts a scenario tagged `cropsim-w4-scenario-1` with profile `twiggy-red-leaf-internode`, version 1. It follows one represented plant's fixed census of leaf patches and main-stem internodes for the supplied days. Each day uses prescribed absorbed light and maintenance, then carries the closing carbohydrate reserve and realized internode structure into the next day. [Scientific contract](W4_PROFILE_INTEGRATION_CONTRACT.md)

Run the [two-day synthetic example](../../examples/research/w4_profile_v1.json) from the repository root with a built CLI. The example uses explicit arithmetic-control parameters and prescribed forcing.

```powershell
$cropsim = './out/build/msvc/bin/Release/cropsim.exe'
& $cropsim run examples/research/w4_profile_v1.json --hash-every-day --out w4-whole.json
& $cropsim run examples/research/w4_profile_v1.json --days 1 --hash-every-day --out w4-checkpoint.json
& $cropsim run w4-checkpoint.json --days 2 --hash-every-day --out w4-resumed.json
```

`--days` selects the day to reach. The default is the end of the supplied forcing. Use `--days 0` on a scenario to emit its initial state. On a checkpoint, the target ranges from the committed day through the forcing horizon. Stdout contains the selected snapshot. `--out` writes a resumable bundle with the scenario, provenance, ordered snapshots, daily diagnostics and closing state. Resume verifies the stored prefix by replay before continuing. `--hash-every-day` adds hashes of canonical biological snapshots.

## What the example shows

On day one the prescribed patch produces about 1.08053 mg CH₂O. Paying maintenance of 0.08053 mg leaves approximately 1 mg CH₂O for growth. The internode kernel adds the opening 2 mg reserve and withdraws 3 mg to form 3 mg structural dry matter. Day two deactivates the leaf, reports 1 mg CH₂O of unpaid maintenance, and retains the same structural mass. Its thermal age still advances to 4 °C d.

When total demand strictly exceeds available substrate, rounding can leave a residual even though proportional allocation exhausts the pool in exact arithmetic. The profile carries zero only under the contract's relative roundoff bounds. It reports the reconciled amount in `reserve_exhaustion_roundoff_ch2o_mg`. A demand tie or surplus retains the kernel's closing reserve. [Strict-deficit convention](W4_PROFILE_INTEGRATION_CONTRACT.md#strict-deficit-exhaustion-at-the-profile-carry-d)

## Inputs and result units

| Record | What to provide |
|---|---|
| `config` | Positive feedback capacity in mg CH₂O, the three leaf response coefficients, and modes `prescribed-absorbed` and `prescribed-daily` |
| `initial` | Day zero reserve, source leaves with fixed one-sided patch areas in m², and each internode's opening mass, age, rank, potential curve and formation cost |
| `days` | Consecutive calendar days, daily temperature in °C, requested maintenance in mg CH₂O, whole-leaf deactivations and nonoverlapping light intervals |
| `provenance` | Absolute JSON Pointers covering the numeric inputs. Each entry supplies `origin`, `confidence`, `units` and `description`. Use qualified groups or more specific child records. |

Use distinct positive biological IDs across source leaves and internodes, distinct positive internode ranks and unique patch IDs within each leaf. List each active patch exactly once per interval, with explicit absorbed PAR in µmol photons m⁻² s⁻¹ on its one-sided area basis. Unlisted hours are dark. Leaf deactivation applies before the day's light intervals and persists through the remaining horizon.

The bundle records leaf CO₂ assimilation, gross carbohydrate, paid and unpaid maintenance, net growth input, carbohydrate allocation and reserve. Internode diagnostics report structural dry matter in mg, thermal age in °C d, and dimensions in metres. Opening reserve feeds growth allocation and determines inhibition. Maintenance draws only from that day's gross carbohydrate. The CLI reports invalid scenarios and arithmetic failures before committing a bundle and stages successful output beside its destination.

The C++ entry points are in `cropsim/sim/w4_profile.hpp`. They accept caller-owned arguments and publish state by returning values. Whole-plant development, optical forcing and cultivar calibration remain separate from this prescribed research experiment. [Limits and comparison prerequisites](W4_PROFILE_INTEGRATION_CONTRACT.md#route-to-a-plant-profile-and-the-12-cases)
