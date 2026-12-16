"""tracks/client/official.py BUILD: archive the official OSRS Android build BUILD from Google Play into
~/osrs-plugins-reverse/<BUILD>/ (base.apk and its configuration splits split_config.<name>.apk), never replacing or
pruning a file there. The pass runs it as the client-official goal's measure job (key <BUILD>:archive, through
track.sh measure) once observe.official has seen BUILD on the Play page; its last act is `hd job measure <key> ok|fail`.

The download is apkeep's google-play source (https://github.com/EFForg/apkeep) logged in with the user's account from
CREDENTIALS, apkeep's ini format, outside every repo and readable by its owner only:
    [google]
    email = <the account>
    aas_token = <its AAS token>
Neither value is printed: apkeep's output is passed through with both replaced. Play serves the current build only,
so a build Play no longer serves is not archived. Each APK is verified Jagex-signed (apksigner, the certificate's
SHA-256 against JAGEX) and the base's versionName equal to BUILD before anything is moved into the archive."""
import configparser, os, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

APP = "com.jagex.oldscape.android"
JAGEX = "074caa8213170d3f08c56614e029e589dd30b1bbc5e02b4ff2acde20622605a6"   # O=Jagex Ltd, L=Cambridge: the signer of every official build archived
CREDENTIALS = Path(os.environ.get("OFFICIAL_PLAY_INI", Path.home() / ".config/osrs-harness/google-play.ini"))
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


def archive(build: str, repo: Path) -> tuple:
    """(ok, detail): BUILD in repo/<BUILD>/, downloaded, verified and moved there unless already archived."""
    dest = repo / build
    if (dest / "base.apk").is_file():
        return True, f"{build} already archived"
    with tempfile.TemporaryDirectory(prefix="official-", dir=repo) as t:   # on the archive's filesystem: the move is a rename
        why = download(Path(t))
        if why:
            return False, why
        got = sorted(Path(t).rglob("*.apk"))
        if not got:
            return False, "apkeep wrote no APK (Play refused the app for this account or device)"
        names = [name(a) for a in got]
        if names.count("base.apk") != 1 or len(set(names)) != len(names):
            return False, f"not one base and its splits: {[a.name for a in got]}"
        bad = [a.name for a in got if signer(a) != JAGEX]
        if bad:
            return False, f"not Jagex-signed: {bad}; nothing archived"
        served = version(got[names.index("base.apk")])
        target = repo / served
        if not re.fullmatch(r"\d+\.\d+", served) or (target / "base.apk").exists():
            return False, f"Play serves {served or 'no version'}, {'already archived' if served else 'unreadable'}; {build} not archived"
        target.mkdir(exist_ok=True)
        clash = [n for n in names if (target / n).exists()]
        if clash:
            return False, f"{target} already holds {clash}: never replaced"
        for a, n in zip(got, names):
            os.rename(a, target / n)
    if served != build:
        return False, f"Play serves {served} (archived in {target}), no longer {build}: {build} not archived"
    return True, f"{build}: {', '.join(sorted(names))} archived in {dest}, Jagex-signed"


def main():
    build = sys.argv[1]
    ok, detail = archive(build, Path(os.environ.get("HD_REPO", Path.home() / "osrs-plugins-reverse")))
    print(detail)
    if os.environ.get("HD_KEY"):
        root = os.environ.get("HD_ROOT", Path(__file__).resolve().parents[2])
        subprocess.run([sys.executable, os.path.join(root, "harness", "hd.py"), "job", "measure", os.environ["HD_KEY"], "ok" if ok else "fail", detail])
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
