#!/usr/bin/env python3
"""Generate accent-drop typos for words/it.json from the system dictionary.

The most frequent real Italian typing error is the missing accent
("perche" for "perché", "citta" for "città"). Italian accented words are
taken from the hunspell it_IT/it_CH dictionaries (base forms).

A candidate (correct word -> unaccented typo) is kept only when it passes
every check that tools/check_typos.py would otherwise flag:

  - the unaccented form is not a valid word of its own language
    (blocks the homograph class: è->e, dà->da, là->la)
  - the unaccented form is not a valid English word, so it cannot corrupt
    text for users running the typofixer-en package too
  - the typo is not already listed, already a key, or already owned by a
    different word in the dataset (duplicate trigger)
  - two accented words never collapse to the same unaccented form
    (that typo would be ambiguous and both are dropped)

The unaccented form of a real word is never itself a legitimate spelling
in modern Italian, which is why this class is safe to generate in bulk.

Usage:
  python3 tools/generate_accent_typos.py           # dry-run: report counts
  python3 tools/generate_accent_typos.py --apply    # write words/it.json

The file format (indent, sort order, \\uXXXX escapes, no trailing newline)
is preserved byte-for-byte; run twice changes nothing on the second run.
"""

import argparse
import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORDS = ROOT / "words" / "it.json"
IT_DICS = ["/usr/share/hunspell/it_IT.dic", "/usr/share/hunspell/it_CH.dic"]
EN_DICS = ["/usr/share/hunspell/en_US.dic", "/usr/share/hunspell/en_GB.dic"]


def strip_accents(word):
    return "".join(ch for ch in unicodedata.normalize("NFD", word) if unicodedata.category(ch) != "Mn")


def load_dic(path):
    words = set()
    first = True
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if first:
                first = False  # first .dic line holds the entry count
                continue
            word = line.strip().lstrip("\ufeff").split("/")[0]
            if word:
                words.add(word)
                words.add(word.lower())
    return words


def load_dics(paths):
    words = set()
    for path in paths:
        words |= load_dic(path)
    return words


def build_candidates(it_dic, en_dic, data):
    accented = sorted(w for w in it_dic if strip_accents(w) != w and w.islower() and w.isalpha() and len(w) > 1)
    groups = {}
    for word in accented:
        groups.setdefault(strip_accents(word), []).append(word)
    keys = set(data)
    owner = {}
    for correct, typos in data.items():
        for typo in typos:
            owner.setdefault(typo, set()).add(correct)
    skipped = {"drop_collision": 0, "own_language_word": 0, "english_word": 0,
               "already_present": 0, "owned_elsewhere": 0, "is_key": 0}
    new_entries = []
    append_entries = []
    for drop, words in sorted(groups.items()):
        if len(words) > 1:
            skipped["drop_collision"] += len(words)
            continue
        word = words[0]
        if not drop.isalpha() or len(drop) < 2 or drop in it_dic:
            skipped["own_language_word"] += 1
            continue
        if drop in en_dic:
            skipped["english_word"] += 1
            continue
        if word in keys:
            if drop in data[word]:
                skipped["already_present"] += 1
                continue
            if drop in keys or (owner.get(drop) and owner[drop] != {word}):
                skipped["owned_elsewhere"] += 1
                continue
            append_entries.append((word, drop))
        else:
            if drop in keys or owner.get(drop):
                skipped["owned_elsewhere"] += 1
                continue
            new_entries.append((word, drop))
    return new_entries, append_entries, skipped


def main():
    parser = argparse.ArgumentParser(description="generate accent-drop typos for words/it.json")
    parser.add_argument("--apply", action="store_true", help="write the file (default: dry-run)")
    args = parser.parse_args()

    it_dic = load_dics(IT_DICS)
    en_dic = load_dics(EN_DICS)
    data = json.loads(WORDS.read_text(encoding="utf-8"))
    new_entries, append_entries, skipped = build_candidates(it_dic, en_dic, data)

    print("new words: %d | typos appended to existing words: %d | skipped: %s" % (
        len(new_entries), len(append_entries), skipped))
    if not args.apply:
        print("dry-run only; use --apply to write words/it.json")
        return 0
    for word, drop in new_entries:
        data[word] = [drop]
    for word, drop in append_entries:
        data[word].append(drop)
    WORDS.write_text(json.dumps(data, indent=4, sort_keys=True), encoding="utf-8")
    print("words/it.json written: %d words" % len(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
