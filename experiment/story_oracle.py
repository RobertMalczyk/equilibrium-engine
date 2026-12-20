"""Synthetic story judgments from an NPC's diary.

These are authored expectations for a controlled experiment. The numbers below
express storytelling choices and have no empirical claim about human behavior.
Every query rereads the episodes from scratch. No previous rating is an input.
"""

from math import tanh

# A cautious narrator dwells on bad encounters and remembers for longer.
# A curious narrator is quicker to move on and gives happy surprises extra weight.
# Each tuple gives ticks per chapter and the sign of the more salient experience.
_TEMPERAMENT = {"cautious": (8, -1), "curious": (4, 1)}
_RECALL = (1.0, 0.5, 0.25, 0.125)  # fresh, recent, distant, fragmentary

# How much of the verdict on the original activity carries over? A shared name
# in a different circumstance is a weak reminder. Unrelated activities are controls.
_TRANSFER = {"source": 1.0, "near": 0.55, "contrast": 0.05, "far": 0.0}


def reaction(
    prior: float,
    role: str,
    observations: list[tuple[int, float]],
    now: int,
    temperament: str,
) -> float:
    """Rate the queried activity at the start of tick now, using source episodes only.

    An episode from the preceding tick is fresh. Zero signals leave no memory.
    A chapter is a fixed interval counted backwards from the query.
    """
    chapter, salient_sign = _TEMPERAMENT[temperament]
    transfer = _TRANSFER[role]
    if not transfer or not observations:
        return prior

    # Read newest first. Two consecutive clear experiences of the same kind
    # make earlier contradictory anecdotes less convincing. One exception
    # alone cannot reverse the interpretation of the entire diary.
    recent = []
    verdict = 0.0
    for tick, signal in sorted(observations, reverse=True):
        age = now - 1 - tick
        if age < 0 or signal == 0:
            continue
        band = age // chapter
        if band >= len(_RECALL):
            break
        vote = signal * _RECALL[band]
        if signal * salient_sign > 0:
            vote *= 1.5
        if len(recent) < 2:
            if abs(signal) >= 0.5:
                recent.append(signal)
        elif all(signal * other < 0 for other in recent):
            vote *= 0.5
        verdict += vote

    # Three net full-strength votes make a convincing case. Further repetitions
    # have diminishing impact. Move a fraction of the remaining distance from
    # the query's own prior toward strong liking or aversion.
    conviction = tanh(abs(verdict) / 3.0)
    endpoint = 1.0 if verdict > 0 else -1.0
    return prior + transfer * conviction * (endpoint - prior)
