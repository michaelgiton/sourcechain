# SourceChain

Code Olympics Winter Championship 2026, Sprint lane.

A hash chained evidence log for journalists and creators. Add a file and it is fingerprinted and linked to the previous entry. Verify rechecks every file and link and names the first broken link. Export an anchor receipt with the head hash and entry count, keep that receipt separately, and verify against it to catch a fully rewritten chain and a truncated tail.

Honest claim: SourceChain proves a file is untouched since recording when checked against a receipt kept separately. It does not prove the file was true when recorded, and it does not protect against someone who held both the chain and the only receipt.

## How to run

Python 3, standard library only. Exact commands are filled in as each verb lands during the build window.

```
python3 sourcechain.py add evidence.txt
python3 sourcechain.py verify
python3 sourcechain.py receipt
```

Add fingerprints the file, appends an entry linked to the previous entry hash, and creates chain.json beside you unless another chain path is named. Adding to a broken chain is refused. Verify rechecks every link and every file and names the first broken entry, so a tampered, deleted, or reordered entry is pointed at exactly. Receipt exports the entry count and head hash in a short block to keep separately, by email, post, or another device. That separate copy is the anchor. Verify with the receipt also compares entry count and head hash, so a fully rewritten chain fails on head mismatch and a truncated tail fails on count mismatch, even when the rewritten chain looks clean on its own.

## Decisions

Python standard library only, about 260 counted lines under the 300 line Sprint cap. Anchor receipt instead of HMAC keys, because a receipt kept separately is simpler to explain and to use. Prior art named honestly: auditchain and matrym hashchain already do hash chained logs, and C2PA and OpenTimestamps cover provenance anchoring. SourceChain aims at a complete small tool, hostile input handling, and a clear demo.

## Line count

234 counted lines in sourcechain.py at step 7, under the 300 line Sprint cap. Count method from the brief: blank lines, comments, and docstrings do not count, tests under tests do not count, and a line longer than 120 characters counts once per 120 characters. The longest line here is 89 characters, so no line is packed to dodge the count.

## AI tools

AI tools are used for planning, code drafting, and tests during the build window. Every part is reviewed, and the author can explain every part.

## Status

Build window opened 2026, December 18, 18:00 UTC. Step 1, framework. Step 2, add verb working with tests. Step 3, verify verb working with tamper tests. Step 4, anchor receipt export working. Step 5, verify against receipt working, attacker rebuild and truncated tail both caught. Step 6, hostile input hardening, malformed chain, duplicate keys, missing fields, wrong types, and malformed receipts all fail plainly with no traceback as the answer. Adding the same file twice is allowed, it is two recordings. Step 7, line count pass, 234 counted lines. README completion and demo evidence land next, then demo video link, sample receipt, and verify output are added during the build.
