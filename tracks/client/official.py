#!/usr/bin/env python3
"""The official OSRS Android build that Google Play serves: archived, and its port filed (hd.yaml `news` of the client).

  tracks/client/official.py          archive it into ~/osrs-plugins-reverse/<build>/ (base.apk and its configuration splits
                                     split_config.<name>.apk), never replacing a file there, and file client-port-<build>
  tracks/client/official.py --due    one line while Play's page names a build newer than live's whose port is not filed, or
                                     cannot be read: `hd` prints it. Nothing else is done

Which build Play serves is read from its public page, once a day, into state/play.json; the account is used for the download
alone. That is apkeep's google-play source (https://github.com/EFForg/apkeep) logged in with the user's account from
CREDENTIALS, apkeep's ini format, outside every repo and readable by its owner only:
    [google]
    email = <the account>
    aas_token = <its AAS token>
Neither value is printed: apkeep's output is passed through with both replaced. Play serves the current build only, so one
missed is lost. Each APK is verified Jagex-signed (apksigner, the certificate's SHA-256 against JAGEX) before anything is moved
into the archive, under the base's versionName. A build is filed after it is archived, so a change named for it says both."""
import configparser, datetime, json, os, re, shutil, subprocess, sys, tempfile, urllib.error, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
import facts  # noqa: E402
import store  # noqa: E402

APP = "com.jagex.oldscape.android"
PAGE = f"https://play.google.com/store/apps/details?id={APP}&hl=en&gl=US"
JAGEX = "074caa8213170d3f08c56614e029e589dd30b1bbc5e02b4ff2acde20622605a6"   # O=Jagex Ltd, L=Cambridge: the signer of every official build archived
CREDENTIALS = Path(os.environ.get("OFFICIAL_PLAY_INI", Path.home() / ".config/RuneHarness/google-play.ini"))
FORMAT = "apkeep's ini, mode 600: '[google]' then 'email = <account>' and 'aas_token = <AAS token>'"


def version(apk) -> str:
    """The versionName <major>.<minor> in an APK's binary manifest (its string pool, UTF-16 or UTF-8)."""
    d = zipfile.ZipFile(apk).read("AndroidManifest.xml")
    return next((m for e in ("utf-16le", "utf-8") for m in re.findall(r"(?<![\d.])(\d{3}\.\d+)(?![\d.])", d.decode(e, "replace"))), "")


def signer(apk) -> str:
    """The SHA-256 of the APK's first signer certificate when apksigner verifies it, else ''."""
    r = subprocess.run(["apksigner", "verify", "--print-certs", str(apk)], capture_output=True, text=True)
    m = re.search(r"Signer #1 certificate SHA-256 digest: ([0-9a-f]{64})", r.stdout)
    return m.group(1) if r.returncode == 0 and m else ""


def name(apk: Path) -> str:
    """The archive's name of a downloaded APK: split_config.<split>.apk for a configuration split, else base.apk."""
    m = re.search(r"config\.([\w-]+)\.apk$", apk.name)
    return f"split_config.{m.group(1)}.apk" if m else "base.apk"


def apkeep() -> str:
    return shutil.which("apkeep") or str(Path.home() / ".local/bin/apkeep")


def download(out: Path) -> str:
    """apkeep's split APKs of the app into out; '' when it ran, else why not. The credentials never reach the output."""
    if not CREDENTIALS.is_file():
        return f"no Google Play credentials in {CREDENTIALS} ({FORMAT})"
    if CREDENTIALS.stat().st_mode & 0o077:
        return f"{CREDENTIALS} is readable by others: chmod 600 it"
    ini = configparser.ConfigParser()
    ini.read(CREDENTIALS)
    secrets = [v for v in (ini.get("google", k, fallback="") for k in ("email", "aas_token", "auth_token")) if v]
    if len(secrets) < 2:
        return f"incomplete Google Play credentials in {CREDENTIALS} ({FORMAT})"
    if not os.access(apkeep(), os.X_OK):
        return "apkeep not found: its release binary in ~/.local/bin/apkeep (https://github.com/EFForg/apkeep/releases)"
    r = subprocess.run([apkeep(), "-a", APP, "-d", "google-play", "-i", str(CREDENTIALS), "-o", "split_apk=true", str(out)],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    text = r.stdout + r.stderr
    for v in secrets:
        text = text.replace(v, "<redacted>")
    print(text, end="")
    return "" if r.returncode == 0 else f"apkeep exited {r.returncode}: {text.strip().splitlines()[-1] if text.strip() else 'no output'}"


def archive(repo: Path) -> tuple:
    """(the build Play serves, what came of it): in repo/<build>/, or already there; '' when it could not be got."""
    with tempfile.TemporaryDirectory(prefix="official-", dir=repo) as t:   # on the archive's filesystem: the move is a rename
        if why := download(Path(t)):
            return "", why
        got = sorted(Path(t).rglob("*.apk"))
        names = [name(a) for a in got]
        if names.count("base.apk") != 1 or len(set(names)) != len(names):
            return "", f"not one base and its splits: {[a.name for a in got]}"
        if bad := [a.name for a in got if signer(a) != JAGEX]:
            return "", f"not Jagex-signed: {bad}; nothing archived"
        if not (build := version(got[names.index("base.apk")])):
            return "", "the base's versionName is not read; nothing archived"
        if there := next((p.parent for p in repo.glob("*/base.apk") if version(p) == build), None):   # 242/ holds 242.3
            if short := [n for n in names if not (there / n).exists()]:
                return "", f"{there} holds {build} without {short}"
            return build, f"already in {there}"
        if (target := repo / build).exists():
            return "", f"{target} is there and holds no {build}: never replaced"
        whole = Path(t) / build
        whole.mkdir()
        for a, n in zip(got, names):
            os.rename(a, whole / n)
        os.rename(whole, target)   # in one step: a build is there whole or not at all
    return build, f"{', '.join(sorted(names))} archived in {target}, Jagex-signed"


def page() -> str:
    """Play's public page of the app. Tests replace it."""
    with urllib.request.urlopen(urllib.request.Request(PAGE, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
        return r.read().decode("utf-8", "replace")


READ = Path(store.STATE) / "play.json"


def keep(row: dict) -> dict:
    READ.parent.mkdir(parents=True, exist_ok=True)
    new = READ.with_suffix(f".{os.getpid()}")
    new.write_text(json.dumps(row))
    os.replace(new, READ)
    return row


def today() -> dict:
    """What the page says today: {day, build, why}, why being what stands in the way. It is asked again only while it did not answer."""
    day = datetime.date.today().isoformat()
    try:
        row = json.loads(READ.read_text())
        if row["day"] == day:
            return row
    except (OSError, ValueError, KeyError):
        pass
    try:
        named = re.search(r'\[\[\["(\d{3}\.\d+)"\]\]', page())
    except (OSError, urllib.error.URLError) as e:
        return {"day": day, "build": "", "why": f"its page did not answer ({getattr(e, 'code', '') or type(e).__name__})"}
    return keep({"day": day, "build": named[1] if named else "", "why": "" if named else "its page names no version: `today` in tracks/client/official.py reads it"})


def key(build: str) -> tuple:
    return tuple(int(x) for x in build.split("."))


def live(repo) -> str:
    """The official build live is made from."""
    r = subprocess.run(repo.build, shell=True, cwd=repo.path, capture_output=True, text=True, env={**os.environ, "HD_LIVE": facts.live_commit(repo)})
    if r.returncode or not re.fullmatch(r"\d+\.\d+", r.stdout.strip()):
        raise SystemExit(f"hd.yaml's `build` of {repo.key} prints no build: {(r.stdout + r.stderr).strip()[-200:]}")
    return r.stdout.strip()


def port(build: str) -> str:
    return f"client-port-{build}"


def new(cfg, build: str) -> bool:
    """Newer than live's, and no change ports it yet."""
    return key(build) > key(live(cfg.repos["client"])) and port(build) not in facts.changes(cfg)


def due(cfg) -> str:
    row = today()
    if not row["build"]:
        return f"Google Play: {row['why']}"
    return f"Google Play serves {row['build']}: to be archived and its port filed" + (f". Last try: {row['why']}" if row["why"] else "") if new(cfg, row["build"]) else ""


BODY = """Google Play serves build {build}; {last} is live. The official pair is archived in `~/osrs-plugins-reverse/{build}/`, and `re/{build}/` of the
client's store links it. The steps are docs/protocol/README.md 2 to 4 and 6 (the harness). The tools go first, in your worktree of the client:

1. `tools/protmap/re-build.sh {build} {before}` (the Ghidra project, then the rematch), `tools/protmap/protmap.py all {build}`,
   `python3 tools/protmap/apply_native.py {build}`.
2. What they leave open is yours: the rows `protmap/{build}/rematch.txt` and `check.md` name, each decided in Ghidra (`native-hand.tsv`, `hand.tsv`).
3. `store.sha256` names the pair of {build}, and what else of the sources and docs names {last} names {build}.
{revision}
Done when `python3 harness/land.py client-port-{build} --check` passes on build {build}. Its landing makes the release {build}-v1 due.
"""
REVISION = """
The game's revision moves with it, from {was} to {now}: `tracks/fork/track.md`, "A revision bump", whose step 1 is this change. Its replay needs a
server of revision {now}, so once it is built it waits for `fork-revision-{now}` as that step says.
"""


def file(cfg, build: str) -> None:
    """The port as a change, by `hd new`. Its feature is its release: once it is live, that is due."""
    last = live(cfg.repos["client"])
    was, now = last.partition(".")[0], build.partition(".")[0]
    waiting = sorted((c.slug.removeprefix(port("")) for c in facts.changes(cfg).values() if re.fullmatch(re.escape(port("")) + r"\d+\.\d+", c.slug) and not c.closed), key=key)
    before = next((b for b in reversed(waiting) if key(last) < key(b) < key(build)), "")   # a port still open: its tables are what this one's are made from
    body = BODY.format(build=build, last=last, before=before or last, revision=REVISION.format(was=was, now=now) if was != now else "")
    subprocess.run([sys.executable, str(ROOT / "harness/hd.py"), "new", port(build), "--track", "client", "--title", f"feat: the client on the official build {build}", "--priority", "P1",
                    "--feature", f"release/{build}-v1", "--body", body, *(["--deps", port(before)] if before else [])], check=True)


def main() -> int:
    cfg = facts.config()
    if sys.argv[1:] == ["--due"]:
        print(due(cfg))
        return 0
    repo = Path(cfg.repos["client"].path)
    build, said = archive(repo)
    print(f"{build}: {said}" if build else said)
    if build:
        links = repo / "re" / build   # where store.sha256 names the pair
        links.mkdir(parents=True, exist_ok=True)
        there = next(p.parent for p in repo.glob("*/base.apk") if version(p) == build)
        for apk in there.glob("*.apk"):
            if not os.path.lexists(links / apk.name):
                os.symlink(os.path.relpath(apk, links), links / apk.name)
        if new(cfg, build):
            file(cfg, build)
    row = today()
    if row["build"] and new(cfg, row["build"]):   # what the page names is still not filed
        keep({**row, "why": said if not build else f"Play gave {build}"})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
