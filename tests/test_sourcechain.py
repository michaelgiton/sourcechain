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


class VerifyTests(AddTests):
    def build_three(self):
        paths = [self.write(name, name) for name in ("a.txt", "b.txt", "c.txt")]
        for path in paths:
            sourcechain.add_file(self.chain, path)
        return paths

    def test_verify_passes_on_untouched_chain(self):
        self.build_three()
        self.assertEqual(len(sourcechain.verify_chain(self.chain)), 3)

    def test_tampered_middle_file_names_its_entry(self):
        paths = self.build_three()
        paths[1].write_text("tampered", encoding="utf-8")
        with self.assertRaisesRegex(sourcechain.ChainError, "entry 1"):
            sourcechain.verify_chain(self.chain)

    def test_missing_evidence_file_names_its_entry(self):
        paths = self.build_three()
        paths[2].unlink()
        with self.assertRaisesRegex(sourcechain.ChainError, "entry 2"):
            sourcechain.verify_chain(self.chain)

    def test_deleted_middle_entry_breaks_the_link(self):
        self.build_three()
        entries = json.loads(self.chain.read_text(encoding="utf-8"))
        del entries[1]
        self.chain.write_text(json.dumps(entries), encoding="utf-8")
        with self.assertRaises(sourcechain.ChainError):
            sourcechain.verify_chain(self.chain)

    def test_reordered_entries_break_the_link(self):
        self.build_three()
        entries = json.loads(self.chain.read_text(encoding="utf-8"))
        entries[1], entries[2] = entries[2], entries[1]
        self.chain.write_text(json.dumps(entries), encoding="utf-8")
        with self.assertRaises(sourcechain.ChainError):
            sourcechain.verify_chain(self.chain)

    def test_empty_chain_fails_plainly(self):
        self.chain.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(sourcechain.ChainError, "empty"):
            sourcechain.verify_chain(self.chain)


class ReceiptTests(AddTests):
    def test_receipt_matches_chain_count_and_head(self):
        sourcechain.add_file(self.chain, self.write("a.txt", "alpha"))
        last = sourcechain.add_file(self.chain, self.write("b.txt", "beta"))
        text = sourcechain.export_receipt(self.chain)
        self.assertIn("entries: 2", text)
        self.assertIn(f"head: {last['hash']}", text)

    def test_receipt_written_to_named_file(self):
        sourcechain.add_file(self.chain, self.write("a.txt", "alpha"))
        out = self.root / "receipt.txt"
        text = sourcechain.export_receipt(self.chain, out)
        self.assertEqual(out.read_text(encoding="utf-8"), text)

    def test_empty_chain_receipt_fails_plainly(self):
        self.chain.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(sourcechain.ChainError, "empty"):
            sourcechain.export_receipt(self.chain)


class ReceiptVerifyTests(AddTests):
    def build_with_receipt(self):
        paths = [self.write(name, name) for name in ("a.txt", "b.txt", "c.txt")]
        for path in paths:
            sourcechain.add_file(self.chain, path)
        receipt = self.root / "receipt.txt"
        sourcechain.export_receipt(self.chain, receipt)
        return paths, receipt

    def test_verify_against_receipt_passes(self):
        _, receipt = self.build_with_receipt()
        self.assertEqual(len(sourcechain.verify_chain(self.chain, receipt)), 3)

    def test_attacker_rebuild_fails_head_mismatch(self):
        paths, receipt = self.build_with_receipt()
        paths[1].write_text("tampered", encoding="utf-8")
        rebuilt = self.root / "rebuilt.json"
        for path in paths:
            sourcechain.add_file(rebuilt, path)
        sourcechain.verify_chain(rebuilt)
        with self.assertRaisesRegex(sourcechain.ChainError, "head mismatch"):
            sourcechain.verify_chain(rebuilt, receipt)

    def test_truncated_tail_fails_count_mismatch(self):
        _, receipt = self.build_with_receipt()
        entries = json.loads(self.chain.read_text(encoding="utf-8"))
        self.chain.write_text(json.dumps(entries[:2]), encoding="utf-8")
        with self.assertRaisesRegex(sourcechain.ChainError, "count mismatch"):
            sourcechain.verify_chain(self.chain, receipt)

    def test_malformed_receipt_fails_plainly(self):
        _, receipt = self.build_with_receipt()
        receipt.write_text("not a receipt\n", encoding="utf-8")
        with self.assertRaisesRegex(sourcechain.ChainError, "malformed"):
            sourcechain.verify_chain(self.chain, receipt)


class HostileTests(AddTests):
    def one_entry(self):
        sourcechain.add_file(self.chain, self.write("a.txt", "alpha"))
        return json.loads(self.chain.read_text(encoding="utf-8"))

    def rewrite(self, entries):
        self.chain.write_text(json.dumps(entries), encoding="utf-8")

    def test_malformed_chain_text_fails_plainly(self):
        self.chain.write_text("[{broken", encoding="utf-8")
        with self.assertRaises(sourcechain.ChainError):
            sourcechain.verify_chain(self.chain)

    def test_truncated_last_line_fails_plainly(self):
        entries = self.one_entry()
        text = json.dumps(entries)
        self.chain.write_text(text[: len(text) // 2], encoding="utf-8")
        with self.assertRaises(sourcechain.ChainError):
            sourcechain.verify_chain(self.chain)

    def test_duplicate_keys_are_refused(self):
        self.chain.write_text('[{"index": 0, "index": 0}]', encoding="utf-8")
        with self.assertRaisesRegex(sourcechain.ChainError, "duplicate"):
            sourcechain.verify_chain(self.chain)

    def test_missing_field_is_refused(self):
        entries = self.one_entry()
        del entries[0]["path"]
        self.rewrite(entries)
        with self.assertRaisesRegex(sourcechain.ChainError, "fields"):
            sourcechain.verify_chain(self.chain)

    def test_extra_field_is_refused(self):
        entries = self.one_entry()
        entries[0]["note"] = "sneaky"
        self.rewrite(entries)
        with self.assertRaisesRegex(sourcechain.ChainError, "fields"):
            sourcechain.verify_chain(self.chain)

    def test_wrong_types_are_refused(self):
        for field, value in (("size", "5"), ("index", True), ("path", 7),
                             ("sha256", "xyz"), ("recorded_at", "yesterday")):
            entries = self.one_entry()
            entries[0][field] = value
            self.rewrite(entries)
            with self.assertRaises(sourcechain.ChainError, msg=field):
                sourcechain.verify_chain(self.chain)
            self.chain.unlink()

    def test_chain_that_is_not_a_list_is_refused(self):
        self.chain.write_text('{"index": 0}', encoding="utf-8")
        with self.assertRaises(sourcechain.ChainError):
            sourcechain.verify_chain(self.chain)

    def test_same_file_twice_is_two_recordings(self):
        path = self.write("a.txt", "alpha")
        sourcechain.add_file(self.chain, path)
        sourcechain.add_file(self.chain, path)
        self.assertEqual(len(sourcechain.verify_chain(self.chain)), 2)

    def test_chain_cannot_record_itself(self):
        self.one_entry()
        with self.assertRaises(sourcechain.ChainError):
            sourcechain.add_file(self.chain, self.chain)

    def test_large_file_hashes_in_chunks(self):
        path = self.root / "big.bin"
        path.write_bytes(b"x" * (2 * sourcechain.CHUNK + 17))
        entry = sourcechain.add_file(self.chain, path)
        self.assertEqual(entry["size"], 2 * sourcechain.CHUNK + 17)
        self.assertEqual(len(sourcechain.verify_chain(self.chain)), 1)

    def test_receipt_variants_are_refused(self):
        self.one_entry()
        good = sourcechain.export_receipt(self.chain)
        variants = [
            good.replace("entries: 1", "entries: 0"),
            good.replace("entries: 1", "entries: one"),
            good + "entries: 1\n",
            good + "surprise: yes\n",
            good.replace("head: ", "head: zz"),
        ]
        for text in variants:
            with self.assertRaises(sourcechain.ChainError, msg=text):
                sourcechain.parse_receipt(text)

    def test_cli_reports_failure_without_traceback(self):
        self.chain.write_text("nonsense", encoding="utf-8")
        code = sourcechain.main(["verify", "--chain", str(self.chain)])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
