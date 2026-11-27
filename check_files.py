"""Print the project's file tree with a short fingerprint (SHA-256) of every file,
so two copies of the project can be compared line by line.

Run:  python check_files.py
The content of .env is never read or printed (only whether it exists).
"""
import hashlib
import importlib.metadata
import os
import platform

BASE = os.path.dirname(os.path.abspath(__file__))
SKIP_DIRS = {".venv", "venv", "__pycache__", ".git", ".vscode", ".idea"}
SKIP_FILES = {".DS_Store"}
SECRET = {".env"}


def fingerprint(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()[:12]


def tree(folder, prefix=""):
    names = sorted(n for n in os.listdir(folder) if n not in SKIP_DIRS and n not in SKIP_FILES)
    for i, name in enumerate(names):
        path = os.path.join(folder, name)
        last = i == len(names) - 1
        branch = "└── " if last else "├── "
        if os.path.isdir(path):
            print(f"{prefix}{branch}{name}/")
            tree(path, prefix + ("    " if last else "│   "))
        elif name in SECRET:
            print(f"{prefix}{branch}{name:<34} (exists, content not shown)")
        else:
            print(f"{prefix}{branch}{name:<34} {os.path.getsize(path):>8} B  {fingerprint(path)}")


def eval_progress():
    import csv
    out = os.path.join(BASE, "outputs")
    files = [f for f in os.listdir(out) if f.startswith("eval_") and f.endswith(".csv")] if os.path.isdir(out) else []
    for f in sorted(files):
        with open(os.path.join(out, f), newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        done = [r for r in rows if not r["error"]]
        passed = [r for r in done if r["passed"] == "1"]
        todo = sorted(set(range(1, 21)) - {int(r["id"]) for r in done})
        print(f"{f}: done {len(done)}/20, passed {len(passed)}, not done: {todo or 'none'}")
    if not files:
        print("no eval results yet")


if __name__ == "__main__":
    print(f"cat_care_agent/   (Python {platform.python_version()})")
    tree(BASE)
    print()
    for pkg in ("google-genai", "python-dotenv", "matplotlib"):
        try:
            print(f"{pkg:<14} {importlib.metadata.version(pkg)}")
        except importlib.metadata.PackageNotFoundError:
            print(f"{pkg:<14} not installed")
    print()
    eval_progress()
