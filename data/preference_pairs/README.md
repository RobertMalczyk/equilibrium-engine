# Paired preferences, first freeze

A synthetic test of whether a preference can be **learned for a situation and a
trait vector**. Each pair presents two actions at the same moment. Neither
action is the revealed outcome of the other. The question is which the NPC
prefers now. A vote for B is not an adverse event for A. There are no human
subjects or measured psychological traits.

Three separate AI writing sessions produced the three splits before fitting,
using the same seven persona descriptions and their existing trait profiles.
Their votes are judgments, not game telemetry. They share background knowledge
and a model family. The writers knew the fictional roles, while the estimator
only sees hidden text vectors and ten numeric traits. Each contiguous domain
is kept intact. Use the fixed order below for interpreting the files.

| Set | Pairs per domain | Domains in file order |
| --- | ---: | --- |
| train | 6 | social meals, land travel, lodging, jobs, market trade, ruins, debts, food preparation |
| validation | 4 | healer, orchard, gambling, clothing |
| test | 5 | boat travel, animal care, performance, wine |

The seven characters in every vote string, in order, refer to **Lutek, Edda,
Branic, Wojslaw, Cichy, Halgrim, Welf**. Omit Branic and Halgrim entirely
from training and validation. Their votes there are unused. The outer test
has 40 judgments on both unseen profiles and unseen subjects. The other
100 judgments check subject transfer for familiar profiles. Both sets share
the same 20 pairs. The profiles are new combinations of traits, not a random
sample of people. Do not count individual votes as independent experiments.

## Protocol fixed before fitting

* Build separate frozen MiniLM indexes using only the two texts. Each training
  option is a memory location. Test/validation cues are only queries. No
  hand-authored rating, manual coordinate, role, topic, option letter, identity,
  hidden outcome or future label is an input feature.
* Features are the engine's normalized kernel weights on the training bank.
  Fit a ridge regression to the difference between A and B. Use the average
  signed training vote for the shared field. For personalization learn the
  interaction of feature differences with centered traits against deviations
  from that average. Clip the resulting anchor values to [-1,1]. For comparison
  train a shared field independently and use the cosine-nearest training
  contrast (allow reversed orientation), plus a tie baseline.
* Select kernel temperature (0.035, 0.07, 0.14), common penalty (0.01, 0.1, 1)
  and trait penalty (0.01, 0.1, 1, 10) using validation mean squared error.
  Neutral mass corresponds to cosine 0.25. Map a margin d to
  p(A) = (1 + clip(d,-1,1)) / 2. This fixed score is not a calibrated probability.
  Rank by Brier loss, lower is better. Freeze all choices before evaluating
  on test. No test refit. Use a separate comparison with the same personal
  model and the traits set to the training mean.
* Report primary **mean Brier on the two held profiles** for the personalized
  and independent shared models. Also report pairwise accuracy (ties half),
  performance by domain, and discrimination on disagreements between the two
  held profiles. Swap the two profiles as a negative control.
* A separate, unscored game replay may then update one NPC from actual
  simulated outcomes through the existing tick. Use the previous trajectory
  experiment's learning parameters. No training vote enters live memory
  as a reward. No claim about human behavior follows from this benchmark.
