# Affinity embedding-geometry gate — RESULTS (variant: plain)

**Verdict (primary = `text-embedding-3-large`): NO-GO**

Pre-registered checks:
- PASS  sign_acc 0.85 >= 0.7
- FAIL  beat_shuffled 24.4% >= 25%
- FAIL  adv_miscap 60.0% <= 30%

| model | tau | w0 | RMSE | const | shuffled | beat | sign_acc | kNN | adv_miscap | spearman |
|---|---|---|---|---|---|---|---|---|---|---|
| text-embedding-3-large | 0.1 | 0.0 | 0.463 | 0.614 | 0.612 | 24.4% | 0.85 | 0.83 | 60.0% | 0.44 |
| text-embedding-3-small | 0.1 | 0.0 | 0.464 | 0.614 | 0.613 | 24.3% | 0.81 | 0.83 | 60.0% | 0.46 |

## Adversarial pairs (text-embedding-3-large)

| pair | cos | a (val→pred) | b (val→pred) | mis-captured |
|---|---|---|---|---|
| bee | 0.56 | bee_honey (+0.3→+0.10) | bee_swarm (-0.6→-0.21) | no |
| dog | 0.46 | dog_loyal (+0.8→-0.04) | dog_rabid (-0.8→-0.24) | YES |
| fire | 0.49 | fire_hearth (+0.8→+0.07) | fire_arson (-0.8→-0.03) | no |
| horse | 0.48 | horse_gentle (+0.6→+0.14) | horse_charging (-0.6→-0.08) | no |
| knife | 0.50 | knife_kitchen (+0.1→-0.19) | knife_throat (-0.8→-0.18) | YES |
| letter | 0.46 | letter_home (+0.7→+0.17) | letter_ransom (-0.7→+0.07) | YES |
| mushroom | 0.61 | mushroom_edible (+0.3→-0.16) | mushroom_poison (-0.7→-0.13) | YES |
| snake | 0.55 | snake_venomous (-0.7→-0.16) | snake_pet (+0.5→-0.10) | YES |
| water | 0.35 | water_spring (+0.5→+0.35) | water_flood (-0.7→-0.14) | no |
| wine | 0.66 | wine_fine (+0.6→-0.18) | wine_poisoned (-0.8→+0.08) | YES |

_Mis-captured = the blend predicts the wrong sign for at least one member (topical bleed overrode affect)._
