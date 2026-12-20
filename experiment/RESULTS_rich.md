# Affinity embedding-geometry gate — RESULTS (variant: rich)

**Verdict (primary = `text-embedding-3-large`): NO-GO**

Pre-registered checks:
- PASS  sign_acc 0.83 >= 0.7
- PASS  beat_shuffled 35.6% >= 25%
- FAIL  adv_miscap 54.5% <= 30%

| model | tau | w0 | RMSE | const | shuffled | beat | sign_acc | kNN | adv_miscap | spearman |
|---|---|---|---|---|---|---|---|---|---|---|
| text-embedding-3-large | 0.1 | 0.0 | 0.374 | 0.583 | 0.581 | 35.6% | 0.83 | 0.81 | 54.5% | 0.55 |
| text-embedding-3-small | 0.1 | 0.0 | 0.374 | 0.583 | 0.581 | 35.6% | 0.85 | 0.80 | 50.0% | 0.55 |

## Adversarial pairs (text-embedding-3-large)

| pair | cos | a (val→pred) | b (val→pred) | mis-captured |
|---|---|---|---|---|
| bee | 0.48 | bee_honey (+0.3→+0.31) | bee_swarm (-0.6→-0.29) | no |
| blood | 0.48 | blood_donated (+0.3→-0.13) | blood_spilled (-0.6→-0.30) | YES |
| cat | 0.48 | cat_stray (+0.2→-0.15) | cat_plague (-0.5→-0.50) | YES |
| crown | 0.59 | crown_coronation (+0.6→+0.07) | crown_tyrant (-0.5→-0.10) | no |
| dog | 0.46 | dog_loyal (+0.8→+0.06) | dog_rabid (-0.8→-0.32) | no |
| fire | 0.42 | fire_hearth (+0.8→+0.19) | fire_arson (-0.8→-0.24) | no |
| gift | 0.53 | gift_kind (+0.6→+0.19) | gift_bribe (-0.4→+0.01) | YES |
| horse | 0.45 | horse_gentle (+0.6→+0.14) | horse_charging (-0.6→-0.22) | no |
| knife | 0.50 | knife_kitchen (+0.1→-0.14) | knife_throat (-0.8→-0.29) | YES |
| letter | 0.42 | letter_home (+0.7→+0.26) | letter_ransom (-0.7→-0.12) | no |
| mask | 0.45 | mask_reveler (+0.3→-0.10) | mask_robber (-0.7→-0.23) | YES |
| mushroom | 0.57 | mushroom_edible (+0.3→-0.03) | mushroom_poison (-0.7→-0.28) | YES |
| needle | 0.47 | needle_healing (+0.2→-0.21) | needle_infected (-0.7→-0.33) | YES |
| rope | 0.55 | rope_climbing (+0.2→-0.19) | rope_noose (-0.7→-0.27) | YES |
| secret | 0.57 | secret_surprise (+0.3→-0.02) | secret_betrayal (-0.7→-0.06) | YES |
| silence | 0.57 | silence_peace (+0.4→+0.16) | silence_dread (-0.5→-0.14) | no |
| smoke | 0.57 | smoke_cooking (+0.2→-0.08) | smoke_choking (-0.6→-0.26) | YES |
| snake | 0.55 | snake_venomous (-0.7→-0.32) | snake_pet (+0.5→-0.14) | YES |
| spider2 | 0.52 | spider_garden (+0.2→-0.17) | spider_venomous (-0.7→-0.48) | YES |
| touch | 0.43 | touch_comfort (+0.5→+0.18) | touch_violation (-0.7→-0.30) | no |
| water | 0.33 | water_spring (+0.5→+0.36) | water_flood (-0.7→-0.27) | no |
| wine | 0.50 | wine_fine (+0.6→+0.17) | wine_poisoned (-0.8→-0.26) | no |

_Mis-captured = the blend predicts the wrong sign for at least one member (topical bleed overrode affect)._
