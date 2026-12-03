# W4-81–84 derived-fruit numerical delivery

Agent A, 3 December 2026. Launch main was clean at 6493201195318747bd92acf636b59203e6ad2034. The coordinator remained orchestration-only: all model code, numerical scripts, tests, build registration and report generation were delegated. Nine unique Sol workers were used, with at most eight active at once and no descendants. Independent material and numerical reviews used high reasoning. Initial implementation workers used medium reasoning. Native work was serialized to one A job, at most four compilation threads; the concurrent B team owned its separate single job. No RAM drive, Unity build or depth campaign ran.

## Accepted scope

All W4-81–84 gates are accepted for bounded numerical verification of derived-fruit/1. This is an authored single-fruit model under prescribed exchange. It retains sucrose, an explicitly accessible aggregate glucose/fructose pool, anhydroglucosyl repeats and free water. Oxygen supply and carbon-dioxide venting are explicit external boundaries. Carbon, chemical water and total mass close on those constituents and transfers. Modeled D is their dry constituent mass and FW is D plus free water. These are not admitted whole-fruit laboratory assays or complete tissue composition.

| Gate | Exact delivered inputs | Independent acceptance |
| --- | --- | --- |
| W4-81 | Material d913543, boundary 2e7004c, numerical contract 3f674d0; integrated c4b62ef | High science a0f6e1c; engineering 139f436 |
| W4-82 | Reference 76eed9a, reflected oracle 749d6fd, evidence 5f0646a | High numerical 420a412; engineering 2628d80 |
| W4-83 | Joint native source 9fb08061e506f8506f208c44fc0509448b5a5e40; evidence 077ca2a | High numerical 2c0c008; final engineering 79f10fa |
| W4-84 | Report source 34b5d05; publication 2f4783b591de557c3e77b3ce417f1a4d6619c0b7 | Final science ad3c882; final engineering 645d8b2 |

[Material contract](../science/W4_DERIVED_FRUIT_MATERIAL_CONTRACT.md) · [Boundary/rate contract](../science/W4_DERIVED_FRUIT_BOUNDARY_CONTRACT.md) · [Numerical contract](../science/W4_DERIVED_FRUIT_NUMERICAL_CONTRACT.md) · [Final HTML](../../examples/research/derived_fruit/report/index.html)

The model explicitly declares effective fructose access, repeat-only end-group convention, maintenance-priority donor allocation, paired construction/growth oxidation, unmet requests and first-water-contact termination. It allows signed drying. It contains no compensating inflow, fixed dry fraction, fabricated reserve or residual stock. Exact rational ties and directed enclosures determine events before binary64 reporting. Different mathematical times can share a reported minute while retaining separate chronological rows. Some valid requests can fail numerical certification or required output representability; failures retain the last accepted checkpoint and prior artifact.

## Actual execution

The reference executed 18 authored requests: 11 completed and seven terminated at expected water contact. Independent checks covered 100 rows and 99 stock-change windows, gross accepted fluxes, separate gas transfers, 8 output-grid variants, 6 identical-forcing subdivisions, scale and unit re-expression, 11 malformed inputs and a natural late failure. The enclosing sealed oxidation fixture retained finite oxygen and carbon-dioxide inventories. Eleven focused oracle tests passed; the independently regenerated three-file evidence bundle was byte-identical.

| Exact joint 9fb08061 configuration | Actual result |
| --- | --- |
| MSVC 19.51.36263.0 Release | Full CTest 209/209; independent 100 CLI probes and 45/45 legacy tests, zero skips |
| clang-cl 23.1.7 Release | Full CTest 209/209; independent 100 CLI probes and 45/45 legacy tests, zero skips |
| MSVC Debug AddressSanitizer | Focused 22/22, no findings; both research CLIs included |
| Each of the three native builds | 18 nominal trajectories in 83 CLI invocations; 100 rows, 12 event checks and 99 conservation windows |
| Independent numerical supplements | 14 cases per build, including exact midpoint/sample ordering, tiny fluxes, nonlinear drying and subnormal contact |

All 18 raw nominal artifacts are byte-identical across the three builds. Independent readback compared 300 rows and reconstructed 297 native endpoint budgets. The Release legacy suites preserved all nine F/B/S trajectories and 1,572 hashes, 27 named-set/variant combinations, weather/checkpoint/resume behavior and daily-state contracts. Both DLLs retained all 93 export ordinal/name pairs against accepted producer 93eee1d.

The native helper uses exact rationals and directed 544-bit dyadic bounds with explicit elementary-function remainder bounds. The declaration adds header-only Boost Multiprecision through the existing registry baseline d7174ea7ca8398c3aa270ce7d8e48470913fd71b. Final builds used Boost 1.92.0 in a private installation. The actual VS-bundled vcpkg client, toolchain paths, versions, package status and hashes are recorded in the build receipts. Earlier scratch arithmetic checks used existing PCL Boost 1.87 and are not represented as the final build dependency.

[Reference verification](../science/W4_DERIVED_FRUIT_REFERENCE_VERIFICATION.md) · [Native verification and commands](../science/W4_DERIVED_FRUIT_NATIVE_VERIFICATION.md) · [Native numerical review](../science/W4_DERIVED_FRUIT_NATIVE_NUMERICAL_REVIEW.md) · [Native engineering review](../science/W4_DERIVED_FRUIT_NATIVE_ENGINEERING_REVIEW.md)

## Frozen publication and reproducibility

| Final report artifact | SHA-256 |
| --- | --- |
| index.html | a11ca63de86db39389cc65fdcefec5fb0172dee222a0c20866b17b231b5bb934 |
| manifest.json | 67f1eab1691cd559c0b88850d317accdd008324b73f7391b55111f134ee9ce9a |
| outputs.json | e32c2d2e801c1f7680c799c8fd0964943e16724a5bb035401b82bb3383e11cee |

The report contains 34 charts, 396 plotted point pairs, reference and native C/W/D/FW budgets, event certificates, signed gas/reservoir accounting and deliberate failure results. Reviewers checked all 37 publication input pins and 50 HTML links. Fresh output reproduced the canonical bytes. Seventeen focused report tests passed; one file-symlink creation test was unavailable under this Windows account. Actual Windows junction, hardlink, alias and publication-race checks ran successfully. The numerical source and evidence did not change during the report presentation/console corrections.

Run from the repository root with the project Python. Git and the pinned source history are required. The report check is read-only and the fresh output must not already exist:

    python -B -m research.wave4.derived_fruit.report --check
    python -B -m research.wave4.derived_fruit.report --output NEW_PHYSICAL_PATH.html

The default Windows console now handles the real Hungarian project path by escaping characters unsupported by the active console encoding. Both CP1252 and strict ASCII checks, fresh Unicode filenames and no-clobber refusal passed. Root reran the actual E:/cropsim command successfully and regenerated the final HTML hash above.

[Usage and exact private executable paths](../../examples/research/derived_fruit/README.md) · [Report reproduction](../science/W4_DERIVED_FRUIT_REPORT.md) · [Final science review](../science/W4_DERIVED_FRUIT_REPORT_SCIENCE_REVIEW.md) · [Final engineering review](../science/W4_DERIVED_FRUIT_REPORT_ENGINEERING_REVIEW.md)

## Integration, B disposition and retained limits

Original source, test, evidence and review commits are retained as main ancestors. The original shared-registration commits were also merged with an unchanged tree after the tested candidate was integrated. Main production/build/native-test inputs match tested source 9fb08061; later revisions add documentation, evidence and report tooling. Main's final pointer and root checks are recorded in E:/cropsim_coordination/derived-fruit-status.md.

Agent B's reviewed delivery cebe499 is integrated, including revised source 05bb46b and its report. W4-85–88 are accepted for prescribed finite inventory/event replay and retained capacity diagnosis. The joint matrix exercised both registered commands. Eventual capacity 64 and dated issued limits 48/61/52 remain distinct; no default fruit-slot inflation or cultivar-history reconstruction occurred. [B handoff](W4_DEVELOPMENT_TOPOLOGY.md)

All 23 registered empirical cohorts remain exposed, with zero new blind cohorts. Numerical conservation is not empirical validation. Original W4-75, W4-77–80, BIO, A2-014, Twiggy paired-internode and exact-publication-run holds are unchanged. Endogenous hydraulics/turgor, cell expansion, complete biochemistry/composition, cultivar inference and whole-plant/module coupling remain outside derived-fruit/1.

F/B/S, old native physiology, C ABI, saved runs, Unity, accepted Research source 061f513, producer 93eee1d and rollback a18507a are preserved. No installed binary or release package was replaced. Preserve every worktree and ignored build/log/evidence directory, including failed build and superseded report receipts. Private final builds and logs reside under E:/cropsim_wt/derived-fruit-native-candidate/out/; other independent receipts remain in their review worktrees.

## Final coordinator receipt

Independent delivery review aa068ea accepted status revision c4a6438: all 80 pre-existing subtask records retain their launch values; the final total is 71 accepted, 13 held and four planned. It verified the exact v2.3 archive, 456 native/build/test/data paths against tested source 9fb08061, 1,135 protected launch entries, original ancestry and delivery links. [Delivery/status review](../science/W4_DERIVED_FRUIT_DELIVERY_REVIEW.md)

Root ran the integrated main CLI harness successfully (18 trajectories / 83 invocations), verified the report from the actual Hungarian-path main checkout using the default Windows console, and regenerated the final HTML SHA-256 a11ca63de86db39389cc65fdcefec5fb0172dee222a0c20866b17b231b5bb934. Read-only report and generated-roadmap checks passed. Later changes are documentation/receipts only; tested native inputs remain identical. The final A inbox receipt closes the external pointer item noted in the review and records the clean main revision. All delegated jobs and native/Unity/campaign workload ownership are released.