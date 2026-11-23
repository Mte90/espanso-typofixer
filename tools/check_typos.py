#!/usr/bin/env python3
"""Read-only linter for the words/*.json typo datasets.

Checks every {"correct": ["typo", ...]} entry for classes of problems that
make an auto-replacement dangerous or ambiguous. Exits 1 when any defect is
found so it can gate dataset changes:

  valid_word    typo is a real word of its own language -> the replacement
                fires on legitimate text ("ano" -> "anno")
  valid_xlang   typo is a real word of another packaged language -> a user
                running several typofixer packages gets corrupted text
  dup_trigger   one typo mapped to different corrections (ambiguous)
  cross_key     typo is itself a key of the same file (conflicting entries)
  self_typo     typo equals its own correction
  in_list_dup   same typo listed twice under one word

Informational only (do not fail the run):

  empty_list    word with no typos yet
  case_only     typo differs from the correction only by case; propagate_case
                in generator.py already matches those forms

Real-word checks use the system hunspell dictionaries (raw base forms, so
hits are a lower bound); languages without an installed dictionary are
reported as not checked and skipped.
"""

import json
import sys
from pathlib import Path

WORDS_DIR = Path(__file__).resolve().parent.parent / "words"
HUNSPELL_DIR = Path("/usr/share/hunspell")

DICTS = {
    "en": ["en_US.dic", "en_GB.dic"],
    "it": ["it_IT.dic", "it_CH.dic"],
}

DEFECT_CLASSES = ("valid_word", "valid_xlang", "dup_trigger", "cross_key", "self_typo", "in_list_dup")


def load_hunspell(path):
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


def available_dicts():
    found = {}
    for lang, names in DICTS.items():
        words = set()
        for name in names:
            path = HUNSPELL_DIR / name
            if path.exists():
                words |= load_hunspell(path)
        if words:
            found[lang] = words
    return found


def check_language(lang, data, own_dict, other_dicts):
    findings = []
    keys = set(data)
    owners = {}
    for correct, typos in data.items():
        if not typos:
            findings.append((lang, "empty_list", correct, "-", "no typos yet"))
        for typo in typos:
            owners.setdefault(typo, set()).add(correct)
            if typo == correct:
                findings.append((lang, "self_typo", correct, typo, "typo equals correction"))
            elif typo.casefold() == correct.casefold():
                findings.append((lang, "case_only", correct, typo, "redundant with propagate_case"))
            if own_dict and typo in own_dict:
                findings.append((lang, "valid_word", correct, typo, "typo is a real word of this language"))
            for other_lang, other_dict in other_dicts.items():
                if typo in other_dict:
                    findings.append((lang, "valid_xlang", correct, typo, "typo is a real word in '%s'" % other_lang))
        if typos and len(typos) != len(set(typos)):
            for typo in sorted(set(t for t in typos if typos.count(t) > 1)):
                findings.append((lang, "in_list_dup", correct, typo, "listed twice under the same word"))
    for typo, corrects in owners.items():
        if len(corrects) > 1:
            findings.append((lang, "dup_trigger", "|".join(sorted(corrects)), typo, "one typo, several corrections"))
        if typo in keys:
            findings.append((lang, "cross_key", "|".join(sorted(corrects)), typo, "typo is itself a key of this file"))
    return findings


def main():
    dicts = available_dicts()
    files = sorted(WORDS_DIR.glob("*.json"))
    if not files:
        print("no words/*.json files found", file=sys.stderr)
        return 2
    all_findings = []
    unchecked = []
    for path in files:
        lang = path.stem
        data = json.loads(path.read_text(encoding="utf-8"))
        if lang in dicts:
            others = {l: d for l, d in dicts.items() if l != lang}
            all_findings += check_language(lang, data, dicts[lang], others)
        else:
            # duplicate/case checks need no dictionary; real-word checks are skipped
            all_findings += check_language(lang, data, None, {})
            unchecked.append(lang)
    counts = {}
    for lang, cls, correct, typo, note in all_findings:
        counts.setdefault(lang, {}).setdefault(cls, 0)
        counts[lang][cls] += 1
    print("summary (typos=%d languages, dictionaries for: %s)" % (len(files), ", ".join(sorted(dicts)) or "none"))
    for lang in sorted(counts):
        for cls in counts[lang]:
            print("  %s/%s: %d" % (lang, cls, counts[lang][cls]))
    for lang in unchecked:
        print("  note: no local dictionary for '%s' - valid-word classes not checked" % lang)
    defects = [f for f in all_findings if f[1] in DEFECT_CLASSES]
    if defects:
        print()
        print("defect list:")
        for lang, cls, correct, typo, note in defects:
            print("  %s  %-12s  %-20s  <-  '%s'  (%s)" % (lang, cls, correct, typo, note))
    return 1 if defects else 0


if __name__ == "__main__":
    sys.exit(main())
