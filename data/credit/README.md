# Paired consequence scenes

Fictional English RPG scenarios written by AI agents without access to the model's scores. Each record holds four pairs of observable descriptions (thing, activity), plus two possible observations following an adverse outcome. The probes vary the indicated aspect. The far control changes both. These are designed causal contrasts, not measured player responses.

- Development uses dev.yaml (16 scenes). The previous model and traits are frozen. Only development observations calibrate the cosine contrast threshold. One training profile, Lutek, calibrates spatial reach. The development sweep was expanded after examining development errors.
- The first evaluation uses river.yaml and forest.yaml (16 scenes each). Independent paraphrases in indirect.yaml reuse those same scenes. The order follows each original file. They do not increase the independent sample size.
- Outcome direction and probe roles are available to the scorer. The model sees only the source and an opaque key to a single observed sentence, after the experience. The oracle diagnostic forces the reference aspect.
- Every embedding comes from plain text. MiniLM version and dimension are checked offline. The three roles of information are kept separate at runtime. Queries contain no outcome. Observation IDs contain no role. Landmark ratings start at zero. A match with a landmark means the geometry was available, not that anyone supplied the answer.

## Follow-up registered after the first evaluation

The sparse control showed poor transfer outside the landmark bank. Test adding a pair of initially neutral landmarks on first contact with a new source, without supplying any probe as a landmark. Start with only development landmarks, retain the original parameters and all three decision criteria in docs/cel_pola_pl.md. Compare static sparse, first contact, and geometric coverage in advance. Use 16 fresh island scenarios and the same two held profiles, and report earlier scenarios separately as exploratory. The held observations are never used to adjust the rule.

Also replay the new scenarios in sequence with and without the current outcome from the same past. Measure the incremental influence on the two options and the far control. Report single-scene results separately from memory interference.
