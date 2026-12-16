#!/usr/bin/env python3
"""Runs a product repo's Python script as it landed: `mcp/landed.py <repo> <path> [args...]`.

<path> is read at hd.yaml's base of <repo> (the client's refs/remotes/origin/main, which the pass fetches and a ship
moves), never from the repo's working tree, which no ship moves: each run takes the landed tip, so a landed fix reaches
the next call. The blob is written once to ~/.cache/osrs-harness/landed/<blob sha>/<name> and run with `python3 -I`.
"""
import os
import subprocess
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: mcp/landed.py <repo> <path> [args...]")
    name, path, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    repo = yaml.safe_load(open(os.path.join(ROOT, "hd.yaml")))["repos"][name]
    clone = os.path.join(ROOT, os.path.expanduser(repo["path"]))
    spec = f"{repo['base']}:{path}"
    sha = subprocess.run(["git", "-C", clone, "rev-parse", "--verify", "-q", spec], capture_output=True, text=True).stdout.strip()
    if not sha:
        sys.exit(f"landed: no {path} at {repo['base']} of {clone}")
    out = os.path.join(os.path.expanduser("~/.cache/osrs-harness/landed"), sha, os.path.basename(path))
    if not os.path.isfile(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        tmp = f"{out}.{os.getpid()}"
        with open(tmp, "wb") as f:
            f.write(subprocess.run(["git", "-C", clone, "cat-file", "blob", sha], capture_output=True, check=True).stdout)
        os.replace(tmp, out)
    os.execv(sys.executable, [sys.executable, "-I", out, *args])


if __name__ == "__main__":
    main()
