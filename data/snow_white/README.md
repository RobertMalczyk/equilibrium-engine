# Three visits in Little Snow White

This is a literary case study. The source is Jacob and Wilhelm Grimm,
[Śnieżka, translated by Marceli Tarnowski](https://wolnelektury.pl/katalog/lektura/sniezka.html),
particularly paragraphs 12–41 and 44–77. Descriptions are original English
paraphrases. The story is known to the experimenter and may be familiar to
the pretrained encoder. This is not a blind estimate of human predictive accuracy.

## Protocol fixed before scoring

- Use the existing fitted kernel, learning rate, half-life and the default
  zero alternative in `engine.offers.consider`. No new training or tuning.
- The main run uses text A, a synthetic background (12 memories provided by a
  separate writer without the story or the probes) and four memories based on
  earlier events in the text. All ratings are assumptions. No item-level pins.
- Score six decisions and two full refusal-to-acceptance switches, including the
  direction of the score change. Repeat with text B by another writer.
- After each of the first two visits apply the actual adverse experience from
  the story once, attached to the accepted offer. This conditions each forecast
  on the book's past. Only the matching prefix is an autonomous continuation.
  There is no update or time advance between observations within a visit.
  Earlier warnings are represented by one memory, with no extra penalty per visit.
- The main run compresses one visit interval to a single update. Repeat with
  eight idle ticks in each interval, with learning off, without the advance
  warning and with only the four text-derived memories. Compare simple constant
  decisions too. A tick represents a simulation step, not a calendar day.
- Probe the identical final state with a matched cue where the visitor keeps
  her portion without tasting. Contrast it with her eating her half. No target
  label or fictional outcome is assigned to this intervention.
- Interpret a correct acceptance separately from reproducing a change of
  mind for the right reason. Record near-zero scores and sensitivity to wording.
