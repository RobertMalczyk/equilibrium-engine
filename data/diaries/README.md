# A small historical diary and letter study

This convenience sample is hand selected by AI from public historical sources.
Each YAML file identifies the primary text. Dates refer to the entry or letter,
sometimes a recollection of an earlier event. At most one observation per date.
Cues are short English paraphrases of the situation with the response omitted.
`evidence` is a separate annotation justifying the score. No quotation corpus is
stored. The data are neither representative nor clinical personality labels.

An `appraisal` is a favorable (+1) or adverse (−1) evaluation by the writer.
A `choice` is documented voluntary uptake (+1) or refusal (−1) of the stated
option. Shared judgments and choices are included when indicated in the evidence.
Mere presence, silence and inferred alternatives do not count as preferences.
The tasks are scored separately. A person can dislike something they did.

## Protocol fixed before scoring

1. Hold out each writer in turn. Use **only appraisals** of the remaining writers
   to fit the shared field. Pick the kernel temperature by holding out one further
   writer at a time in this training pool and minimizing mean per-writer Brier
   score on that writer's appraisals. Ties prefer the wider kernel. Candidates
   are 0.035, 0.10 and 0.25, with neutral weight corresponding to cosine 0.25.
   Freeze the existing MiniLM encoder. Only the cue is embedded. No names,
   dates, evidence, reactions or kind metadata go to the encoder.
2. Personalize the held-out writer with their **first five appraisals**.
   Predict all later appraisals and, separately, choices dated after that cutoff.
   Earlier choices are unused. No subsequent answer is fed back. This is a
   test of transfer to another writer and forward prediction within their
   diary. It is not a forecast across historical eras.
3. Map signed valence to support p=(1+v)/2. The primary metric is squared error
   against a binary label (Brier score), averaged within writer and then across
   writers. Smaller is better. These scores are not calibrated probabilities.
   Accuracy uses p>0.5. Report pooled counts and minority-class behavior too.
4. Compare the training proportion, that proportion averaged with the writer's
   five-example proportion, the shared field, the shared field with a personal
   offset, and the shared field with local personalization. The offset is half
   the mean difference between the writer's five binary responses and the
   corresponding shared predictions. Local personalization adds half a second
   field's estimate of these same residuals at the query. Clip both to [0,1].
   The shrinkage of one half is fixed. No hyperparameters are fitted to choices.
5. Primary contrast is local personalization versus the shared field on
   later appraisals. Also compare against the offset and a negative control.
   Average loss over all distinct permutations of the writer's first five
   answers, preserving their positivity rate and cues, including the actual
   assignment. Compare gains by writer. Later choices are an exploratory test
   of whether preference transfers to behavior. Do not equate decisions with
   experienced rewards or inferred differences with measured psychological traits.

The embedding index is prefilled from all cues because the frozen encoder
operates on one text at a time. Only training anchors and the individual prefix
can contribute to a forecast. Changing the texts requires an offline rebuild.

## Reproduction and follow-up

Run `python -m experiment.diary_data` to validate the source rows and index.
Run `python -m eval.diary_pilot` from the checkout to regenerate
[`diary_results.json`](../../eval/diary_results.json) without downloading any
models. The optional `python -m experiment.diary_data --embed` requires the
pinned model in the local cache.

After inspecting the main results we added three exploratory diagnostics.
None changes the original fit. We compare positive-negative pairs within each
writer (ties count half), show the three fixed temperatures on appraisals,
and replay the engine's live learning on an independent copy of the shared
field. Only that last copy sees new appraisals, always *after* forecasting.
One update per appraisal, half-life 30 updates and rate 0.5. Choices have no
effect. See the [Polish report](../../docs/dzienniki_pl.md) for limitations.
