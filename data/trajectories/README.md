# Object memory benchmark v1

The fixtures are synthetic. They test an explicit theory of how preferences might
change, with neither player data nor book passages. The main question is whether
the field predicts **change** on unseen topics better than remembering outcomes
only for the exact object. The initial text encoder is frozen. All four indexes
contain only object and memory descriptions and their vectors.

## Partition and protocol

| Split | Themes | Histories | Use |
| --- | ---: | ---: | --- |
| train | 16 | 256 | Fit rate and half-life for each kernel and control |
| validation | 6 | 96 | Select one shared kernel using field error |
| test | 8 | 128 | Evaluate the frozen choice |
| challenge | 10 stories | 10 | Separate qualitative checks written without the simulator or diary rules |

[Scene descriptions](scenes.yaml) and [challenge stories](challenge.yaml) were
authored by AI. Four sign schedules per theme and temperament include repetition,
reversal, one exception and a split-specific variation. The test variation alternates
signs. In reversal pairs the same six outcomes occur in opposite order at the same
ticks. No prefix, twin or alternate wording of an object is assigned to another split.
A control reuses another theme from the same partition. The effective sample is small
and clustered. Do not treat probes as independent respondents.

## JSONL contract

Each row holds one complete history. The model receives initial memory scores
(`anchors` keyed by text ID), `events` as [tick, object ID, signed outcome],
query `items` and probe `ticks`. The start of tick t precedes any outcome at t.
A tick lasts three simulation seconds. Probe at 0, after each of six outcomes,
then after 8 and 24 silent ticks. Reference `ratings` form a probe-by-item matrix
in [-1,1]. Column order is source, unseen related object, similar wording in
a different context, unrelated control. Roles, temperament, script and theme are
audit metadata. None enter the field. Opaque keys join to the split's frozen index.

[The diary](../../experiment/story_oracle.py) computes reference scores from
past episodes. It makes assumptions about transfer by role, recall by chapter,
conflicting testimony and salience. It never consults vectors or model outputs.
The simulator does not receive the diary's initial or subsequent ratings.

## Endpoints fixed before fitting

Minimize mean absolute error of the change from probe zero across **all** eight
subsequent probes and four items, with equal weight. Fit the field, exact-ID
memory and global response independently over the same 99 rate and half-life pairs
for each of 12 candidate kernels. On validation select the kernel minimizing
field error. Every comparison shares the resulting initial predicted ratings.
A static control predicts zero change. Also report absolute rating error, results
by role, schedule, theme and idle interval, and how many reversal pairs are
ordered correctly on the experienced object immediately after the sixth outcome.
Report ties separately. A snapshot of unordered outcomes must tie there.

For the additional stories, determine up or down only if the change exceeds 0.05
in magnitude, else stable. Report the counts for all three classes and mistakes.
No tuning on test or challenge. Once examined, both become regression fixtures.
A further claim of generalization requires a fresh holdout.

See [manifest.json](manifest.json) for file hashes and seeds. Use
`python -m experiment.trajectories` from the repository root to regenerate the
histories. Only `--embed` requires the local MiniLM cache. Making a new manifest
defines a new data freeze.
