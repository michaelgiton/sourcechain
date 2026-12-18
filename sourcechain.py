"""SourceChain, a hash chained evidence log.

Add a file, it is fingerprinted and linked to the previous entry.
Verify rechecks every file and link and names the first broken link.
Export an anchor receipt, keep it separately, and verify against it
to catch a fully rewritten chain and a truncated tail.

Honest claim: proves untouched since recording when checked against
a receipt kept separately. It does not prove the file was true when
recorded.
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64
CHUNK = 1024 * 1024
FIELDS = {"index", "recorded_at", "path", "sha256", "size", "previous", "hash"}
HEX = set("0123456789abcdef")


class ChainError(Exception):
    """A chain, file, or receipt problem the user can act on."""


def hash_file(path):
    """Return the SHA256 hex digest and byte size, reading in chunks."""
    digest = hashlib.sha256()
    size = 0
    with open(path, "rb") as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            digest.update(block)
            size += len(block)
    return digest.hexdigest(), size


def entry_hash(entry):
    """Hash an entry without its own hash field, keys in fixed order."""
    body = {key: value for key, value in entry.items() if key != "hash"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def is_hex64(value):
    return isinstance(value, str) and len(value) == 64 and set(value) <= HEX


def no_duplicate_keys(pairs):
    """Build a JSON object, refusing any key that appears twice."""
    entry = {}
    for key, value in pairs:
        if key in entry:
            raise ValueError(f"duplicate key {key!r}")
        entry[key] = value
    return entry


def check_entry_shape(position, entry):
    """Refuse missing fields, extra fields, and wrong types plainly."""
    if not isinstance(entry, dict):
        raise ChainError(f"entry {position} is not an object")
    if set(entry) != FIELDS:
        raise ChainError(f"entry {position} has missing or extra fields")
    if type(entry["index"]) is not int or type(entry["size"]) is not int:
        raise ChainError(f"entry {position} has a wrong type for index or size")
    if entry["size"] < 0 or not isinstance(entry["path"], str) or not entry["path"]:
        raise ChainError(f"entry {position} has a bad size or path")
    for field in ("sha256", "previous", "hash"):
        if not is_hex64(entry[field]):
            raise ChainError(f"entry {position} has a bad {field} hash")
    try:
        stamp = datetime.fromisoformat(entry["recorded_at"])
    except (TypeError, ValueError) as error:
        raise ChainError(f"entry {position} has a bad recorded_at time") from error
    if stamp.tzinfo is None:
        raise ChainError(f"entry {position} recorded_at has no timezone")


def load_chain(chain_path, allow_missing=False):
    """Load and link check the chain, or raise ChainError naming the break."""
    path = Path(chain_path)
    if not path.exists():
        if allow_missing:
            return []
        raise ChainError(f"chain file not found: {chain_path}")
    if path.is_dir():
        raise ChainError(f"chain path is a directory: {chain_path}")
    try:
        text = path.read_text(encoding="utf-8")
        entries = json.loads(text, object_pairs_hook=no_duplicate_keys)
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise ChainError(f"chain file is not readable JSON: {error}") from error
    if not isinstance(entries, list):
        raise ChainError("chain file must hold a JSON list of entries")
    previous = GENESIS
    for position, entry in enumerate(entries):
        check_entry_shape(position, entry)
        if entry["index"] != position:
            raise ChainError(f"entry {position} has the wrong index")
        if entry["previous"] != previous:
            raise ChainError(
                f"broken link at entry {position}, previous hash "
                "does not match the entry before it"
            )
        if entry["hash"] != entry_hash(entry):
            raise ChainError(f"broken link at entry {position}, entry hash mismatch")
        previous = entry["hash"]
    return entries


def save_chain(chain_path, entries):
    """Write the chain through a temp file so a crash cannot halve it."""
    path = Path(chain_path)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def add_file(chain_path, file_path):
    """Fingerprint one file and append it linked to the previous entry."""
    target = Path(file_path)
    if not target.exists():
        raise ChainError(f"file not found: {file_path}")
    if not target.is_file():
        raise ChainError(f"not a regular file: {file_path}")
    if target.resolve() == Path(chain_path).resolve():
        raise ChainError("the chain file cannot record itself")
    entries = load_chain(chain_path, allow_missing=True)
    digest, size = hash_file(target)
    entry = {
        "index": len(entries),
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "path": str(file_path),
        "sha256": digest,
        "size": size,
        "previous": entries[-1]["hash"] if entries else GENESIS,
    }
    entry["hash"] = entry_hash(entry)
    entries.append(entry)
    save_chain(chain_path, entries)
    return entry


def resolve_path(chain_path, stored_path):
    """Find an evidence file as stored, then beside the chain file."""
    stored = Path(stored_path)
    if stored.is_absolute() or stored.exists():
        return stored
    beside_chain = Path(chain_path).resolve().parent / stored
    return beside_chain if beside_chain.exists() else stored


def parse_receipt(text):
    """Read count and head from receipt text, refusing malformed blocks."""
    fields = {}
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines or lines[0] != "SourceChain anchor receipt":
        raise ChainError("receipt is malformed, title line missing")
    for line in lines[1:]:
        if line.startswith("Keep this receipt"):
            continue
        key, mark, value = line.partition(":")
        name = key.strip()
        if not mark or name in fields or name not in {"entries", "head", "exported_at"}:
            raise ChainError(f"receipt is malformed at line: {line}")
        fields[name] = value.strip()
    try:
        count = int(fields["entries"])
    except (KeyError, ValueError) as error:
        raise ChainError("receipt is malformed, entry count missing") from error
    head = fields.get("head", "")
    if count < 1 or not is_hex64(head):
        raise ChainError("receipt is malformed, count or head hash is wrong")
    return count, head


def check_receipt(entries, receipt_path):
    """Compare count and head with the receipt kept separately."""
    try:
        text = Path(receipt_path).read_text(encoding="utf-8")
    except OSError as error:
        raise ChainError(f"receipt file not readable: {error}") from error
    count, head = parse_receipt(text)
    if len(entries) != count:
        raise ChainError(
            f"receipt count mismatch, receipt says {count} entries, "
            f"chain has {len(entries)}, tail may be truncated or extended"
        )
    if entries[-1]["hash"] != head:
        raise ChainError(
            "receipt head mismatch, chain head does not match the receipt, "
            "the chain may have been rewritten"
        )


def verify_chain(chain_path, receipt_path=None):
    """Recheck every link and file, naming the first broken entry."""
    entries = load_chain(chain_path)
    if not entries:
        raise ChainError("chain is empty, nothing to verify")
    for entry in entries:
        target = resolve_path(chain_path, entry["path"])
        if not target.is_file():
            raise ChainError(
                f"broken link at entry {entry['index']}, "
                f"evidence file missing: {entry['path']}"
            )
        digest, size = hash_file(target)
        if digest != entry["sha256"] or size != entry["size"]:
            raise ChainError(
                f"broken link at entry {entry['index']}, "
                f"file changed since recording: {entry['path']}"
            )
    if receipt_path:
        check_receipt(entries, receipt_path)
    return entries


def make_receipt(entries):
    """Build the anchor receipt text, count and head kept separately."""
    if not entries:
        raise ChainError("chain is empty, no receipt to export")
    lines = [
        "SourceChain anchor receipt",
        f"entries: {len(entries)}",
        f"head: {entries[-1]['hash']}",
        f"exported_at: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "Keep this receipt separately from the chain.",
    ]
    return "\n".join(lines) + "\n"


def export_receipt(chain_path, out_path=None):
    """Export the receipt to a file when named, and return its text."""
    if out_path and Path(out_path).resolve() == Path(chain_path).resolve():
        raise ChainError("receipt cannot overwrite the chain file")
    entries = load_chain(chain_path)
    text = make_receipt(entries)
    if out_path:
        Path(out_path).write_text(text, encoding="utf-8")
    return text


def build_parser():
    parser = argparse.ArgumentParser(
        prog="sourcechain",
        description="Hash chained evidence log with an anchor receipt.",
    )
    verbs = parser.add_subparsers(dest="verb", required=True)
    add = verbs.add_parser("add", help="fingerprint a file and append it to the chain")
    add.add_argument("file", help="evidence file to record")
    add.add_argument("--chain", default="chain.json", help="chain file path")
    verify = verbs.add_parser("verify", help="recheck every file and link in the chain")
    verify.add_argument("--chain", default="chain.json", help="chain file path")
    verify.add_argument("--receipt", help="anchor receipt file kept separately")
    receipt = verbs.add_parser("receipt", help="export the anchor receipt for the chain")
    receipt.add_argument("--chain", default="chain.json", help="chain file path")
    receipt.add_argument("--out", help="also write the receipt to this file")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.verb == "add":
            entry = add_file(args.chain, args.file)
            print(f"added entry {entry['index']}: {entry['path']}")
            print(f"sha256 {entry['sha256']}")
            print(f"head {entry['hash']}")
            return 0
        if args.verb == "verify":
            entries = verify_chain(args.chain, args.receipt)
            print(f"OK: {len(entries)} entries verified")
            if args.receipt:
                print("receipt matched, count and head agree")
            print(f"head {entries[-1]['hash']}")
            return 0
        if args.verb == "receipt":
            print(export_receipt(args.chain, args.out), end="")
            if args.out:
                print(f"receipt written to {args.out}")
            return 0
    except (ChainError, OSError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
