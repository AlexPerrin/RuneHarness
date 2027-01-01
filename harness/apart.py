#!/usr/bin/env python3
"""Runs a command where the user's own RuneLite is an empty folder: `apart.py <command> [argument]...`. Both sessions start
through it, so nothing under them reaches it, whatever a path turns out to be when it is used."""
import os
import sys

BINDS = "/mnt/wsl/docker-desktop-bind-mounts"   # Docker Desktop's own mounts of C:, made and dropped as containers come and go
OWN = "/mnt/c/Users/Alex/.runelite"
# Root of a namespace of its own, to mount; then the user again, in one below it, where those mounts cannot be undone. Mounts
# made outside later still arrive (docker's own command is on one), those of BINDS under its cover.
COVER = """n=$1; shift
while [ "$n" -gt 0 ]; do mount -t tmpfs -o ro none "$1" || exit 1; shift; n=$((n - 1)); done
exec unshare --user --map-user="$1" --map-group="$2" -- "$0" - "$@" """


def visible() -> list:
    """The folders that hold the user's own RuneLite, on each mount of C:, and are not covered here."""
    if "HD_PRIVATE" in os.environ:   # a test's throwaway folders
        folders = [f for f in os.environ["HD_PRIVATE"].split(":") if f]
    else:
        with open("/proc/mounts") as f:
            drives = {m[1] for m in map(str.split, f) if m[0] == "C:\\134"}
        folders = [BINDS, *(d + OWN.removeprefix("/mnt/c") for d in sorted({"/mnt/c", *drives}) if not d.startswith(BINDS + "/"))]
    return [f for f in folders if os.path.isdir(f) and not os.path.ismount(f)]


def main(argv: list) -> None:
    if argv[:1] == ["-"]:   # under the covers
        argv = argv[3:]
        if left := visible():
            sys.exit(f"apart: still seen: {' '.join(left)}")
    elif folders := visible():
        os.execvp("unshare", ["unshare", "--map-root-user", "--mount", "--propagation", "slave", "--", "sh", "-c", COVER, os.path.abspath(__file__),
                              str(len(folders)), *folders, str(os.getuid()), str(os.getgid()), *argv])
    os.execvp(argv[0], argv)


if __name__ == "__main__":
    main(sys.argv[1:])
