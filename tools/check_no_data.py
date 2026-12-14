"""Fail if any commit on any branch contains hackathon data: file names, file sizes, feed fields or game ids.

Usage: python tools/check_no_data.py      (run before every push)
"""
import re
import subprocess
import sys

BAD_PATH = re.compile(r"\.(zst|jsonl|parquet|sqlite|duckdb|csv|db|pkl|npy|zip|gz)$|stl-hackathon-2026-grid-starter|^derived/")
CONTENT = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|"occurredAt": *"20[0-9]|"sequenceNumber" *:'
PLACEHOLDER = "00000000-0000-4000-8000-000000000000"  # used in tests
MAX_BYTES = 2_000_000


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, encoding="utf-8", errors="replace").stdout


def main():
    problems = set()
    commits = git("rev-list", "--all").split()
    for line in git("log", "--all", "--name-only", "--format=").splitlines():
        if BAD_PATH.search(line):
            problems.add(f"data file in history: {line}")
    sizes = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype) %(objectsize) %(rest)"],
                           input=git("rev-list", "--all", "--objects"), capture_output=True, encoding="utf-8").stdout
    for line in sizes.splitlines():
        kind, size, *name = line.split(" ", 2)
        if kind == "blob" and int(size) > MAX_BYTES:
            problems.add(f"large file: {' '.join(name)} ({size} bytes)")
    for commit in commits:
        for line in git("grep", "-nIE", CONTENT, commit, "--", ".", ":!.env*").splitlines():
            if PLACEHOLDER not in line:
                problems.add("feed content: " + line[:120])
    print("\n".join(sorted(problems)) or f"OK: no data in {len(commits)} commits")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
