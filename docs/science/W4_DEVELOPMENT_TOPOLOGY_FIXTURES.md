# W4-86 hand-derived topology and lifecycle fixtures

All scenarios in this suite use authored synthetic inputs [D]. Counts are positions or fruit per plant. Days are integer scenario offsets. The choices of positions, opening stock and event dates serve software verification of a prescribed history. A cultivar, an observed trial or a fitted phenology model supplies none of these inputs.

## Branched inventory with complete opening history

The main shoot carries nodes `n1` and `n2`, which carry trusses `a` and `b`. A lateral shoot attaches to `n2` and carries node `n3` with truss `c`. The declared capacities are 5, 3 and 2. Positions are `a1`–`a5`, `b1`–`b3` and `c1`–`c2`. The complete pre-run history makes the main shoot, `n1` and `a` appear, and makes `a1` appear and abort before set, brings `a2` to ripe, sets and removes `a3`, and leaves `a4` in bud. At the opening, one fruit is standing and two have set over the full history.

The day 3 events shed `a2`, bring `a4` to anthesis and set, and make `a5` appear, reach anthesis and set. The main shoot's second node and truss `b` also appear. Day 4 makes the lateral shoot, its node and truss `c` appear, sets `b1` and `c1`, makes `b2` a flower, aborts `a4` after set and ripens `a5`. Day 5 harvests `a5`, removes `c1`, ripens `b1`, sets `b2` and aborts `b3` in bud. No events occur on days 6 and 7. Position `c2` stays planned throughout. Appearance, anthesis and set on the same day follow their declared order and probe same-day parent and lifecycle sequencing.

| State at checkpoint | Opening | Day 3 | Day 4 | Day 5 | Days 6–7 |
| --- | --- | --- | --- | --- | --- |
| Appeared positions | 4 | 5 | 8 | 9 | 9 |
| Never-issued positions, including unappeared positions | 8 | 6 | 4 | 3 | 3 |
| Bud | a4 | ∅ | ∅ | ∅ | ∅ |
| Flower | ∅ | ∅ | b2 | ∅ | ∅ |
| Floral abortion, cumulative | a1 | a1 | a1 | a1, b3 | a1, b3 |
| Attached green | ∅ | a4, a5 | b1, c1 | b2 | b2 |
| Attached ripe | a2 | ∅ | a5 | b1 | b1 |
| Post-set abortion, cumulative | ∅ | ∅ | a4 | a4 | a4 |
| Shedding, cumulative | ∅ | a2 | a2 | a2 | a2 |
| Removal, cumulative | a3 | a3 | a3 | a3, c1 | a3, c1 |
| Harvest, cumulative | ∅ | ∅ | ∅ | a5 | a5 |
| Full-history set | 2 | 4 | 6 | 7 | 7 |
| Run set | 0 | 2 | 4 | 5 | 5 |
| Run post-set exits | 0 | 1 | 2 | 4 | 4 |

At the last checkpoint, the lifetime equation is `7 = 1 green + 1 ripe + 1 abortion + 1 shed + 2 removed + 1 harvested`. The independent run account is `1 opening standing + 5 run sets = 2 standing + 4 run exits`. One historical removal accounts for the difference between four run exits and five full-history exits. The scenario contains a different fruit identity in each terminal category. Pre-set abortion occupies a position without issuing a fruit.

## Partial opening inventory

A single shoot, node and truss have eight planned positions. Opening describes seven positions: `p1` unknown, `p2` bud, `p3` floral aborted, `p4` attached green, `p5` attached ripe, `p6` historically harvested and `p7` flowering. Position `p8` remains planned. Day 7 ripens `p4`, harvests `p5`, sets `p7` and aborts `p2` in bud. Day 8 harvests `p7` while green. Day 9 adds no events. The final attached inventory is ripe `{p4}`. The exits are the ripe harvest of `p5` and the green harvest of `p7`, so `2 opening standing + 1 run set = 1 standing + 2 run exits`. One confirmed historical harvest, `p6`, is recorded at opening. Opening shows six known appeared positions, one unknown position and one planned position. At closing four set identities are known and the complete lifetime total is unknown. A separate rejected case targets the frozen unknown state of `p1`.

## Matched unbranched controls

Each control has one shoot, one node, one truss and three appeared positions `p1`, `p2`, `p3`. All three reach anthesis. In the first control `p1` sets and remains attached. The second retains `p1` and `p2` after set. The third sets those same two positions then removes `p1`. The end-of-run comparisons isolate issuance and retention with the declared capacity and appearance inventory fixed.

| Control | Capacity | Appeared | Set IDs | Standing IDs | Exit IDs |
| --- | --- | --- | --- | --- | --- | --- |
| One set | 3 | 3 | p1 | p1 | ∅ |
| Two retained | 3 | 3 | p1, p2 | p1, p2 | ∅ |
| One removed | 3 | 3 | p1, p2 | p2 | p1 |

## Synthetic capacity beyond 64

One unbranched shoot has five nodes with truss capacities of `17` each. The 85 position IDs are explicitly declared. A prescribed appearance, anthesis and set schedule for all positions reaches `85` appeared, `85` lifetime set and `85` attached green at closing, with zero post-set exits. This checks an inventory above the transferred Twiggy capacity of 64. Every count and date is an authored example.

## Rejection and replay design

Mutations of the hand-authored inputs isolate duplicate IDs and repeated transitions, dangling graph edges or targets, a cycle through shoot attachment, parent-after-child appearance, a child with missing opening parents, invalid complete opening assertions, a second terminal outcome, a later set after abortion or removal, and unsupported or fractional event days. Other probes exercise unknown or wrong-kind targets, conflicting ties, malformed JSON and missing required fields, out-of-window events and undeclared position IDs, version rejection, and inputs above selected hard resource limits. A late state conflict follows valid earlier events in the atomicity probe. Source-order permutations of otherwise identical events check canonical replay where the contract permits order independence. The inventory checker will use reported disjoint state membership, independent set arithmetic, and these hand-authored checkpoints.

## Boundary clock and replay

`boundary-clock` declares a root shoot and zero positions. Its single event appears on day `4095` at ordinal `32767`, the largest admitted values. The opening state has no appeared organs, the single daily row has one appeared shoot and all fruit counters stay zero. The rejected day and order cases move just one value above its limit.

The `branched-complete` source deliberately reverses its opening and run event arrays and position inventory. It also supplies provenance records and derived evidence references out of their canonical order. Numeric `(day, order)` controls events. Bytewise ID order controls result inventory and provenance arrays, including a derived record's input references. The reporter can replay each scenario from identical input bytes and check output determinism, then permute input arrays and compare the parsed result against the same oracle.

## Fixture files and verification

Each `*.scenario.json` contains the authored schedule. Its `*.oracle.json` contains exact appeared structural IDs and exact position membership by state at the opening and every closing day. Unlisted positions are planned. Consecutive identical checkpoints share a `days` entry. Each oracle also specifies the before/after states of every ledger event by ID. The checker joins these expectations to scenario events, compares reported row order and values, projects the reported state rows by identity and computes independent inventory totals from the hand-derived sets. [Contract](W4_DEVELOPMENT_TOPOLOGY_CONTRACT.md) · [Fixture directory](../../examples/research/development_topology/) · [Source hashes](../../examples/research/development_topology/SHA256SUMS) · [Checker](../../research/wave4/development_topology/check_inventory.py)

From the repository root, verify an already produced branched result with this command. Substitute the corresponding case basename and result path for the other six fixtures.

```powershell
python -B research/wave4/development_topology/check_inventory.py `
    examples/research/development_topology/branched-complete.scenario.json `
    examples/research/development_topology/branched-complete.oracle.json `
    path/to/branched-complete-result.json
```

Generate the 50 rejected inputs into a fresh scratch directory with the following command. The manifest records the contract context of each failure. Two cases flag a late invalid transition for checking that failed invocations preserve an existing result and leave an absent destination absent. The above-limit cases probe declared position count, combined opening and run event count, integer domain, nesting depth and input bytes. The event-row ceiling of 32,768 is a parser resource limit. The organ bounds and at most five transitions per position give an upper bound of `256 + 2,048 + 2,048 + 4,096 × 5 = 24,832` legal transitions. [Negative case manifest](../../examples/research/development_topology/invalid-cases.json)

```powershell
python -B examples/research/development_topology/materialize_invalid.py path/to/new-scratch-directory
```
