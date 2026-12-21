"""Assemble distinct WordNet meanings and a separate set of perceived scenes."""

import hashlib
import re
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/atlas"
FILES = {
    "wordnet.zip": "cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59",
    "count_1w.txt": "51df159fd3de12b20e403c108f526e96dbd723d9cabdd5f17955cdc16059e690",
    "glasgow.csv": "30d7776eed9219767f8a6aabdf95d7120cd050ddeab431acef13d435807bbc39",
}
LIMIT = {"food": 1050, "place": 1100, "look": 650, "role": 700, "act": 1500}
# Require descendants of concrete concepts instead of taking all person/location words.
ROOTS = {
    "place": "building room workplace shelter establishment public_square road path geological_formation body_of_water forest park garden farm harbor bridge cave graveyard settlement town village district island shore wilderness field marketplace facility",
    "look": "clothing garment footwear headdress hairdo facial_hair jewelry armor mask facial_expression gesture hair_style hairstyle makeup badge tattoo adornment",
    "role": "skilled_worker craftsman laborer worker musician performer merchant trader professional soldier sailor farmer artist leader cook traveler relative guest",
}
BLOCK = re.compile(
    r"\b(?:vulgar|derogatory|offensive|slang|obscene|sexual|sex|racial|prostitute|genitals|slur|insulting|ethnic|homosexual|pornographic|penis|vagina|blacks|whites|euphemism|disparaging|pejorative|a native|a member of|surname|obsolete)\b",
    re.I,
)
CORE = {
    "place": "tavern inn bar pub marketplace market bakery dungeon castle forest meadow orchard village harbor cave cellar well river lake waterfall garden palace shrine stable temple cemetery church school house home hut cottage prison bridge beach swamp mountain valley hospital kitchen forge smithy vineyard woodland mine camp campsite graveyard alley barn palace harbor tower road farm windmill mill chapel sea cliffs cliff bay coast desert jungle marsh gallows courtyard attic shipyard seashore island ruins fortress shop arena theater library hotel waterfall pasture",
    "role": "blacksmith bard sailor merchant butcher baker innkeeper jester soldier thief knight ranger monk guard friend stranger neighbor guest king queen tailor farmer priest nurse doctor singer musician dancer actor artist painter poet fisherman teacher waiter child traveler hunter cook widow rival enemy companion ally messenger apprentice captain witch wizard robber outlaw beggar bandit archer guide scout healer knight shepherd carpenter executioner lord peasant cobbler landlord brewer midwife orphan",
    "look": "mask cloak cape hood armor tunic robe apron helmet crown scarf ring glove jewel earring necklace boot smile frown grin grimace scowl smirk wink beard mustache braid ponytail tattoo scar freckle eye hair blush tear nod shrug brow eyebrow eyelash nose chin cheek dimple wrinkle face mouth lip forehead jaw complexion moustache bun curl braid curls bangs stubble sideburns goatee braids veil buckle ribbon sash belt shield glove brooch badge pendant amulet hood sandal gown uniform jacket hat fur dress armour",
    "act": "handshake hug dance sing swim ride draw read write play climb run walk fight sleep hunt eat drink taste laugh cry shout scream rescue steal chase pray kiss bake paint wave bow fishing gardening cooking music hiking dancing singing riding shopping skating swimming gambling racing painting knitting weaving storytelling camping sailing wrestling archery hunting reading writing skiing chess fencing boxing pottery embroidery singing listening woodcarving running swimming boating walking climbing rowing",
}
CORE["food"] = (
    "ale apple beef beer bread cabbage cake cheese chicken chocolate cider coffee fish fruit garlic grape ham honey mead meat milk mushroom pie pork roast salt sauerkraut soup steak stew strawberry tea water wine"
)
FORCE = {w: g for g, words in CORE.items() for w in words.split()}
BLOCK_WORDS = set(
    "half_blood term_infant red-light_district slave_driver dunce_cap coast reading painting dancing riding singing running swimming writing".split()
)
SENSES = dict(
    pair.split("=")
    for pair in """belt=02827606 cloak=03045337 crown=03138669 dungeon=03256928 forge=03383646 hood=03531281 mask=03724870 ring=04092609 sash=03438071 tattoo=04395651 tunic=04497570 chocolate=07601999 shepherd=10587605 wizard=10625860""".split()
)


def source(name):
    path = ROOT / "build" / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != FILES[name]:
        raise ValueError(f"source mismatch: {path}")
    return path


def records(z, pos):
    for line in z.read("wordnet/data." + pos).decode("ascii").splitlines():
        if line.startswith(" "):
            continue
        data, desc = line.split("|", 1)
        fields = data.split()
        i = 4 + 2 * int(fields[3], 16)
        parents = [
            fields[j + 1]
            for j in range(i + 1, i + 1 + int(fields[i]) * 4, 4)
            if fields[j] == "@"
        ]
        yield (
            fields[0],
            (int(fields[1]), fields[4:i:2], parents, desc.strip().split(";")[0]),
        )


def lexicon():
    freq = {
        s.split()[0]: i
        for i, s in enumerate(source("count_1w.txt").read_text().splitlines())
    }
    options = []
    with ZipFile(source("wordnet.zip")) as z:
        for pos in ("noun", "verb"):
            book = dict(records(z, pos))
            first = {}
            for line in z.read("wordnet/index." + pos).decode().splitlines():
                if not line.startswith(" "):
                    parts = line.split()
                    first[parts[0]] = parts[-int(parts[2])]
            roots = {
                g: {first[k] for k in words.split() if k in first}
                for g, words in ROOTS.items()
            }
            for code, (kind, names, parents, desc) in book.items():
                matches = [
                    n
                    for n in names
                    if n in FORCE
                    and kind
                    in {
                        "food": (13,),
                        "role": (18,),
                        "place": (6, 15, 17),
                        "look": (4, 6, 7, 8, 10, 26),
                        "act": (4, 10, *range(29, 42)),
                    }[FORCE[n]]
                ]
                word = matches[0] if matches else names[0]
                if word in SENSES and code != SENSES[word]:
                    continue
                if word in {
                    "embroidery",
                    "blackface",
                    "working_girl",
                    "bed-hop",
                    "whorehouse",
                    "slave_state",
                    "career_girl",
                    "slave",
                    "burqa",
                    "chador",
                    "hijab",
                    "turban",
                }:
                    continue
                if (
                    word in BLOCK_WORDS
                    or not re.fullmatch("[a-z]{3,}(?:[_-][a-z]+){0,2}", word)
                    or BLOCK.search(desc + " " + word.replace("_", " "))
                ):
                    continue
                if matches:
                    group = FORCE[word]
                elif word in FORCE:
                    continue
                elif pos == "verb":
                    if kind not in {29, 32, 33, 34, 35, 36, 38, 39, 41}:
                        continue
                    group = "act"
                elif kind == 13:
                    group = "food"
                else:
                    if kind not in {4, 6, 7, 8, 10, 15, 17, 18, 20}:
                        continue
                    seen = {code}
                    stack = parents.copy()
                    while stack:
                        key = stack.pop()
                        if key not in seen:
                            seen.add(key)
                            stack.extend(book[key][2])
                    group = next(
                        (k for k in ("look", "role", "place") if roots[k] & seen), None
                    )
                    if kind == 18 and group != "role" or kind != 18 and group == "role":
                        continue
                    if not group:
                        continue
                priority = bool(matches)
                if first.get(word) != code and not priority:
                    continue
                parts = re.split("[_-]", word)
                rank = max(freq.get(w, 500000) for w in parts) * len(parts) ** 2
                if rank >= 500000 and not priority:
                    continue
                options.append(
                    (
                        not priority,
                        first.get(word) != code,
                        rank,
                        word,
                        group == "act" and pos == "noun"
                        if priority
                        else group == "act",
                        group,
                        pos[0] + code,
                        desc,
                    )
                )
    counts = dict.fromkeys(LIMIT, 0)
    rows = {}
    for _, _, _, word, _, group, sense, desc in sorted(options):
        label = word.replace("_", " ")
        if label not in rows and counts[group] < LIMIT[group]:
            rows[label] = dict(group=group, label=label, sense=sense, description=desc)
            counts[group] += 1
    return sorted(rows.values(), key=lambda r: (r["group"], r["label"]))


if __name__ == "__main__":
    rows = lexicon()
    for g in LIMIT:
        words = [r["label"] for r in rows if r["group"] == g]
        print(g, len(words), ", ".join(words[:: max(1, len(words) // 50)]))
    print(sorted(set(FORCE) - set(r["label"] for r in rows)))
