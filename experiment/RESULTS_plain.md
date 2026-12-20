# Affinity embedding-geometry gate — RESULTS (variant: plain)

**Verdict (primary = `text-embedding-3-large`): NO-GO**

Pre-registered checks:
- FAIL  sign_acc 0.69 >= 0.7
- FAIL  beat_shuffled 14.6% >= 25%
- FAIL  adv_miscap 77.3% <= 30%

| model | tau | w0 | RMSE | const | shuffled | beat | sign_acc | kNN | adv_miscap | spearman |
|---|---|---|---|---|---|---|---|---|---|---|
| text-embedding-3-large | 0.1 | 0.0 | 0.497 | 0.583 | 0.582 | 14.6% | 0.69 | 0.74 | 77.3% | 0.35 |
| text-embedding-3-small | 0.15 | 0.0 | 0.490 | 0.583 | 0.582 | 15.8% | 0.76 | 0.74 | 68.2% | 0.39 |

## Adversarial pairs (text-embedding-3-large)

| pair | cos | a (val→pred) | b (val→pred) | mis-captured |
|---|---|---|---|---|
| bee | 0.56 | bee_honey (+0.3→+0.06) | bee_swarm (-0.6→-0.21) | no |
| blood | 0.49 | blood_donated (+0.3→-0.17) | blood_spilled (-0.6→-0.17) | YES |
| cat | 0.61 | cat_stray (+0.2→-0.19) | cat_plague (-0.5→-0.22) | YES |
| crown | 0.64 | crown_coronation (+0.6→-0.16) | crown_tyrant (-0.5→+0.10) | YES |
| dog | 0.46 | dog_loyal (+0.8→-0.07) | dog_rabid (-0.8→-0.24) | YES |
| fire | 0.49 | fire_hearth (+0.8→+0.05) | fire_arson (-0.8→-0.08) | no |
| gift | 0.60 | gift_kind (+0.6→-0.07) | gift_bribe (-0.4→+0.15) | YES |
| horse | 0.48 | horse_gentle (+0.6→+0.12) | horse_charging (-0.6→-0.11) | no |
| knife | 0.50 | knife_kitchen (+0.1→-0.17) | knife_throat (-0.8→-0.21) | YES |
| letter | 0.46 | letter_home (+0.7→+0.13) | letter_ransom (-0.7→-0.01) | no |
| mask | 0.56 | mask_reveler (+0.3→-0.26) | mask_robber (-0.7→-0.09) | YES |
| mushroom | 0.61 | mushroom_edible (+0.3→-0.16) | mushroom_poison (-0.7→-0.18) | YES |
| needle | 0.63 | needle_healing (+0.2→-0.36) | needle_infected (-0.7→-0.07) | YES |
| rope | 0.64 | rope_climbing (+0.2→-0.33) | rope_noose (-0.7→-0.12) | YES |
| secret | 0.68 | secret_surprise (+0.3→-0.35) | secret_betrayal (-0.7→+0.06) | YES |
| silence | 0.72 | silence_peace (+0.4→-0.14) | silence_dread (-0.5→+0.07) | YES |
| smoke | 0.66 | smoke_cooking (+0.2→-0.31) | smoke_choking (-0.6→-0.08) | YES |
| snake | 0.55 | snake_venomous (-0.7→-0.35) | snake_pet (+0.5→-0.10) | YES |
| spider2 | 0.60 | spider_garden (+0.2→-0.23) | spider_venomous (-0.7→-0.40) | YES |
| touch | 0.55 | touch_comfort (+0.5→-0.10) | touch_violation (-0.7→-0.07) | YES |
| water | 0.35 | water_spring (+0.5→+0.30) | water_flood (-0.7→-0.18) | no |
| wine | 0.66 | wine_fine (+0.6→-0.16) | wine_poisoned (-0.8→+0.00) | YES |

_Mis-captured = the blend predicts the wrong sign for at least one member (topical bleed overrode affect)._
