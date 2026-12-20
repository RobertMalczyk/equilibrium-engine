# Live affinity

The field has two layers. The demo loads a [prebuilt semantic index](affinity_build.md).
The world supplies the same geometry to every NPC. Anchor setpoints belong to the persona configuration.
The current value of each anchor belongs to one NPC. The optional `affinity_field.learning` block enables
this memory. A static field and an absent field keep their previous read paths.

## Tick contract

1. The world reports what happened. The optional `learning.outcomes` table maps event types
   to signed outcomes in [−1, 1]. An explicit `RawEvent.context["affinity_experience"]`
   overrides that table for one event, even when zero.
   Multiply it by raw event intensity and optional `context.affinity_impact` (both
   in [0, 1], default 1) to get signal s. Impact scales only object learning.
   Omit the outcome for an offer,
   an observation or a neutral meal. Use `item` for the entity, or `context.object_id` for a
   specific activity object. The latter takes precedence for credit. Send outcomes only for events
   that happened. The engine cannot infer a poisoned meal from its nutritional value.
2. Read all events against one snapshot. Hand entries in `affinities` have priority and are
   excluded from learning. Missing coordinates yield neutral and receive no credit. The mapper and
   target filter read the same memory. A generated static `baseline` is a cache, never a hand entry.
3. Relax once per tick, including idle ticks. Assign credit from *all* eligible raw outcomes.
   Commit the new memory beside the state update. The first possible effect is on the next tick.

```text
d       = 2 ** (−dt / half_life)
relaxed = authored + d * (current − authored)
k_ia    = exp((cos_i,a − 1) / tau)
w_ia    = k_ia / (w0 + sum_b k_ib)
c_ia    = rate * w_ia * abs(s_i) / max(1, sum_j abs(s_j))
next_a  = (1 − sum_i c_ia) * relaxed_a + sum_i c_ia * sign(s_i)
```

This is the exogenous T1 topology from [the design notes](affinity_auto_fill_findings.md).
The convex update replaces the proposed constant additive deposit. It allows a memorable single
event even with slow forgetting. For a fixed input sequence, the memory coefficient is
`d * (1 − sum_i c_ia)` in [0, d]. Every weight is nonnegative, their sum per anchor is at most
one, and all targets are in [−1, 1]. This bounds the result before clamping. The memory reads
neither the primary event election nor the NPC's state. Its Jacobian with respect to the inner
states is zero. This argument assumes the world supplies the same events to both runs.

Half-life uses the same base seconds and `tick.time_scale` as the other half-lives. It leaves
the engine's tick duration unchanged. `rate` in [0, 1] is the maximum share of one anchor
replaced by experiences in a tick. The geometry, temperature and neutral mass stay fixed.

## Optional gate for the object field

Set `affinity_field.learning.impact` to a mapping with `threshold` in (0, 1]
and a positive `half_life` in the same time units as the existing field.
Without that block, the original continuous update above applies. The gate
is for the object field only. See the [interactive example and tuning notes](impact_pl.md).

Strong signals with `abs(s) >= threshold` take the immediate path. Weaker
ones contribute signed semantic shares to a separate pending value per anchor.
Each step, including an idle step, first decays that value by
`2 ** (-dt / impact.half_life)` and adds the sum of weak contributions for
the current tick. Once its absolute value reaches the threshold, that anchor
emits the accumulated signed pulse clipped to [-1, 1] and resets to zero.
Other anchors retain their own traces. Direct signals bypass this accumulator.

On an anchor with a release, include its pulse once alongside the weighted
direct impulses in the update above. The denominator becomes
`max(1, sum(abs(direct signals)) + abs(local pulse))`. Pending evidence
alone never changes the normalizer. Existing preferences still decay on
every step. For gated updates outside the simulation use `advance_impact`
with both state maps. Its outputs are values, pending and released pulses.

For exact memory continuation pass both unrounded maps as overrides to
`init_runtime` using keys `affinity_values` and `affinity_pending`. Missing
pending data starts at zero. The optional trace `affinity.impact` contains
the pending maps before and after the step, the threshold, the decay,
the indices of direct experiences and a sparse map of released pulses.
The debug trace is rounded and should not be used as save data.

## An offer before its outcome

The optional [offer API](../engine/offers.py) is a read-only decision at the
game boundary. Pass a key for what the NPC can perceive. Keep the actual contents
in world state. Use the same key for indistinguishable offers. One description
can activate several memories of opposite signs. The game decides when to
present an offer. The regular reactive selector still runs on actual events.

```python
from engine.offers import consider
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from eval.cup_demo import setup

rt = init_runtime(setup()[0])
offer = consider(rt, "c2")  # value of declining defaults to zero
if offer.accepted:
    tick(rt, 0, RawEvent(type="food_given", t=0, item=offer.item, source="marta"))
    # In a game the world would supply the experienced outcome at this point.
    tick(rt, 1, offer.outcome(1, -1))
else:
    tick(rt, 0)
    tick(rt, 1)
```

`offer.evidence` preserves signed contributions at the time of the decision.
`offer.outcome(t, signal, impact=0.2)` credits the original perception even if the feedback arrives
later. A refusal has no experienced outcome and the method rejects feedback
for it. The game owns scheduling and should deliver an outcome once. Hand-authored
entries in `affinities` still override the field and receive no field updates.

## People and first impressions

`people_field` is an optional second vocabulary using the same kernel. Provide coordinates for
agent IDs and one sparse `values` map per anchor. Its dimensions are trust, respect and resentment,
all in [0, 1]. Missing components mean zero. One set of normalized weights blends all three.
At the first event from a new source, seed its relation before perception using the old field.
Existing relations take precedence. Subsequent interactions follow the engine's relation equations.

For learning, map raw event types to signed strengths **per dimension** in
`people_field.learning.outcomes`. Positive evidence targets one, negative evidence targets zero.
An omitted component only decays. A raw event can teach the field about a known person too.
All strangers first encountered on the same tick see the same start-of-tick priors. An event
must carry a source with a coordinate. The object outcome on a meal is separate from the giver.
Take care with double counting when the same event also has a direct relation gain.

The default weight of the persistent prior is zero. Set `people_field.prior_weight` in [0, 1]
to also draw known relations toward the current first impression as they naturally decay.
This option applies to every known person with coordinates, including authored relations.
The resting value becomes `(1 − weight) * setpoint + weight * impression[n]`. The relation
retains its existing decay and event gains. The extra path is one-way from category memory
to the relation. The diagonal retention coefficients stay unchanged.

## Integrating a game

Run this example from the repository root with PyYAML installed.

```python
from pathlib import Path
import yaml
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.semantic import load_index
from engine.simulation import tick, run_scenario
from engine.yaml_io import load_persona, load_scenario

def overlay(name):
    return yaml.safe_load(Path(f"data/affinity/{name}.yaml").read_text(encoding="utf-8"))

index = load_index("data/affinity/world.minilm.json")
print(index.neighbors("stew"))
profile = overlay("inn") | overlay("people")
cfg = load_persona("data/personas/lutek.yaml", "calibration/defaults.yaml",
                   param_overrides=index.overlay(profile))
rt = init_runtime(cfg)
tick(rt, 0, RawEvent(t=0, type="food_given", item="stew", source="marta",
                     context={"affinity_experience": -1}))
print(rt.explain_affinity("soup"))
tick(rt, 1, RawEvent(t=1, type="insult", source="bruno"))
print(rt.first_impression("aleks"))

# Independent replay. A type-based outcome arrives three ticks after the meal.
other, trace = run_scenario(cfg, load_scenario("data/affinity/delayed.yaml"))
print(trace.ticks[3].to_dict()["affinity"])
```

Call `tick` once per time step, including empty steps. Its integer `t` labels a step and does
not fast-forward memory. Supply all events at that time in one list. For a delayed outcome carry
the responsible item or source ID explicitly, and report a given consequence only once.
The demo's `food_poisoning` event updates memory only. Any health damage belongs to the game.

For activity selection, query `rt.affinity(object_id)` alongside novelty and availability. The engine
already uses the lookup for meals. A game adapter can send an activity outcome after completion.
The API leaves selection of game-specific objects to the world.

To copy just the learned preferences into a new encounter, pass the unrounded maps as
`init_runtime(cfg, {"affinity_values": rt.affinity_values, "people_values": rt.people_values})`.
Use the same geometry and anchor names. This transfers category memory only. For a full replay,
keep the starting configuration, overrides, all raw events and tick count, including idle ticks.
The diagnostic JSON rounds numbers. Its `affinity` and `people_field` entries show the change and
the per-anchor credit of each outcome. `rt.explain_affinity(id)` exposes authored and current
values. `rt.first_impression(id)` always reports the category prediction, even after meeting
the person. `rt.relations[id]` holds the individual relationship.
