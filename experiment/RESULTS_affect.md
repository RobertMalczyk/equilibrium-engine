# Affinity geometry gate — RESULTS (source: affect-coords)

**Verdict (primary = `gpt-4o-mini`): GO**

Pre-registered checks:
- PASS  sign_acc 1.00 >= 0.7
- PASS  beat_shuffled 69.7% >= 25%
- PASS  adv_miscap 0.0% <= 30%

| model | tau | w0 | RMSE | const | shuffled | beat | sign_acc | kNN | adv_miscap | spearman |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-4o-mini | 0.1 | 0.0 | 0.177 | 0.583 | 0.585 | 69.7% | 1.00 | 0.99 | 0.0% | 0.76 |

## Adversarial pairs (gpt-4o-mini)

| pair | cos | a (val→pred) | b (val→pred) | mis-captured |
|---|---|---|---|---|
| bee | 0.09 | bee_honey (+0.3→+0.49) | bee_swarm (-0.6→-0.71) | no |
| blood | 0.00 | blood_donated (+0.3→+0.52) | blood_spilled (-0.6→-0.69) | no |
| cat | 0.17 | cat_stray (+0.2→+0.51) | cat_plague (-0.5→-0.70) | no |
| crown | 0.00 | crown_coronation (+0.6→+0.32) | crown_tyrant (-0.5→-0.63) | no |
| dog | 0.00 | dog_loyal (+0.8→+0.52) | dog_rabid (-0.8→-0.68) | no |
| fire | 0.00 | fire_hearth (+0.8→+0.50) | fire_arson (-0.8→-0.62) | no |
| gift | 0.00 | gift_kind (+0.6→+0.50) | gift_bribe (-0.4→-0.64) | no |
| horse | 0.00 | horse_gentle (+0.6→+0.51) | horse_charging (-0.6→-0.63) | no |
| knife | 0.37 | knife_kitchen (+0.1→+0.33) | knife_throat (-0.8→-0.62) | no |
| letter | 0.00 | letter_home (+0.7→+0.52) | letter_ransom (-0.7→-0.62) | no |
| mask | 0.00 | mask_reveler (+0.3→+0.34) | mask_robber (-0.7→-0.62) | no |
| mushroom | 0.00 | mushroom_edible (+0.3→+0.49) | mushroom_poison (-0.7→-0.70) | no |
| needle | 0.00 | needle_healing (+0.2→+0.53) | needle_infected (-0.7→-0.69) | no |
| rope | 0.00 | rope_climbing (+0.2→+0.34) | rope_noose (-0.7→-0.62) | no |
| secret | 0.00 | secret_surprise (+0.3→+0.51) | secret_betrayal (-0.7→-0.62) | no |
| silence | 0.00 | silence_peace (+0.4→+0.33) | silence_dread (-0.5→-0.63) | no |
| smoke | 0.00 | smoke_cooking (+0.2→+0.34) | smoke_choking (-0.6→-0.63) | no |
| snake | 0.22 | snake_venomous (-0.7→-0.68) | snake_pet (+0.5→+0.50) | no |
| spider2 | 0.48 | spider_garden (+0.2→+0.12) | spider_venomous (-0.7→-0.69) | no |
| touch | 0.00 | touch_comfort (+0.5→+0.53) | touch_violation (-0.7→-0.70) | no |
| water | 0.00 | water_spring (+0.5→+0.53) | water_flood (-0.7→-0.62) | no |
| wine | 0.00 | wine_fine (+0.6→+0.32) | wine_poisoned (-0.8→-0.69) | no |

_Mis-captured = the blend predicts the wrong sign for at least one member (the geometry placed opposite-valence twins too close)._
