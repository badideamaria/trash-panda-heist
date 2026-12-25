#!/usr/bin/env python3
"""Look after the Top 10 from this Mac.

  python3 scores_admin.py list              every score in the table, highest first
  python3 scores_admin.py delete ABC        removes all of ABC's scores
  python3 scores_admin.py delete ABC 1200     removes only ABC's score of 1200
  python3 scores_admin.py reset-limits      clears the per-hour spam counters

Add --test to list or delete on the test list instead.
"""
import json
import subprocess
import sys

TABLE = "trash-panda-heist-scores"
FLAGS = {"--test": "score#test"}
LIST = next((FLAGS[a] for a in sys.argv if a in FLAGS), "score")
sys.argv = [a for a in sys.argv if a not in FLAGS]


def aws(*args):
    cmd = ["aws", "dynamodb", *args, "--table-name", TABLE, "--profile", "family-maria", "--region", "us-east-2", "--output", "json"]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return json.loads(out) if out.strip() else {}


def all_scores():
    return aws(
        "query",
        "--key-condition-expression", "pk = :p",
        "--expression-attribute-values", json.dumps({":p": {"S": LIST}}),
        "--no-scan-index-forward",
    ).get("Items", [])


def remove(pk, sk):
    aws("delete-item", "--key", json.dumps({"pk": {"S": pk}, "sk": {"S": sk}}))


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "list"
    if what == "list":
        rows = all_scores()
        for n, r in enumerate(rows, 1):
            print(f'{n:>3}  {r["initials"]["S"]}  {r["score"]["N"]:>6}  night {r["night"]["N"]}  {r["day"]["S"]}')
        print(f"{len(rows)} scores")
    elif what == "delete" and len(sys.argv) >= 3:
        initials = sys.argv[2].upper()
        only = sys.argv[3] if len(sys.argv) > 3 else None
        gone = 0
        for r in all_scores():
            if r["initials"]["S"] == initials and (only is None or r["score"]["N"] == only):
                remove(LIST, r["sk"]["S"])
                gone += 1
        print(f"removed {gone}")
    elif what == "reset-limits":
        items = aws(
            "scan",
            "--filter-expression", "begins_with(pk, :r)",
            "--expression-attribute-values", '{":r":{"S":"rate#"}}',
        ).get("Items", [])
        for r in items:
            remove(r["pk"]["S"], r["sk"]["S"])
        print(f"cleared {len(items)}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
