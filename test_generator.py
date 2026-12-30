import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml


class GeneratorTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        words = self.root / "words"
        words.mkdir()
        (words / "it.json").write_text('{"ciao": ["ciaoo", "caio"]}', encoding="utf-8")
        (words / "en.json").write_text('{"one": ["oen"], "two": ["tow"]}', encoding="utf-8")
        (self.root / "readme.md").touch()
        for lang in ("it", "en"):
            (self.root / f"typofixer-{lang}").mkdir()

    def generate(self, *args):
        script = Path(__file__).resolve().with_name("generator.py")
        return subprocess.run([sys.executable, script, *args], cwd=self.root, capture_output=True)

    def test_manifest_counts_words_not_typos_and_only_targets_requested_language(self):
        result = self.generate("--manifest", "it", "1.2.3")
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = self.root / "typofixer-it" / "_manifest.yml"
        data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "typofixer-it")
        self.assertEqual(data["version"], "1.2.3")
        self.assertIn("1 word", data["description"])
        self.assertFalse((self.root / "typofixer-en" / "_manifest.yml").exists())
        self.assertTrue((self.root / "typofixer-en" / "package.yml").exists())

    def test_invalid_version_fails_before_writing_packages(self):
        result = self.generate("--manifest", "it", "1.2.3", "--manifest", "en", "invalid")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(self.root.glob("typofixer-*/*.yml")), [])
