# Affinity embedding-geometry gate — RESULTS (variant: rich)

**Verdict (primary = `text-embedding-3-large`): GO**

Pre-registered checks:
- PASS  sign_acc 0.94 >= 0.7
- PASS  beat_shuffled 39.9% >= 25%
- PASS  adv_miscap 30.0% <= 30%

| model | tau | w0 | RMSE | const | shuffled | beat | sign_acc | kNN | adv_miscap | spearman |
|---|---|---|---|---|---|---|---|---|---|---|
| text-embedding-3-large | 0.1 | 0.0 | 0.369 | 0.614 | 0.614 | 39.9% | 0.94 | 0.89 | 30.0% | 0.57 |
| text-embedding-3-small | 0.1 | 0.0 | 0.365 | 0.614 | 0.614 | 40.6% | 0.94 | 0.89 | 30.0% | 0.58 |

## Adversarial pairs (text-embedding-3-large)

| pair | cos | a (val→pred) | b (val→pred) | mis-captured |
|---|---|---|---|---|
| bee | 0.48 | bee_honey (+0.3→+0.35) | bee_swarm (-0.6→-0.29) | no |
| dog | 0.46 | dog_loyal (+0.8→+0.07) | dog_rabid (-0.8→-0.29) | no |
| fire | 0.42 | fire_hearth (+0.8→+0.22) | fire_arson (-0.8→-0.19) | no |
| horse | 0.45 | horse_gentle (+0.6→+0.16) | horse_charging (-0.6→-0.19) | no |
| knife | 0.50 | knife_kitchen (+0.1→-0.14) | knife_throat (-0.8→-0.24) | YES |
| letter | 0.42 | letter_home (+0.7→+0.30) | letter_ransom (-0.7→-0.05) | no |
| mushroom | 0.57 | mushroom_edible (+0.3→-0.04) | mushroom_poison (-0.7→-0.26) | YES |
| snake | 0.55 | snake_venomous (-0.7→-0.18) | snake_pet (+0.5→-0.14) | YES |
| water | 0.33 | water_spring (+0.5→+0.40) | water_flood (-0.7→-0.25) | no |
| wine | 0.50 | wine_fine (+0.6→+0.19) | wine_poisoned (-0.8→-0.22) | no |

_Mis-captured = the blend predicts the wrong sign for at least one member (topical bleed overrode affect)._
