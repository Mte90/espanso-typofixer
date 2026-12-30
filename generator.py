#!/usr/bin/env python3

import argparse
from pathlib import Path
from json import load
from collections import OrderedDict
import os
import yaml
import re

LANGUAGES = {"en": "English", "fr": "French", "it": "Italian", "es": "Spanish"}


def parse_manifest_versions():
    """Validate all requested releases before writing any packages."""
    parser = argparse.ArgumentParser(description="Generate Espanso Typofixer packages.")
    parser.add_argument(
        "--manifest", nargs=2, action="append", default=[], metavar=("LANG", "VERSION"),
        help="Also write _manifest.yml for LANG (en, fr, it, es) at VERSION (X.Y.Z). Repeat per language.",
    )
    versions = {}
    for lang, version in parser.parse_args().manifest:
        if lang not in LANGUAGES or not (Path("words") / f"{lang}.json").is_file():
            parser.error(f"No word list for language: {lang}")
        if lang in versions:
            parser.error(f"Multiple versions specified for {lang}")
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            parser.error(f"Expected X.Y.Z for {lang}, got {version}")
        versions[lang] = version
    return versions


def build_manifest(lang, version, word_count):
    """Describe the generated package using the same word count as the README."""
    language = LANGUAGES[lang]
    name = f"typofixer-{lang}"
    unit = "word" if word_count == 1 else "words"
    return {
        "author": "Daniele Scasciafratte",
        "description": f"{language} typo corrections for {word_count} {unit}",
        "name": name,
        "title": name,
        "version": version,
        "tags": ["typofixer", name, "spell-correction", language.lower()],
        "homepage": "https://github.com/Mte90/espanso-typofixer",
    }


versions = parse_manifest_versions()
file = Path("./words").glob("*.json")
counter = {lang: {"words": 0, "typos": 0} for lang in LANGUAGES}
for filename in file:
    if os.path.isfile(filename):
        with open(filename, "r", encoding='utf-8') as f:
            print("Parsing " + str(filename) + " language")
            _lang = os.path.splitext(os.path.basename(filename))
            lang = _lang[0]
            json = load(f, object_hook=OrderedDict)
            yaml_content = {
                "name": "typofixer-" + lang,
                "parent": "default",
                "matches": [],
            }
            counter[lang]["words"] = len(json.items())
            for (correct_word, misspelled_words) in json.items():
                yaml_content["matches"].append(
                    {
                        "triggers": list(misspelled_words),
                        "replace": correct_word,
                        "propagate_case": True,
                        "word": True,
                    }
                )
                counter[lang]["typos"] += len(misspelled_words)
            package_dir = Path(yaml_content["name"])
            with (package_dir / "package.yml").open("w", encoding="utf-8") as yaml_file:
                yaml.dump(yaml_content, yaml_file, sort_keys=False, allow_unicode=True)

            if lang in versions:
                manifest = build_manifest(lang, versions[lang], counter[lang]["words"])
                with (package_dir / "_manifest.yml").open("w", encoding="utf-8") as manifest_file:
                    yaml.safe_dump(manifest, manifest_file, sort_keys=False, allow_unicode=True)

print("Finished")

with open("./readme.md", "r") as f:
    readme = f.read()
    for lang in counter:
        readme = re.sub(
            "<!--" + lang + "-words-->.*<!--" + lang + "-words-end-->",
            "<!--" + lang + "-words-->" + str(counter[lang]["words"]) + "<!--" + lang + "-words-end-->",
            readme,
        )
        readme = re.sub(
            "<!--" + lang + "-typos-->.*<!--" + lang + "-typos-end-->",
            "<!--" + lang + "-typos-->" + str(counter[lang]["typos"]) + "<!--" + lang + "-typos-end-->",
            readme,
        )

with open("./readme.md", "w") as writer:
    writer.write(readme)
