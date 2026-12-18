import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sourcechain


class AddTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.chain = self.root / "chain.json"

    def tearDown(self):
        self.folder.cleanup()

    def write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_add_two_files_links_second_to_first(self):
        first = sourcechain.add_file(self.chain, self.write("a.txt", "alpha"))
        second = sourcechain.add_file(self.chain, self.write("b.txt", "beta"))
        entries = json.loads(self.chain.read_text(encoding="utf-8"))
        self.assertEqual(len(entries), 2)
        self.assertEqual(first["previous"], sourcechain.GENESIS)
        self.assertEqual(second["previous"], first["hash"])
        self.assertEqual(second["index"], 1)

    def test_add_missing_file_fails_plainly(self):
        with self.assertRaises(sourcechain.ChainError):
            sourcechain.add_file(self.chain, self.root / "missing.txt")

    def test_add_directory_fails_plainly(self):
        with self.assertRaises(sourcechain.ChainError):
            sourcechain.add_file(self.chain, self.root)

    def test_add_refuses_a_broken_chain(self):
        sourcechain.add_file(self.chain, self.write("a.txt", "alpha"))
        entries = json.loads(self.chain.read_text(encoding="utf-8"))
        entries[0]["size"] = 999
        self.chain.write_text(json.dumps(entries), encoding="utf-8")
        with self.assertRaises(sourcechain.ChainError):
            sourcechain.add_file(self.chain, self.write("b.txt", "beta"))


if __name__ == "__main__":
    unittest.main()
