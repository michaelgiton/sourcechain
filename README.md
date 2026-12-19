# SourceChain

Code Olympics Winter Championship 2026, Sprint lane, built step by step inside the window that opened December 18, 2026 at 18:00 UTC. One commit per step, each pushed before the next began, so the history shows the build.

A hash chained evidence log for journalists and creators. Add a file and it is fingerprinted and linked to the previous entry. Verify rechecks every file and link and names the first broken link. Export an anchor receipt with the head hash and entry count, keep that receipt separately, and verify against it to catch a fully rewritten chain and a truncated tail.

Honest claim: SourceChain proves a file is untouched since recording when checked against a receipt kept separately. It does not prove the file was true when recorded, and it does not protect against someone who held both the chain and the only receipt.

## How to run

Python 3, standard library only, nothing to install.

Record evidence files, one add per file:

```
python3 sourcechain.py add notebook.txt
python3 sourcechain.py add caption.txt
python3 sourcechain.py add interview.txt
```

Add fingerprints the file by streaming it in chunks, so large files hash with flat memory. It appends an entry linked to the previous entry hash and creates chain.json beside you. Adding to a broken chain is refused, and the chain file cannot record itself. Adding the same file twice is allowed, it is two recordings.

Export the anchor receipt and keep it somewhere separate, by email, post, or another device. That separate copy is the anchor:

```
python3 sourcechain.py receipt --out receipt.txt
```

Verify every link and every file, then verify against the receipt:

```
python3 sourcechain.py verify
python3 sourcechain.py verify --receipt receipt.txt
```

Verify names the first broken entry, so a tampered file, an edited entry, and a deleted or reordered middle entry are pointed at exactly. Verify with the receipt also compares entry count and head hash, so a fully rewritten chain fails on head mismatch and a truncated tail fails on count mismatch, even when the rewritten chain looks clean on its own. Malformed chain files, duplicate keys, missing fields, wrong types, and malformed receipts all fail plainly, with no traceback as the answer.

A different chain location can be named on any verb, for example `python3 sourcechain.py verify --chain demo/chain.json --receipt demo/receipt.txt` from the repo root.

## Demo in this repo

The demo folder holds three evidence files, the chain built from them during the build, and its anchor receipt. From the repo root:

```
python3 sourcechain.py verify --chain demo/chain.json --receipt demo/receipt.txt
```

Real output from that run:

```
OK: 3 entries verified
receipt matched, count and head agree
head 8db911c9528b14805b61d022da9c4c7abbe6c4c170758a91f872d6e6fcaed487
```

Sample receipt, demo/receipt.txt:

```
SourceChain anchor receipt
entries: 3
head: 8db911c9528b14805b61d022da9c4c7abbe6c4c170758a91f872d6e6fcaed487
Keep this receipt separately from the chain.
```

Try the tamper beat yourself: change one word in demo/caption.txt, run verify again, and it fails naming entry 1. Restore the word and it passes again. Demo video, 70 seconds, add, receipt, verify, tamper fail naming entry 1, restore pass: https://github.com/michaelgiton/sourcechain/blob/main/demo/sourcechain-demo.mp4

## Decisions

Python standard library only, hashlib, json, argparse, pathlib, datetime. Anchor receipt instead of HMAC keys, because a receipt kept separately is simpler to explain and to use, and key handling is where small tools go wrong. The chain is one JSON list, written through a temp file so a crash cannot halve it. Entry hashes cover every field except the hash itself, with keys in fixed order, so editing any field breaks the entry hash. Evidence paths are stored as given, and verify also looks beside the chain file, so a copied folder still verifies.

Prior art named honestly: auditchain and matrym hashchain already do hash chained logs, and C2PA and OpenTimestamps cover provenance anchoring. SourceChain does not claim newness. It aims at a complete small tool, hostile input handling, and a clear demo.

## Line count

234 counted lines in sourcechain.py, under the 300 line Sprint cap. Count method from the brief: blank lines, comments, and docstrings do not count, tests under tests do not count, and a line longer than 120 characters counts once per 120 characters. The longest line here is 89 characters, so no line is packed to dodge the count.

## Tests

```
python3 -m unittest discover -s tests
```

The suite covers add and linking, tampered and missing files, deleted and reordered entries, attacker rebuild against the receipt, truncated tail, malformed chain and receipt variants, duplicate keys, wrong types, the same file twice, and a file larger than the hash chunk.

## AI tools

AI tools are used for planning, code drafting, and tests during the build window, one step at a time with each step checked and pushed before the next. Every part is reviewed, and the author can explain every part.

## Status

Steps 1 to 9 done: framework, add, verify, receipt export, verify against receipt, hostile hardening, line count, README with demo evidence, and the demo video in demo/sourcechain-demo.mp4. Next: author explain rehearsal and the submission pack check before the window closes December 21, 2026 at 18:00 UTC.

MIT license, see LICENSE.
