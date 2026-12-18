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
import sys


def build_parser():
    parser = argparse.ArgumentParser(
        prog="sourcechain",
        description="Hash chained evidence log with an anchor receipt.",
    )
    verbs = parser.add_subparsers(dest="verb", required=True)
    verbs.add_parser("add", help="fingerprint a file and append it to the chain")
    verbs.add_parser("verify", help="recheck every file and link in the chain")
    verbs.add_parser("receipt", help="export the anchor receipt for the chain")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    print(f"{args.verb}: not yet built")
    return 2


if __name__ == "__main__":
    sys.exit(main())
