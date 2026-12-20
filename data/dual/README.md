# Dual representation, protocol before the new evaluation

This is a larger synthetic preference study. Each of the 96 new scenes has
two offered actions and seven AI judgments, using the original profile order
Lutek, Edda, Branic, Wojslaw, Cichy, Halgrim, Welf. The authors saw the
profiles. Separate sessions prepare the two descriptions without access to
votes or identities. These are judgments of fictional characters.

* **Training** uses the original train, test and transfer partitions, now
  development material (48 + 20 + 24 pairs). Use only the same five known
  profiles as before, 460 votes. Validation remains the original 16 pairs
  and those five profiles (80 votes). This gives a new baseline fitted on
  the same enlarged pool as all competitors. No refit on the new test.
* **New test** has three sets of 32 pairs. Each contains four successive
  domains of eight pairs. North covers spring water, tools, books and mountains.
  East covers winter supplies, watch posts, bathing and pottery. West covers
  warmth in a storm, foraging, parcels and tournaments. Primary respondents
  are Branic and Halgrim whose votes have never entered fitting or validation
  (192 votes). Report the other five separately (480 votes).
* Use the original first-person sentence, an object or perceptual phrase,
  an abstract action description, and a combination of the last two. The
  object description contains the perceived object, source and physical
  details available in the scene. The action describes the activity, terms
  and social situation. Neither exposes the result. Shared nouns and repeated
  cues are expected. Audit cross-split exact repeats.
* Freeze MiniLM. For normalized object vector u and action vector v use
  [sqrt(w) u, sqrt(1-w) v]. Thus cosine is a weighted mean before the
  existing kernel. For the combined model select w in 0.25, 0.50, 0.75
  by minimum personalized validation Brier. Use the same regularization
  search, temperature selection and [-1,1] score mapping as the first pilot.
  The two single-channel controls are w = 1 and w = 0. Also compare the
  whole original sentence. Use the same chosen w for its common-only model.
* Primary comparison is personalized combined vs personalized action-only
  mean Brier. Positive gain is improvement. Compare to the other two controls,
  shared-only ablations, and swapping the held traits. Report accuracy
  (ties count half), results per subject area, omitted-domain ranges and
  paired resampling of the 12 domains, keeping all votes for a domain together.
  Pair counts are not counts of independent people. No deployment decision
  based on a win on only one profile or accuracy alone.
* In a separate controlled game probe, replay one negative outcome, one
  positive and a silent step from the same initial conditions. Compare
  the effect on the source, a similar description of both aspects, a
  similar object only, similar conduct only, and a distant control.
  Use the mean absolute shift from silence for a negative outcome.
  These hand-written probes diagnose transfer, not prediction accuracy.
  Subjective decisions never become experience signals automatically.
