"""The client track's check rows against fixture evidence: python3 -m unittest tools/test_track.py"""
import json, re, os, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path
SUITE_TMP = tempfile.TemporaryDirectory(prefix="tools-suite-", ignore_cleanup_errors=True)   # every temp dir of these tests and of each process they
tempfile.tempdir = os.environ["TMPDIR"] = SUITE_TMP.name                          # start (mktemp) is under it, removed at the end, a failed test's too
HOST_ENV = {"PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LANGUAGE", "TERM", "TZ", "TMPDIR", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
            "WSL_DISTRO_NAME", "WSL_INTEROP", "WSLENV", "JAVA_HOME", "DOCKER_HOST", "DOCKER_CONFIG"}
for k in [k for k in os.environ if k not in HOST_ENV and not k.startswith("LC_")]:
    os.environ.pop(k, None)   # the caller's env is not the tests': a gate's TCOMMIT, FILESTORE, ANDROID_SDK or an exported bash function reached the scripts; only the host's own names pass
os.environ["SHLVL"] = "1"   # without it a bash whose stdin is a socket (the caller's) takes itself for a remote shell and reads ~/.bashrc first

TRACK = Path(__file__).resolve().parent / "track.sh"
GATE, BUILD = TRACK.parent / "gate/gate.sh", TRACK.parent / "build/build.sh"   # the code a gate runs, the code a build runs
place = lambda tools: (shutil.copy(TRACK, tools / "track.sh"), shutil.copy(TRACK.parent / "Agent_Lite.ini", tools), shutil.copytree(GATE.parent, tools / "gate"), shutil.copytree(BUILD.parent, tools / "build"))   # the track script with its AVD config, gate and build dirs
MOD = "8555c56c" + "ab" * 124   # the live stack's modulus in these fixtures


def apk(path, modulus=MOD, endpoint=b"http://127.0.0.1:8443/jav_config.ws?m=0&p=jagex.comxxxxxxx"):  # an APK whose game library carries that login modulus and jav_config URL, among the byte tables a real one holds
    import zipfile
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00" + "1.0".encode("utf-16le") + b"\x00\x00" + "241.4".encode("utf-16le") + b"\x00\x00")   # versionName 241.4 in the binary manifest's UTF-16 string pool
        z.writestr("lib/arm64-v8a/liblibs.hal.system.osclient.so", b"\x00" + bytes(range(256)).hex().encode()[:256] + b"\x00" + modulus.encode() + b"\x00" + endpoint + b"\x00" + os.urandom(1 << 20))   # bytes after the modulus, as a real one: a reader that stops at the match SIGPIPEs unzip


def live(root, modulus=MOD):  # the live stack's key pair (state/live/key) and its record (state/live/tree.json, the server track's ship)
    d = Path(root) / "state/live"; (d / "key").mkdir(parents=True, exist_ok=True)
    (d / "key/client.key").write_text(f"Exponent: 10001\nModulus: {modulus}"); (d / "tree.json").write_text('{"modulus": "%s", "revision": "241"}' % modulus)


GOOD = "".join(f"telemetry: line {i}\n" for i in range(7)) + "patched RSA modulus at file offset 0x1\npatched /jav_config.ws at file offset 0x2\npatched smali/net/openid/appauth/X.smali\n"


class Rows(unittest.TestCase):
    def setUp(s):
        s.ev = Path(tempfile.mkdtemp())
        s.env = {**os.environ, "HD_ROOT": tempfile.mkdtemp(), "EVIDENCE": str(s.ev), "HEAD": "abcdef1234567890", "T": "t"}
        (Path(s.env["HD_ROOT"]) / "harness/changes").mkdir(parents=True); (Path(s.env["HD_ROOT"]) / "harness/changes/x.md").write_text("")
        (Path(s.env["HD_ROOT"]) / "harness/hd.py").write_text("import sys\nif sys.argv[1] == 'candidate': print('t', sys.argv[sys.argv.index('--head') + 1])\n")   # a fake hd: candidate answers the snapshot; job and stack record nothing

    def tearDown(s):
        shutil.rmtree(s.ev, ignore_errors=True)

    def row(s, verb):
        r = subprocess.run([str(TRACK), verb, "x"], env=s.env, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_log(s):
        s.assertEqual(s.row("check-log")[0], 1)
        (s.ev / "repack-t.log").write_text(GOOD)
        s.assertEqual(s.row("check-log")[0], 0)
        (s.ev / "repack-u.log").write_text(GOOD.replace("telemetry: line 6\n", ""))   # the newest log is the one checked
        rc, out = s.row("check-log")
        s.assertEqual(rc, 1); s.assertIn("talks to Jagex", out)

    def test_evidence_and_probe(s):
        s.assertEqual(s.row("check-evidence")[0], 1)
        (s.ev / "login.logcat.txt").write_text("x")
        s.assertEqual(s.row("check-evidence")[0], 0)
        s.assertEqual(s.row("check-probe")[0], 1)
        (s.ev / "api-probe.tsv").write_text("# build: 0.1.2-gabcdef12\n# result: pass 1 / 2 = 50.0%\n")
        rc, out = s.row("check-probe"); s.assertEqual((rc, "probe built at" in out), (0, True))
        (s.ev / "api-probe.tsv").write_text("# result: pass 1 / 2 = 50.0%\n")
        rc, out = s.row("check-probe"); s.assertEqual((rc, "no '# build:' line" in out), (1, True))
        (s.ev / "api-probe.tsv").write_text("# build: 0.1.2-gabcdef12\n# result: error\n")
        rc, out = s.row("check-probe"); s.assertEqual((rc, "no '# result: pass" in out), (1, True))

    def test_state_doc_merge_of_two_probed_changes(s):  # client-mobile-worldmap-close-walks: each change wrote its probe's figure into docs/client-state.md, and the second to ship conflicted
        root = Path(s.env["HD_ROOT"]); (root / "tracks").mkdir(); (root / "tracks/client").symlink_to(TRACK.parent)
        rows = [l[2:].split(" | ") for l in (TRACK.parent / "track.md").read_text().split("## Seed criteria")[1].splitlines() if l.startswith("- ")]
        rows = {r[0]: r[2].removeprefix("script: ") for r in rows if r[0] != "progress"}   # progress reads the whole client tree: class Progress
        s.assertLessEqual({"repack-log", "mobile-evidence", "probe"}, set(rows))
        repo = Path(tempfile.mkdtemp()); g = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, check=True).stdout.strip()
        g("init", "-q", "-b", "main"); (repo / "host").mkdir(); (repo / "host/main.java").write_text("main"); (repo / "docs").mkdir()
        (repo / "docs/client-state.md").write_text("# Client state\n\nThe api-probe is 94.5% (1183/1252); report in evidence/main/api-probe.tsv.\n")
        g("add", "-A"); g("commit", "-qm", "main"); base = g("rev-parse", "HEAD")
        for slug, done, pct in (("a", 1184, "94.6"), ("b", 1186, "94.7")):
            g("checkout", "-qb", slug, base); (repo / f"host/{slug}.java").write_text(slug); g("add", "-A"); g("commit", "-qm", slug); head = g("rev-parse", "HEAD")
            ev = root / "evidence" / slug; ev.mkdir(parents=True); (root / f"harness/changes/{slug}.md").write_text("")
            (ev / "repack-t.log").write_text(GOOD); (ev / "login.logcat.txt").write_text("x")
            env = {**s.env, "HD_REPO": str(repo), "SLUG": slug, "BASE": base, "HEAD": head, "EVIDENCE": str(ev), "BUILD": str(repo)}
            check = lambda cmd: subprocess.run(cmd, shell=True, cwd=repo, env=env, capture_output=True, text=True)
            s.assertEqual(check(rows["probe"]).returncode, 1)   # its own report stays required
            (ev / "api-probe.tsv").write_text(f"# build: 0.1.2-g{head[:8]}\n# result: pass {done} / 1252 = {pct}%\n")
            for rid, cmd in rows.items():
                r = check(cmd); s.assertEqual(r.returncode, 0, f"{slug} {rid}: {r.stdout}{r.stderr}")
        r = subprocess.run(["git", "-C", str(repo), "merge-tree", "--write-tree", "--name-only", "a", "b"], capture_output=True, text=True)   # as act.candidate merges
        s.assertEqual(r.returncode, 0, r.stdout)

    def test_no_apk_input_needs_no_mobile_run(s):  # a change of README.md, tools/protmap/, tools/ghidra_scripts/ and docs/ alone (a tools-only change): evidence and probe pass with no run; host/ needs one
        repo = Path(tempfile.mkdtemp()); g = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()
        g("init", "-q"); (repo / "host").mkdir(); (repo / "host/a.java").write_text("a"); g("add", "-A"); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        base = g("rev-parse", "HEAD"); (repo / "tools/protmap").mkdir(parents=True); (repo / "tools/protmap/p.py").write_text("p"); (repo / "tools/ghidra_scripts").mkdir(); (repo / "tools/ghidra_scripts/g.py").write_text("g"); (repo / "docs").mkdir(); (repo / "docs/d.md").write_text("d"); (repo / "README.md").write_text("r")
        g("add", "-A"); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "protmap")
        s.env.update(HD_REPO=str(repo), BASE=base, HEAD=g("rev-parse", "HEAD"))
        for v in ("check-evidence", "check-probe"):
            rc, out = s.row(v); s.assertEqual((rc, "no APK input changed" in out), (0, True), v)
        (repo / "host/a.java").write_text("b"); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "host"); s.env["HEAD"] = g("rev-parse", "HEAD")
        for v in ("check-evidence", "check-probe"):
            s.assertEqual(s.row(v)[0], 1, v)
        probe = lambda at: (s.ev / "api-probe.tsv").write_text(f"# build: 0.1.2-g{at[:8]}\n# result: pass 1 / 2 = 50.0%\n")
        probed = s.env["HEAD"]; probe(probed); (repo / "protmap").mkdir()   # fault 755: past the probed build only paths the APK never contains changed, then host/ did
        for f in ("protmap/243.tsv", "tools/protmap/p.py", "tools/ghidra_scripts/g.py", "docs/d.md", "README.md"): (repo / f).write_text("2")
        g("add", "-A"); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "merge"); s.env["HEAD"] = g("rev-parse", "HEAD")
        rc, out = s.row("check-probe"); s.assertEqual((rc, "no APK input changed" in out), (0, True), out)
        g("mv", "host/a.java", "docs/a.java"); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "move"); s.env["HEAD"] = g("rev-parse", "HEAD")
        rc, out = s.row("check-probe"); s.assertEqual((rc, "rerun it" in out), (1, True), out)   # a file moved out of the APK's inputs
        probe("deadbeef"); rc, out = s.row("check-probe"); s.assertEqual((rc, "rerun it" in out), (1, True), out)   # a probed build git does not know

    def test_measure_falls_back_to_a_live_desktop(s):  # the mobile did not come up: the probe's classes jar loads in one desktop on the live stack, its report comes back, the desktop goes
        repo = Path(tempfile.mkdtemp()); b = repo / ".worktrees/x-build/host/plugins/api-probe"; b.mkdir(parents=True)
        (b / "build.sh").write_text("#!/bin/sh\nmkdir -p $(dirname $0)/build\n"); (b / "build.sh").chmod(0o755)
        fork = s.ev / "fork.sh"; log = s.ev / "fork.log"; inst = s.ev / "run1"
        fork.write_text(f'''#!/bin/sh
echo "$1 $2 $EXTRA_PLUGINS" >> {log}
case "$1" in live-desktop) mkdir -p {inst}/home/.runelite; touch {inst}/owner; echo "# result: pass 1 / 2 = 50.0%" > {inst}/home/.runelite/api-probe.tsv; echo "LIVE_DESKTOP 7780 {inst}" ;; esac''')
        fork.chmod(0o755); s.env.update(HD_REPO=str(repo), FORK_TRACK=str(fork))
        (s.ev / "server").mkdir(); dl = s.ev / "server/desktop_login.py"; dl.write_text("import sys; sys.exit(0)\n")   # the desktop's client answers
        rc, out = s.row("measure-desktop"); s.assertEqual(rc, 0, out)
        s.assertEqual((s.ev / "api-probe.tsv").read_text(), "# result: pass 1 / 2 = 50.0%\n")
        s.assertEqual(log.read_text().splitlines(), ["live-desktop x " + str(b / "build/api-probe-classes.jar"), "live-desktop-down x "])   # started with the probe jar, stopped after
        # the client gone before its report (a probe that stopped it, a crash): the wait ends, the measure fails, the desktop goes
        (s.ev / "api-probe.tsv").unlink(); shutil.rmtree(inst); log.unlink()
        fork.write_text(f'#!/bin/sh\necho "$1 $2" >> {log}\ncase "$1" in live-desktop) mkdir -p {inst}/home; touch {inst}/owner; echo "LIVE_DESKTOP 7780 {inst}" ;; esac'); dl.write_text("import sys; print('FAILED: devtools endpoint on 7780: gone'); sys.exit(1)\n")
        rc, out = s.row("measure-desktop"); s.assertEqual(rc, 1, out); s.assertIn("api-probe: no report: the desktop's client is gone", out)
        s.assertEqual(log.read_text().splitlines()[-1], "live-desktop-down x")
        # the client logged out before its report (a probe call left the game), alive and answering state: the wait ends on that fact, the measure fails naming it, the desktop goes
        shutil.rmtree(inst); log.unlink()
        dl.write_text("import sys\nif sys.argv[2] == 'out': print(\"gameState LOGIN_SCREEN, the log's newest session line '[osrs-test] logout'\")\nsys.exit(0)\n")
        rc, out = s.row("measure-desktop"); s.assertEqual(rc, 1, out)
        s.assertIn("api-probe: no report: the desktop's client logged out before the probe wrote it (gameState LOGIN_SCREEN", out); s.assertNotIn("is gone", out)
        s.assertEqual(log.read_text().splitlines()[-1], "live-desktop-down x"); s.assertFalse((s.ev / "api-probe.tsv").exists())
        # in the game (out exits 1) the wait goes on until the report: the report is copied, the logout path never taken
        shutil.rmtree(inst); log.unlink()
        fork.write_text(f'#!/bin/sh\necho "$1 $2" >> {log}\ncase "$1" in live-desktop) mkdir -p {inst}/home; touch {inst}/owner; echo "LIVE_DESKTOP 7780 {inst}" ;; esac')
        dl.write_text(f"import sys, pathlib\np = pathlib.Path({str(inst)!r}) / 'home/api-probe.tsv'\nif sys.argv[2] == 'out':\n    p.write_text('# result: pass 2 / 2 = 100.0%\\n'); sys.exit(1)\nsys.exit(0)\n")
        rc, out = s.row("measure-desktop"); s.assertEqual(rc, 0, out); s.assertEqual((s.ev / "api-probe.tsv").read_text(), "# result: pass 2 / 2 = 100.0%\n")
        # a failed measure_desktop ends measure before its value: set -e, called outside a condition, ahead of measure.json and hd measure
        src = TRACK.read_text(); m = src.split("\nmeasure() {")[1].split("\n}")[0]
        s.assertIn("set -euo pipefail", src); s.assertIn("measure_desktop; fi", m); s.assertLess(m.index("measure_desktop; fi"), m.index('atomic "$state/measure.json"')); s.assertLess(m.index("measure_desktop; fi"), m.index("$hd measure"))

    def test_down_checks_the_restore(s):  # down judges the harness's baseline, not the app's writes after a first login
        st = Path(s.env["HD_ROOT"]) / "state/x"; st.mkdir(parents=True)
        (st / "serial").write_text("emulator-5560\n")
        adb = s.ev / "adb.exe"; log = s.ev / "adb.log"
        adb.write_text(f"""#!/bin/sh
echo "$*" >> {log}
case "$*" in *"echo y"*) [ -n "$NOAPP" ] || echo y ;; *"ls -1"*) printf 'quest-helper.jar\\r\\ngrounditems.jar\\r\\nopponentinfo.jar\\r\\n'; printf "${{EXTRA:-}}" ;; *"emu kill"*) exit 1 ;; esac
""")
        adb.chmod(0o755); s.env["ADB"] = str(adb)
        rc, out = s.row("down"); s.assertEqual((rc, out.strip()), (0, "restored"))
        s.assertIn("emu kill", log.read_text()); s.assertNotIn("settings.properties", log.read_text()); s.assertFalse((st / "serial").exists())
        (st / "serial").write_text("emulator-5560\n"); s.env["EXTRA"] = "probe.jar\\n"
        rc, out = s.row("down"); s.assertEqual(rc, 1); s.assertIn("RESTORE FAILED: plugins dir is not the three defaults", out)
        (st / "serial").write_text("emulator-5560\n"); s.env["NOAPP"] = "1"   # an install that failed made no plugins dir: nothing to restore
        rc, out = s.row("down"); s.assertEqual((rc, out.strip()), (0, "restored"))
        # the change's emulator exited and another change's took its port: down leaves that one running
        sys32 = s.ev / "sys32"; sys32.mkdir(); s.env["WINDOWS_SYSTEM32"] = str(sys32); ns = sys32 / "netstat.exe"
        ns.write_text("#!/bin/sh\necho '  TCP    127.0.0.1:5560   0.0.0.0:0   LISTENING   9999'\n"); ns.chmod(0o755)
        (st / "serial").write_text("emulator-5560\n"); (st / "emulator.winpid").write_text("1234\n"); log.unlink()
        rc, out = s.row("down"); s.assertEqual(rc, 0, out); s.assertIn("had exited", out); s.assertNotIn("emu kill", log.read_text())

    def test_netqa_reads_the_installed_apps_uid(s):  # the app's uid is the install's (10235 on emulator-5560), not a fixed one
        st = Path(s.env["HD_ROOT"]) / "state/x"; st.mkdir(parents=True); (st / "serial").write_text("emulator-5560\n")
        tcp = "0: 0100007F:1F90 0201000A:01BB 01 0:0 0:0 0 {} 0\n"   # a connection to 10.0.1.2:443 owned by that uid
        adb = s.ev / "adb.exe"; adb.write_text(f"""#!/bin/sh
case "$*" in *"pm list packages"*) [ -n "$NOAPP" ] || printf 'package:com.jagex.oldscape.android uid:10235\\r\\n' ;; *"exec-out cat"*) printf '{tcp.format(10235)}{tcp.format(10071).replace("0201000A", "0301000A")}' ;; esac
"""); adb.chmod(0o755); s.env["ADB"] = str(adb)
        r = subprocess.run([str(TRACK), "netqa", "x", "stop"], env=s.env, capture_output=True, text=True)
        s.assertEqual((r.returncode, r.stdout.split("--- dns")[0].strip()), (0, "10.0.1.2:443"), r.stderr)
        s.env["NOAPP"] = "1"
        r = subprocess.run([str(TRACK), "netqa", "x", "stop"], env=s.env, capture_output=True, text=True)
        s.assertEqual(r.returncode, 1); s.assertIn("not installed", r.stderr)

    def fake_windows(s):  # adb, the emulator and netstat as scripts; a started emulator's port lists as LISTENING
        sdk = s.ev / "sdk"; sys32 = s.ev / "sys32"; log = s.ev / "win.log"
        for d in (sdk / "platform-tools", sdk / "emulator", sys32 / "WindowsPowerShell/v1.0", s.ev / "relays"): d.mkdir(parents=True)
        HOSTS = re.search(r'^hosts="([^"]+)"', TRACK.read_text(), re.M).group(1)
        progs = {sdk / "platform-tools/adb.exe": f"""printf "%s\\n" "adb $*" >> {log}
[ -z "$GONE" ] || case "$*" in *$GONE*|*get-state*) echo "adb.exe: device 'emulator-5560' not found" >&2; exit 1 ;; esac
case "$*" in *wait-for-device*) sleep 0.5 ;; *"emu kill"*) touch {s.ev}/killed; echo "OK: killing emulator, bye bye" ;; *boot_completed*) echo 1 ;;
  *"dumpsys package"*) n=$(cat "$PENDING" 2>/dev/null || echo 0); [ "$n" = 0 ] || {{ echo $((n - 1)) > "$PENDING"; [ "$n" -gt 2 ] && exit 0; }}
    printf 'Active install sessions:\\n'; [ "$n" = 0 ] || printf '  Session 1:\\n    mAppPackageName=com.jagex.oldscape.andro\\n    id\\n'; printf 'Finalized install sessions:\\n' ;;
  *" install "*) echo "${{INSTALL:-Failure [INSTALL_FAILED_DUPLICATE_PACKAGE]}}" ;; *libosrsrl*) echo 1 ;;
  *"reverse --list"*) [ -n "$NOREVERSE" ] || {{ printf 'emulator-5560 tcp:8443 tcp:8084\nemulator-5560 tcp:8084 tcp:8084\nemulator-5560 tcp:43594 tcp:43594\n'; yes 'emulator-5560 tcp:1 tcp:1' | head -c 200000; }} ;;
  *dumpsys*) echo '  NetworkAgentInfo{{network{{101}}  ni{{MOBILE[NR] CONNECTED extra: }}' ;;
  *"hello-"*) [ -z "$BOOTS" ] || for h in api.runelite.net static.runelite.net; do echo "$h  16"; done ;;
  *"nc -w 15"*) [ -z "$BOOTS" ] || for h in {HOSTS}; do echo "nc: $h:443: No address associated with hostname"; done ;;
  *"am start"*) [ -z "$BOOTS" ] || [ -n "$NOSTART" ] || echo "Status: ${{AMSTATUS:-ok}}" ;; *"echo y"*) [ -z "$BOOTS" ] || [ -n "$DIES" ] || echo y ;; *"ls -1"*) printf 'grounditems.jar\\nopponentinfo.jar\\nquest-helper.jar\\n' ;;
  *"exec-out screencap"*) python3 -c 'import sys;n=300*300;sys.stdout.buffer.write((300).to_bytes(4,"little")*2+bytes(8)+b"".join((0 if sys.argv[1] else i).to_bytes(3,"little")+b"\\xff" for i in range(n)))' "$BLACK" ;; esac""",   # a raw frame: every pixel its own colour, or all black
                 sdk / "emulator/emulator.exe": f'echo "emulator $*" >> {log}; rm -f {s.ev}/killed; echo "emulator: booting on $PWD"',
                 sys32 / "netstat.exe": f"sed -n 's/.*-port \\([0-9]*\\).*/  TCP 127.0.0.1:\\1 0.0.0.0:0 LISTENING 7300/p' {log}; echo '  UDP    0.0.0.0:53             *:*                                    3860'; [ -z \"$STALE\" ] || echo '  UDP    127.0.0.2:53           *:*                                    3070'; for a in $(ls {s.ev}/relays); do echo \"  UDP    $a:53           *:*                                    42${{a##*.}}\"; done",
                 sys32 / "WindowsPowerShell/v1.0/powershell.exe": f'echo "powershell $*" >> {log}; case "$*" in *FreePhysicalMemory*) n=$(cat "$FREE" 2>/dev/null || echo 9000000); printf "%s\\r\\n" "${{n%% *}}"; [ -z "$FREE" ] || echo "${{n#* }}" > "$FREE"; exit 0 ;; esac; echo "relay $ALLOW_DNS" >> {log}; echo "#< CLIXML"; touch {s.ev}/relays/$ALLOW_DNS; echo listening',   # a relay's pid: 42 and its last octet
                 sys32 / "taskkill.exe": f'echo "taskkill $*" >> {log}; rm -f {s.ev}/relays/127.0.0.${{3#42}}',
                 sys32 / "nslookup.exe": f'echo "nslookup $*" >> {log}; [ -n "$NODNS" ] || printf "Name:    api.runelite.net\\r\\nAddress:  10.0.2.2\\r\\n"',
                 sys32 / "tasklist.exe": 'case "$*" in *"PID eq 3860"*) printf \'"svchost.exe","3860","SharedAccess"\\r\\n\' ;; *"PID eq 7300"*) [ -e {s.ev}/killed ] || printf \'"qemu-system-x86_64.exe","7300","Console"\\r\\n\' ;; esac'.replace("{s.ev}", str(s.ev))}   # 7300 exits on emu kill, until the next start
        for f, body in progs.items(): f.write_text("#!/bin/sh\n" + body + "\n"); f.chmod(0o755)
        apk(s.ev / "t.apk"); live(s.env["HD_ROOT"]); (s.ev / "t.devtools.jar").write_text(""); (s.ev / "repack-t.log").write_text(GOOD)
        docker = s.ev / "docker"; docker.write_text(f'#!/bin/sh\necho "docker $*" >> {log}\ncase "$1" in logs) echo listening ;; inspect) [ -z "$ALLOW" ] || echo "true $ALLOW" ;; esac\n'); docker.chmod(0o755)
        s.env.update(ANDROID_SDK=str(sdk), WINDOWS_SYSTEM32=str(sys32), DOCKER=str(docker)); s.env.pop("ADB", None)
        return log

    def test_a_failed_up_stops_its_emulator(s):  # the serial is known from the start, and down runs on the failure
        log = s.fake_windows()
        rc, out = s.row("up"); s.assertNotEqual(rc, 0); s.assertIn("install failed", out)
        s.assertIn("adb -s emulator-5560 emu kill", log.read_text())
        s.assertFalse((Path(s.env["HD_ROOT"]) / "state/x/serial").exists())

    def test_an_emulator_gone_while_booting_ends_up_and_down_restores_nothing(s):  # run 222 start 5: the emulator shut down mid-boot and up waited on boot_completed for 41 minutes
        log = s.fake_windows()
        for gone in ("boot_completed", "dumpsys package", "dumpsys connectivity"):   # run 331 start 8: gone after its boot, up polled the package manager for 15 min
            s.env.update(GONE=gone, INSTALL="Success")
            rc, out = s.row("up"); s.assertNotEqual(rc, 0); s.assertRegex(out, r"the emulator emulator-55\d\d exited while booting")
            s.assertRegex(out, r"restored \(the emulator emulator-55\d\d had exited\)"); s.assertNotIn("RESTORE FAILED", out)
            s.assertFalse((Path(s.env["HD_ROOT"]) / "state/x/serial").exists())

    @unittest.skipUnless(shutil.which("systemd-run") and subprocess.run(["systemctl", "--user", "is-system-running"], capture_output=True).stdout.strip() in (b"running", b"degraded"), "no systemd user manager")
    def test_the_emulator_is_recorded_under_the_runs_slice_until_down(s):  # osrs-harness R5: a run's end stops its Linux processes; the Windows emulator outlives them
        s.fake_windows(); sl = f"hd-run-{os.getpid()}.scope"; rec = Path(s.env["HD_ROOT"]) / "state/winpids" / sl / "7300"
        adb = s.ev / "sdk/platform-tools/adb.exe"; adb.write_text(adb.read_text() + f'case "$*" in *" install "*) cat {rec} > {s.ev}/seen ;; esac\n')
        subprocess.run(["systemd-run", "--user", "--scope", "-q", "--unit", sl[:-6], str(TRACK), "up", "x"], env=s.env, capture_output=True)
        subprocess.run(["systemctl", "--user", "stop", sl])
        s.assertEqual((s.ev / "seen").read_text(), "qemu-system-x86_64.exe\n")   # recorded once adb saw the emulator
        s.assertFalse(rec.exists())                                              # up failed at its install and its down dropped the record

    def test_down_leaves_another_runs_emulator_on_its_port(s):  # run 331: a run's down sent emu kill to its old serial, now another run's emulator
        log = s.fake_windows(); log.write_text("emulator -port 5560\n")   # 5560 listens, held by Windows pid 7300
        st = Path(s.env["HD_ROOT"]) / "state/x"; st.mkdir(parents=True)
        for rec, killed, said in (("9999", False, "restored (the emulator emulator-5560 had exited)"), ("7300", True, "restored")):
            (st / "serial").write_text("emulator-5560\n"); (st / "emulator.winpid").write_text(rec + "\n")
            rc, out = s.row("down"); s.assertEqual((rc, out.strip()), (0, said))
            s.assertEqual("emu kill" in log.read_text(), killed); s.assertFalse((st / "serial").exists())

    def test_up_over_a_recorded_live_mobile_downs_it_first(s):  # fault 655: up over a still-running emulator of the slug booted a second and overwrote its record, so down stopped only the second
        log = s.fake_windows(); log.write_text("emulator -port 5560\n")   # the first up's emulator still runs on 5560 (Windows pid 7300), its app dead
        st = Path(s.env["HD_ROOT"]) / "state/x"; st.mkdir(parents=True); (st / "serial").write_text("emulator-5560\n"); (st / "emulator.winpid").write_text("7300\n")
        rc, out = s.row("up"); s.assertNotEqual(rc, 0); s.assertIn("still recorded: down first", out)   # the install fails: up's own down follows
        calls = log.read_text()
        s.assertLess(calls.index("adb -s emulator-5560 emu kill"), calls.index("-port 5562"))   # the first stopped before the second boots
        s.assertIn("adb -s emulator-5562 emu kill", calls); s.assertFalse((st / "serial").exists()); s.assertFalse((st / "emulator.winpid").exists())

    def test_down_waits_for_the_emulator_to_exit(s):  # down returns once the emulator's Windows process is gone; the console refusing emu kill, its recorded process is ended
        log = s.fake_windows(); log.write_text("emulator -port 5560\n")
        st = Path(s.env["HD_ROOT"]) / "state/x"; st.mkdir(parents=True); (st / "serial").write_text("emulator-5560\n"); (st / "emulator.winpid").write_text("7300\n")
        adb = s.ev / "sdk/platform-tools/adb.exe"; adb.write_text(adb.read_text().replace('touch ' + str(s.ev) + '/killed; echo "OK: killing emulator, bye bye"', 'echo "error: could not connect to TCP port 5560"'))
        tk = s.ev / "sys32/taskkill.exe"; tk.write_text(tk.read_text() + f"\ntouch {s.ev}/killed\n")
        rc, out = s.row("down"); s.assertEqual((rc, out.strip()), (0, "restored"))
        s.assertIn("taskkill /F /PID 7300 /FI IMAGENAME eq qemu*", log.read_text()); s.assertTrue((s.ev / "killed").exists())

    def test_the_emulator_exit_wait_reads_the_whole_listing(s):  # fault 695: grep -q's early exit SIGPIPEd tasklist, and pipefail read a listed qemu as gone
        n = s.ev / "n"; tl = s.ev / "tasklist.exe"; fn = "\n".join(f + TRACK.read_text().split("\n" + f)[1].split("\n}")[0] + "\n}" for f in ("interop() {", "kill_emu() {"))
        tl.write_text(f'#!/bin/bash\nset -e\necho >> {n}; [ $(wc -l < {n}) -lt 3 ] || {{ echo "INFO: No tasks"; exit; }}\necho \'"qemu-system-x86_64.exe","7300"\'; for i in {{1..20000}}; do echo "another line"; done\n'); tl.chmod(0o755)
        r = subprocess.run(["bash", "-c", f"set -euo pipefail; sys32={s.ev}\nA() {{ echo OK; }}; sleep() {{ :; }}\n{fn}\nkill_emu 7300; echo gone"], capture_output=True, text=True)
        s.assertEqual((r.stdout, len(n.read_text())), ("gone\n", 3), r.stderr)   # listed twice, then gone

    def test_install_waits_for_a_pending_install(s):  # INSTALL_FAILED_DUPLICATE_PACKAGE: install once the dump shows no session of the app
        log = s.fake_windows(); s.env["INSTALL"] = "Success"
        pending = s.ev / "pending"; pending.write_text("4"); s.env["PENDING"] = str(pending)   # 2 dumps before the manager is up, 2 with a session
        s.row("up")
        calls = log.read_text().splitlines(); i = next(n for n, c in enumerate(calls) if c.startswith("adb -s emulator-5560 install "))
        s.assertEqual(sum("dumpsys package" in c for c in calls[:i]), 5)

    def test_up_maps_the_apks_loopback_to_the_live_central_and_game(s):  # h-ref-apk-jav-config-central: the APK reads Central's jav_config at 127.0.0.1:8443, no sidecar
        log = s.fake_windows(); s.env.update(INSTALL="Success", BOOTS="1")
        m = Path(tempfile.mkdtemp()); s.addCleanup(shutil.rmtree, m); (m / "tools").mkdir(); place(m / "tools")   # a stub login: never the real adb
        (m / "tools/mobile_login.py").write_text("raise SystemExit(1)\n"); subprocess.run(["git", "init", "-q", str(m)], check=True)
        up = lambda: subprocess.run([str(m / "tools/track.sh"), "up", "x"], env=s.env, capture_output=True, text=True)
        up(); calls = log.read_text()
        s.assertIn("adb -s emulator-5560 reverse tcp:8443 tcp:8084\n", calls); s.assertIn("adb -s emulator-5560 reverse tcp:43594 tcp:43594\n", calls); s.assertIn("adb -s emulator-5560 reverse tcp:8084 tcp:8084\n", calls)   # h-live-mobile-world-list: jav_config's world list on Central's plain http port
        s.assertLess(calls.index("reverse tcp:8443"), calls.index("files/plugins"))   # before the app first starts
        s.assertNotIn("am start", calls)   # boot makes files/ itself: the app starts once, in mobile_login
        s.env["NOREVERSE"] = "1"; r = up(); s.assertNotEqual(r.returncode, 0); s.assertIn("adb reverse did not map tcp:8443 to tcp:8084 on emulator-", r.stdout + r.stderr)
        apk(s.ev / "t.apk", endpoint=b"http://10.0.2.2:8080/jav_config.ws?m=0&p=jagex.comxxxxxxxxx")
        rc, out = s.row("up"); s.assertEqual(rc, 1); s.assertIn("does not read jav_config from http://127.0.0.1:8443", out)

    def test_boot_pushes_the_changes_own_devtools_jar(s):  # built with the APK, kept beside it by T; never the main checkout's
        log = s.fake_windows(); s.env.update(INSTALL="Success", BOOTS="1")
        m = Path(tempfile.mkdtemp()); (m / "tools").mkdir(); place(m / "tools")   # a stub login: never the real adb
        (m / "tools/mobile_login.py").write_text("raise SystemExit(1)\n"); subprocess.run(["git", "init", "-q", str(m)], check=True)
        up = subprocess.run([str(m / "tools/track.sh"), "up", "x"], env=s.env, capture_output=True, text=True)
        pushes = [c for c in log.read_text().splitlines() if "push" in c and "devtools.jar" in c]
        s.assertEqual(len(pushes), 1, up.stdout + up.stderr); s.assertIn("t.devtools.jar", pushes[0]); s.assertNotIn("plugins-extra", pushes[0])
        (s.ev / "t.devtools.jar").unlink()
        rc, out = s.row("up"); s.assertEqual(rc, 1); s.assertIn("no APK or devtools jar for t", out)

    def test_down_stops_the_login_of_a_killed_up(s):  # up's caller died mid-login: down leaves no mobile_login.py of the change alive, and stops no other change's
        s.fake_windows(); s.env.update(INSTALL="Success", BOOTS="1")
        m = Path(tempfile.mkdtemp()); (m / "tools").mkdir(); place(m / "tools")
        (m / "tools/mobile_login.py").write_text("import sys, time\nif sys.argv[1] != 'seed': time.sleep(600)\n"); subprocess.run(["git", "init", "-q", str(m)], check=True)   # the seed passes, the login hangs
        other = subprocess.Popen(["python3", str(m / "tools/mobile_login.py"), "x-2"])   # another change's login
        up = subprocess.Popen([str(m / "tools/track.sh"), "up", "x"], env=s.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        alive = lambda p: Path(f"/proc/{p}/stat").exists() and Path(f"/proc/{p}/stat").read_text().split(") ")[1][0] != "Z"
        login = lambda: subprocess.run(["pgrep", "-f", r"mobile_login\.py x$"], capture_output=True, text=True).stdout.split()
        for _ in range(600):
            if login(): break
            time.sleep(0.05)
        p = int(login()[0]); s.assertTrue(alive(p))
        up.kill(); up.wait(); s.assertTrue(alive(p))   # the killed shell ran no trap: the login outlives it
        subprocess.run([str(m / "tools/track.sh"), "down", "x"], env=s.env, capture_output=True)
        for _ in range(200):
            if not alive(p): break
            time.sleep(0.05)
        s.assertFalse(alive(p)); s.assertTrue(alive(other.pid))
        other.kill(); other.wait()
        shutil.rmtree(m, ignore_errors=True)

    def test_up_refuses_an_apk_not_carrying_the_live_modulus_before_boot(s):  # every APK since 2026-10-31 18:32Z met 'Invalid RSA check' as its first sign
        log = s.fake_windows(); live(s.env["HD_ROOT"], "9fe5d348" + "cd" * 124)
        rc, out = s.row("up"); s.assertEqual(rc, 1)
        s.assertIn("refused: t.apk carries modulus 8555c56c, the live stack (state/live/tree.json) 9fe5d348", out)
        s.assertFalse(log.exists())                                             # nothing booted: no Windows program ran
        (Path(s.env["HD_ROOT"]) / "state/live/tree.json").write_text("{}")   # live deployed before its key pair
        rc, out = s.row("up"); s.assertEqual(rc, 1); s.assertIn("the live stack (state/live/tree.json) none, deployed before its key pair", out)

    def test_up_refuses_an_apk_of_another_revision_than_the_live_stack_serves(s):  # h-measure-client-revision-mismatch: a 241 APK sat at 'connecting to update server' on a 242 stack
        log = s.fake_windows(); root = Path(s.env["HD_ROOT"])   # its APK 241.4
        (root / "state/live/tree.json").write_text('{"modulus": "%s", "revision": "242"}' % MOD)
        rc, out = s.row("up"); s.assertEqual(rc, 1); s.assertIn("refused: t.apk is client revision 241, the live stack (state/live/tree.json) serves 242", out)
        s.assertFalse(log.exists())                                             # refused before boot: nothing ran on Windows
        (root / "state/live/tree.json").write_text('{"modulus": "%s"}' % MOD); (root / "state/live/game.yml").write_text("revision: 242\n")   # a record from before the field: its game.yml
        rc, out = s.row("up"); s.assertIn("serves 242", out)
        (root / "state/live/game.yml").write_text("revision: 241\n")
        rc, out = s.row("up"); s.assertNotIn("refused", out)                    # one revision: up goes on to boot

    def test_build_takes_the_live_pair_and_rebuilds_an_apk_of_another_key(s):  # a cached APK of the same T kept a stale modulus
        b = BUILD.read_text()
        s.assertIn("MODULUS=$m SERVER=$server OPENRUNE=1 LOCAL_AUTH=1 DEBUGGABLE=1 tools/repack.sh", b); s.assertIn("\nserver=127.0.0.1:8443 ", b)   # h-ref-apk-jav-config-central: Central's jav_config, no sidecar
        s.assertIn('&& carries "$ev/$T.apk" "$m" && carries "$ev/$T.apk" "http://$server/jav_config.ws"; then', b.split("\nbuild() {")[1].split("\n}")[0])
        fn = "\n".join(l for l in b.splitlines() if l.startswith(("pair=", "modulus()", "carries()")))
        run = lambda f: subprocess.run(["bash", "-c", f"set -euo pipefail\nroot={s.env['HD_ROOT']}\n{fn}\ncarries {f} \"$(modulus)\""], capture_output=True, text=True).returncode
        apk(s.ev / "a.apk"); apk(s.ev / "b.apk", "9fe5d348" + "cd" * 124); live(s.env["HD_ROOT"])
        s.assertEqual((run(s.ev / "a.apk"), run(s.ev / "b.apk")), (0, 1))
        for f in ("repack.sh", "release-dev.sh", "build/build.sh", "track.sh"):   # one source: no default reads another repo's key
            s.assertNotRegex((TRACK.parent / f).read_text(), r"SERVER_TOOLS:-|server-tools/(src|sidecar|scripts)")
        r = (TRACK.parent / "release-dev.sh").read_text()
        s.assertIn('grep -aF "$MODULUS" >/dev/null || die', r); s.assertIn('openssl pkey -in "$pair/game.key"', r)

    def test_release_name_is_osrs_build_then_our_version(s):  # h-release-version-osrs-build: 242.3-v1.0, the build read, never typed
        r = (TRACK.parent / "release-dev.sh").read_text()
        fn = r[r.index("\nrelease_name() {"):]; fn = fn[:fn.index("\n}\n") + 3]
        (s.ev / "apktool.yml").write_text("versionInfo:\n  versionCode: 24203008\n  versionName: '242.3'\n")
        tags = "v0.1.0\nv0.1.0-dev.1\nv0.1.2\n242.3-v0.1.3-dev.2\n"
        def name(version, tags=tags):
            (s.ev / "VERSION").write_text(version + "\n")
            p = subprocess.run(["bash", "-c", f"{fn}\nrelease_name {s.ev}/apktool.yml {s.ev}/VERSION"], input=tags, capture_output=True, text=True)
            return p.stdout.strip() if p.returncode == 0 else None
        s.assertEqual([name(v) for v in ("0.1.3", "1.0", "1.0.1", "0.1.2", "0.1.0", "x")], ["242.3-v0.1.3", "242.3-v1.0", "242.3-v1.0.1", None, None, None])
        s.assertIsNone(name("1.0", "242.3-v1.0\n"))   # a released name is never built again
        s.assertIn('tag="$name-dev.$n"', r); s.assertIn('"$work/osrs-runelite-$tag.apk"', r); s.assertIn('--title "osrs-runelite $tag (dev build)"', r)
        s.assertIn("needs an OpenRune server of revision ${osrs%%.*}", r); s.assertNotIn("241.4", r)

    def test_build_keeps_the_desktop_devtools_jar(s):  # the classes jar before dexing: the server track's desktops load it
        b = BUILD.read_text().split("\nbuild() {")[1].split("\n}")[0]
        s.assertIn('[ -f "$ev/$T.devtools-desktop.jar" ]', b)
        s.assertIn('cp "$copy/re/devtools-build/devtools.jar" "$ev/$T.devtools-desktop.jar"', b)

    def test_build_copy_owns_its_decoded_apk_tree(s):  # repack.sh rm -rf's and patches re/apk in place: a shared one races
        b = BUILD.read_text().split("\nbuild() {")[1].split("\n}")[0]
        lines = "\n".join(l for l in b.splitlines() if l.strip().startswith(("for e in", "for n in")))
        with tempfile.TemporaryDirectory() as d:
            repo, copy = Path(d, "repo"), Path(d, "copy")
            for n in ("apk", "keys", "host"): (repo / "re" / n).mkdir(parents=True)
            (copy / "re").mkdir(parents=True); (copy / "re/apk").symlink_to(repo / "re/apk")   # a copy made before the change
            subprocess.run(["bash", "-c", f"set -euo pipefail\nrepo={repo}\ncopy={copy}\n{lines}"], check=True)
            s.assertFalse((copy / "re/apk").exists()); s.assertTrue((copy / "re/keys").is_symlink()); s.assertFalse((copy / "re/host").exists())

    def test_up_holds_deploys_off_until_down(s):  # h-deploy-spares-live-judge: a judge's mobile plays on the live stack from up to down
        t = TRACK.read_text(); up = t.split("\nup() {")[1].split("\n}")[0]; down = t.split("\ndown() {")[1].split("\n}")[0]
        s.assertLess(up.index('record live=1 mobile=1'), up.index('flock -s "$root/state/live/stack.lock" true')); s.assertLess(up.index("stack.lock"), up.index("  boot"))
        s.assertLess(down.index('record -mobile'), down.index("s=$(serial) || return 0"))   # cleared also when no emulator came up

    def test_the_mobile_keeps_its_live_desktops_record(s):  # h-mobile-desktop-port-7780: a mobile up rewrote up.json whole, dropping the live desktop's token: its login met 401
        t = TRACK.read_text(); fn = "record() {" + t.split("\nrecord() {")[1].split("--clear; }\n")[0] + "--clear; }"
        atomic = next(l for l in t.splitlines() if l.startswith("atomic()"))
        st = Path(tempfile.mkdtemp()); s.addCleanup(shutil.rmtree, st); f = st / "up.json"
        run = lambda *a: subprocess.run(["bash", "-c", f"set -euo pipefail\nhd='echo hd'; slug=x\nstate={st}\n{atomic}\n{fn}\nrecord \"$@\"", "-", *a], capture_output=True, text=True, check=True).stdout
        f.write_text(json.dumps({"token": "tk", "desktops": "desktop1:7780", "live": "1"}))
        s.assertEqual(run("live=1", "mobile=1"), f"hd stack x {f}\n")
        s.assertEqual(json.loads(f.read_text()), {"token": "tk", "desktops": "desktop1:7780", "live": "1", "mobile": "1"})
        run("-mobile"); s.assertEqual(json.loads(f.read_text())["token"], "tk")   # the mobile's down leaves the desktop's record
        f.write_text(json.dumps({"mobile": "1", "desktops": ""}))
        s.assertEqual(run("-mobile"), "hd stack x --clear\n"); s.assertFalse(f.exists())   # nothing plays: the record and its row go

    def test_emulator_has_no_console_window(s):  # started directly, not through cmd's start; its output is the run's log
        log = s.fake_windows(); s.row("up")
        s.assertNotIn("cmd.exe", TRACK.read_text())
        s.assertIn("emulator -avd Agent_Lite", log.read_text())
        s.assertIn("emulator: booting", (Path(s.env["HD_ROOT"]) / "state/x/emulator.log").read_text())

    def test_avd_prepares_the_state_every_start_inherits(s):  # h-mobile-light-avd: one writable boot; no tap of a prompt or the launcher's ANR at any start
        log = s.fake_windows(); home = s.ev / "avd"; s.env["ANDROID_AVD_HOME"] = str(home)
        rc, out = s.row("avd"); s.assertEqual(rc, 1); s.assertIn("no system-images/android-37.0/google_apis/x86_64", out)
        (s.ev / "sdk/system-images/android-37.0/google_apis/x86_64").mkdir(parents=True)
        (s.ev / "sys32/tasklist.exe").write_text(f'#!/bin/sh\ngrep -q "emu kill" {log} || printf \'"qemu-system-x86_64.exe","7300","Console"\\r\\n\'\n')   # gone once killed
        rc, out = s.row("avd"); s.assertEqual(rc, 0, out); calls = log.read_text()
        s.assertEqual((home / "Agent_Lite.avd/config.ini").read_text(), (TRACK.parent / "Agent_Lite.ini").read_text())
        s.assertIn("emulator -avd Agent_Lite -lowram -no-boot-anim -gpu host -feature GuestAngle -port 5560", calls)   # writable: no -read-only
        for c in ("settings put secure immersive_mode_confirmations confirmed", "settings put global hide_error_dialogs 1", "settings put global animator_duration_scale 0",
                  "pm disable-user --user 0 com.google.android.apps.nexuslauncher", "am set-debug-app --persistent com.android.chrome", "--disable-fre", "svc wifi disable"):
            s.assertIn(c, calls)
        s.assertLess(calls.index("--disable-fre"), calls.index("emu kill"))
        s.assertNotIn('"Got it"', (TRACK.parent / "mobile_login.py").read_text())

    def test_login_acts_on_the_screen_it_reads(s):  # the issuer's sign-in by LoginIndex and the focused window; an unknown screen or a refusal is FAILED, never a wait
        import importlib.util; spec = importlib.util.spec_from_file_location("mobile_login", TRACK.parent / "mobile_login.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        app, chrome = m.PKG, "com.android.chrome"
        flow = [("LOGIN_SCREEN", 0, app, {}), ("LOGIN_SCREEN", 12, app, {}),
                ("LOGIN_SCREEN", 30, chrome, {}), ("LOGIN_SCREEN", 10, app, {}), ("LOGGING_IN", 30, app, {}), ("LOGGED_IN", 30, app, {})]
        s.assertEqual([m.step(*f)[:2] for f in flow], [("tap", "Existing User"), ("tap", "Accept"), ("wait",), ("tap", "Play Now"), ("wait",), ("done",)])
        s.assertEqual(m.step("LOGIN_SCREEN", 9, app, {})[0], "fail")                                      # the server's refusal
        s.assertEqual(m.step("LOGIN_SCREEN", 4, app, {})[0], "fail")                                      # a login screen it does not know
        s.assertEqual(m.step("LOGIN_SCREEN", 30, "com.android.settings", {"x": (1, 1)})[0], "fail")       # a window it does not know
        s.assertEqual(m.step("UNKNOWN", -1, m.HOME, {})[0], "wait")                                       # the app's window has not taken focus yet
        s.assertEqual(m.step("LOGIN_SCREEN", 0, "", {})[0], "wait")                                        # no focused window: never the app's canvas tapped blind
        s.assertEqual(m.step("LOGIN_SCREEN", 10, m.HOME, {})[0], "fail")                                  # the app left for the home
        s.assertEqual(m.step("LOGIN_SCREEN", 30, chrome, {"Use without an account": (540, 2085)})[0], "wait")   # no first-run tap: the prepared AVD's Chrome skips it
        s.assertEqual(m.step("LOGIN_SCREEN", 30, "Application", {"Chrome isn't responding": (1, 1), "Wait": (1, 3)})[0], "fail")   # no Wait tap: the prepared AVD hides ANR dialogs; one shown is FAILED
        s.assertEqual(m.step("LOGIN_SCREEN", 30, chrome, {"ERR_CONNECTION_REFUSED": (1, 1)})[0], "fail")  # the issuer unreachable
        s.assertEqual(m.step("UNKNOWN", -1, app, {}, 1000)[0], "fail")                                   # the app's start error page
        s.assertEqual(m.step("UNKNOWN", -1, app, {}, 5)[0], "wait")                                      # a start state RuneLite has no name for
        s.assertEqual(m.step("LOADING", 30, app, {}, 25, "h1m", lost=True), ("fail", "the game server lost h1m's session while the app was LOADING"))   # run 293: LOADING (20%) for 78 min after it
        form = {"Username": (1, 1), "Password": (1, 2), "Sign in": (1, 3)}; name = m.account("x")
        f = lambda u, uf, p, pf: {"Username": (u, uf, 5, 1), "Password": (p, pf, 5, 2)}
        on = lambda fields, posted=False: m.step("LOGIN_SCREEN", 30, chrome, {**form, **{t: (5, 1) for t, *_ in fields.values() if t}}, None, name, fields, posted)
        s.assertEqual(on(f("", False, "", False))[:2], ("tap", "Username field"))                          # the field itself, never its label
        s.assertEqual(on(f("", True, "", False)), ("type", "Username"))                                     # typed once focused
        s.assertEqual(on(f(name[:4], True, "", False)), ("type", "Username"))                               # still landing: main types once per screen
        s.assertEqual(on(f(name, True, "", False))[:2], ("tap", "Password field"))
        s.assertEqual(on(f(name, False, "", True)), ("type", "Password"))
        s.assertEqual(on(f(name, False, name, True))[:2], ("tap", "Sign in"))                              # both read back holding the name
        s.assertEqual(on(f("", False, name, False))[:2], ("tap", "Username field"))                        # run 289: the name among the labels, the Username empty: not posted
        s.assertEqual(on(f("x", True, "", False))[0], "fail")                                               # a field holding another text
        s.assertEqual(on(f(name, False, name, False), True), ("wait",))                                     # posted: the form leaves next
        s.assertEqual(on(f("", False, name, False), True), ("wait",))                                       # the posted page while the redirect hands over (seen live: Username cleared)
        s.assertEqual(on(f("", False, "", False), True)[0], "fail")                                         # Central's 401 answers its form again
        ask = {**form, name: (5, 1), "Continue to Old School RuneScape?": (5, 9), "This site wants to open the Old School RuneScape app": (5, 10), "Continue": (9, 11)}
        s.assertEqual(m.step("LOGIN_SCREEN", 30, chrome, ask, None, name, f(name, False, name, False), True), ("tap", "Chrome's Continue to the app", 9, 11))   # run 310 start 6: the post answered after 15 s
        s.assertEqual(m.step("LOGIN_SCREEN", 30, chrome, {**form, name: (5, 1)}, None, name, f(name, False, name, False), True, True)[0], "fail")   # its message gone by its timer: never a wait with no end
        s.assertTrue(re.search(m.ASKED_OUT, "W cr_MessageQueueManager: Removed message with ID 31 and key org.chromium.ui.modelutil.PropertyModel@42bf7b9 from queue because of reason 3."))
        tip = m.step("LOGIN_SCREEN", 30, chrome, {**form, "Please fill out this field.": (1, 1)}, None, name, f("", True, name, False), True)
        s.assertEqual(tip, ("fail", "Central's form did not post: Please fill out this field."))           # run 289's stuck form
        s.assertEqual(m.step("LOGIN_SCREEN", 30, chrome, form, None, name, {})[0], "fail")                  # a form without its fields
        lab, fields = m.views('<node text="Username " class="android.widget.TextView" bounds="[0,0][10,10]" /><node NAF="true" text="" class="android.widget.EditText" focused="true" bounds="[20,0][40,10]" hint="Username" />')
        s.assertEqual((lab, fields), ({"Username": (5, 5)}, {"Username": ("", True, 30, 5)}))
        s.assertNotEqual(name, m.account("y")); s.assertLessEqual(len(name), 12)                          # one account per slug, a login name's length

    def test_login_takes_only_the_devices_answer_as_the_apps_death(s):  # run 331: under load an adb read came back empty and the live app was called dead
        adb = s.ev / "adb.exe"; adb.write_text('#!/bin/sh\ncase "$*" in *"am start"*) echo "Status: ok" ;; *logcat*-s*) echo "I osrsrl-host: GameStateChanged LOGGED_IN" ;; *pidof*) [ -z "$DEAD" ] || echo none ;; esac\n'); adb.chmod(0o755)
        run = lambda **e: subprocess.run(["python3", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import mobile_login; print(mobile_login.main('x'))", str(TRACK.parent)],
                                         env={**s.env, "ADB": str(adb), "ANDROID_SERIAL": "emulator-5560", **e}, capture_output=True, text=True).stdout.strip()
        s.assertEqual(run(), "LOGGED_IN"); s.assertEqual(run(DEAD="1"), "FAILED: the app died")

    def test_login_ends_when_a_deploy_recreates_the_live_stack(s):  # h-measure-client-revision-mismatch: a 241 APK on the 242 stack deployed under it sat UNKNOWN, no screen ending the wait
        adb = s.ev / "adb.exe"; adb.write_text('#!/bin/sh\ncase "$*" in *"am start"*) echo "Status: ok" ;; *logcat*-s*) echo "I osrsrl-host: GameStateChanged UNKNOWN" ;; *pidof*) echo 1234 ;; *mCurrentFocus*|*"dumpsys window"*) echo "mCurrentFocus=Window{1 u0 com.jagex.oldscape.android/x}" ;; esac\n'); adb.chmod(0o755)
        bin_ = s.ev / "bin"; bin_.mkdir(); (bin_ / "docker").write_text('#!/bin/sh\necho "/osrs-openrune $STARTED"\n'); (bin_ / "docker").chmod(0o755)   # docker inspect of the recorded stack
        (Path(s.env["HD_ROOT"]) / "state/live").mkdir(parents=True); (Path(s.env["HD_ROOT"]) / "state/live/tree.json").write_text('{"containers": ["osrs-openrune"]}')
        run = lambda started: subprocess.run(["python3", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import mobile_login; print(mobile_login.main('x', start='2026-11-13T03:42:12'))", str(TRACK.parent)],
                                             env={**s.env, "ADB": str(adb), "ANDROID_SERIAL": "emulator-5560", "PATH": f"{bin_}:{os.environ['PATH']}", "STARTED": started}, capture_output=True, text=True, timeout=60).stdout.strip()
        s.assertEqual(run("2026-11-13T03:44:31.5Z"), "FAILED: a deploy recreated the live stack (osrs-openrune) while the app was UNKNOWN")   # started after the login's start

    def test_a_seeded_start_taps_play_now_alone(s):  # h-mobile-token-login: the app starts signed in; a sign-in screen or the browser means the seed was not taken
        import importlib.util; spec = importlib.util.spec_from_file_location("mobile_login", TRACK.parent / "mobile_login.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        app, on = m.PKG, lambda st, ix, pkg=m.PKG: m.step(st, ix, pkg, {}, browser=False)[:2]
        flow = [("UNKNOWN", -1), ("LOGIN_SCREEN", 30), ("LOGIN_SCREEN", 10), ("LOGIN_SCREEN", 37), ("LOGIN_SCREEN", 30), ("LOGGING_IN", 30), ("LOADING", 30), ("LOGGED_IN", 30)]   # logcat-seeded-up.txt
        s.assertEqual([on(*f) for f in flow], [("wait",), ("wait",), ("tap", "Play Now"), ("wait",), ("wait",), ("wait",), ("wait",), ("done",)])
        for ix in (0, 12):
            s.assertEqual(on("LOGIN_SCREEN", ix)[0], "fail")                                                  # Existing User, Accept: never tapped
        s.assertEqual(on("LOGIN_SCREEN", 30, "com.android.chrome")[0], "fail")                                # no browser

    def test_seed_writes_centrals_session_as_the_apps_saved_sign_in(s):  # ta/m: SharedPreferences AuthState, key state; minted as the app's sign-in mints it
        import http.server, threading, json, base64, xml.etree.ElementTree as ET
        idt = "h." + base64.urlsafe_b64encode(json.dumps({"sub": "n", "exp": 1794323671}).encode()).decode().rstrip("=") + ".s"; seen = []
        class Central(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"])).decode(); seen.append((self.path, body))
                if self.path == "/oauth2/auth":
                    ok = "username=hn&password=hn" in body
                    self.send_response(302 if ok else 401); ok and self.send_header("Location", "com.jagex.mobilesdk.android.osrs:/oauth2redirect?code=c1&state=up"); self.end_headers(); return
                out = {"/oauth2/token": {"access_token": "a1", "expires_in": 86400, "refresh_token": "r1", "id_token": idt}, "/game-session/v1/sessions": {"sessionId": "s1"}}[self.path]
                self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(out).encode())
        srv = http.server.HTTPServer(("127.0.0.1", 0), Central); threading.Thread(target=srv.serve_forever, daemon=True).start(); s.addCleanup(srv.shutdown)
        import importlib.util; spec = importlib.util.spec_from_file_location("mobile_login", TRACK.parent / "mobile_login.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        m.CENTRAL = srv.server_address[1]
        st = json.loads(ET.fromstring(m.auth_state("hn").split("?>", 1)[1]).find("string[@name='state']").text)
        s.assertEqual({k: st[k] for k in ("version", "access_Token", "refresh_Token", "identity_Token", "identity_token_expires", "session_Id")},
                      {"version": "1.0", "access_Token": "a1", "refresh_Token": "r1", "identity_Token": idt, "identity_token_expires": 1794323671000, "session_Id": "s1"})
        s.assertGreater(st["token_expires"], time.time() * 1000 + 86000 * 1000)   # fresh: the SDK hands it out without a refresh
        s.assertIn("client_id=com_jagex_auth_mobile_android_osrs", seen[0][1]); s.assertEqual(seen[2], ("/game-session/v1/sessions", json.dumps({"idToken": idt})))
        with s.assertRaises(SystemExit) as e: m.auth_state("other")
        s.assertIn("Central refused the sign-in of other (401)", str(e.exception))

    def test_up_seeds_before_the_apps_start_and_browser_skips_it(s):  # the seed after the plugins, the login after it; up <slug> browser signs in at the form
        s.fake_windows(); s.env.update(INSTALL="Success", BOOTS="1")
        m = Path(tempfile.mkdtemp()); s.addCleanup(shutil.rmtree, m); (m / "tools").mkdir(); place(m / "tools"); args = m / "args"
        (m / "tools/mobile_login.py").write_text(f"import sys\nopen({str(args)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\nprint('LOGGED_IN')\n"); subprocess.run(["git", "init", "-q", str(m)], check=True)
        for extra, want in (([], "seed x\nx\n"), (["browser"], "x browser\n")):
            args.write_text(""); r = subprocess.run([str(m / "tools/track.sh"), "up", "x", *extra], env=s.env, capture_output=True, text=True)
            s.assertEqual(r.returncode, 0, r.stdout + r.stderr); s.assertEqual(args.read_text(), want)
            subprocess.run([str(m / "tools/track.sh"), "down", "x"], env=s.env, capture_output=True)

    def test_up_fails_on_a_black_scene(s):  # h-lite-avd-black-scene: logged in, the scene must draw; only the overlays' colours fail the up
        s.fake_windows(); s.env.update(INSTALL="Success", BOOTS="1", BLACK="1")
        m = Path(tempfile.mkdtemp()); s.addCleanup(shutil.rmtree, m); (m / "tools").mkdir(); place(m / "tools")
        (m / "tools/mobile_login.py").write_text("print('LOGGED_IN')\n"); subprocess.run(["git", "init", "-q", str(m)], check=True)
        r = subprocess.run([str(m / "tools/track.sh"), "up", "x"], env=s.env, capture_output=True, text=True)
        s.assertEqual(r.returncode, 1, r.stdout + r.stderr); s.assertIn("the game scene draws black on emulator-5560", r.stderr); s.assertNotIn("LOGGED_IN emulator", r.stdout)

    def test_concurrent_boots_take_distinct_ports(s):
        log = s.fake_windows(); (Path(s.env["HD_ROOT"]) / "harness/changes/y.md").write_text("")
        ps = [subprocess.Popen([str(TRACK), "up", g], env=s.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for g in ("x", "y")]
        for p in ps: p.wait()
        s.assertEqual(sorted(re.findall(r"-port (\d+)", log.read_text())), ["5560", "5562"])
        s.assertEqual(log.read_text().count("emu kill"), 2)
        s.assertEqual(sorted(re.findall(r"-dns-server (\S+)", log.read_text())), ["127.0.0.2", "127.0.0.3"])   # each its own relay

    def test_a_concurrent_boot_leaves_a_live_emulators_relay_address(s):  # fault 837: down ends the relay before the emulator, and an up in between gave its own emulator the same address
        log = s.fake_windows(); (Path(s.env["HD_ROOT"]) / "harness/changes/y.md").write_text("")
        until = lambda c: f"until {c} || [ -e {s.ev}/ended ]; do sleep 0.05; done"   # an up that ended early releases the other
        ps1 = s.ev / "sys32/WindowsPowerShell/v1.0/powershell.exe"; adb = s.ev / "sdk/platform-tools/adb.exe"
        ps1.write_text(ps1.read_text().replace("#!/bin/sh\n", f'#!/bin/sh\ncase "$*" in *FreePhysicalMemory*) mkdir {s.ev}/first 2>/dev/null || {until(f"grep -q taskkill {log}")} ;; esac\n', 1))   # the second boot goes on once the first's relay is ended
        adb.write_text(adb.read_text().replace("#!/bin/sh\n", f'#!/bin/sh\ncase "$*" in *"emu kill"*) {until(f"[ $(grep -c -- -dns-server {log}) = 2 ]")} ;; esac\n', 1))   # the first's emulator lives until the second's has started
        ps = [subprocess.Popen([str(TRACK), "up", g], env=s.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for g in ("x", "y")]
        while all(p.poll() is None for p in ps): time.sleep(0.05)
        (s.ev / "ended").touch(); [p.wait() for p in ps]; calls = log.read_text(); kill = calls.index("emu kill")
        s.assertLess(calls.index("taskkill"), calls.rindex("-dns-server")); s.assertLess(calls.index("-dns-server"), calls.rindex("-dns-server"))
        s.assertLess(calls.rindex("-dns-server"), kill)   # both emulators alive at once, the first's relay gone
        s.assertEqual(re.findall(r"-port (\d+) -dns-server (\S+)", calls), [("5560", "127.0.0.2"), ("5562", "127.0.0.3")]); s.assertEqual(calls.count("emu kill"), 2)

    def test_a_boot_waits_for_its_guest_ram_on_windows(s):  # h-mobile-login-page-39-again: emulators past Windows' memory paged the WSL VM out, freezing the server past the app's 10 s timeouts
        log = s.fake_windows(); free = s.ev / "free"; free.write_text("1000000 2097152"); s.env["FREE"] = str(free)   # KB: 976 MB, then 2048 MB (Agent_Lite.ini hw.ramSize)
        rc, out = s.row("up"); s.assertIn("waiting for 2048 MB available on Windows (now 976 MB)", out)
        calls = log.read_text(); s.assertEqual(calls.count("FreePhysicalMemory"), 2); s.assertLess(calls.rindex("FreePhysicalMemory"), calls.index("emulator -avd"))
        free.write_text("oops oops"); rc, out = s.row("up"); s.assertNotEqual(rc, 0); s.assertIn("Windows available memory unread: oops", out)
        free.write_text(" 2097152"); rc, out = s.row("up"); s.assertIn("(now unread)", out); s.assertNotIn("memory unread", out)   # an empty read (WSL interop's accept4 failed) is read again

    def test_a_running_emulator_holds_no_lock(s):  # the port lock ends when adb sees the emulator, not when it exits
        log = s.fake_windows(); emu = s.ev / "sdk/emulator/emulator.exe"
        emu.write_text(emu.read_text() + "exec sleep 5\n")
        subprocess.run([str(TRACK), "up", "x"], env=s.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)   # returns while it runs
        r = subprocess.run(["flock", "-n", str(Path(s.env["HD_ROOT"]) / "state/emulator-port.lock"), "true"])
        s.assertEqual(r.returncode, 0)

    def test_check_blocked(s):  # up's check: the two RuneLite hosts answer TLS, every other host fails to resolve, no public address connects
        st = Path(s.env["HD_ROOT"]) / "state/x"; st.mkdir(parents=True); (st / "serial").write_text("emulator-5560\n")
        src = TRACK.read_text(); var = lambda n: re.search(rf'^{n}="([^"]+)"', src, re.M).group(1).split()
        hosts, allowed = var("hosts"), var("allowed")
        s.assertEqual(set(allowed), {"api.runelite.net", "static.runelite.net"})
        s.assertTrue({"legal.jagex.com", "oldschool.runescape.com", "sdk.iad-01.braze.com", "cdn.cookielaw.org", "app-measurement.com", "sdk-api-v1.singular.net", "google.com"} <= set(hosts))
        adb = s.ev / "adb.exe"
        adb.write_text(f"""#!/bin/sh
case "$*" in *push*) ;;
  *"hello-"*) for h in {" ".join(allowed)}; do [ "$h" = "$SHUT" ] && echo "$h " || echo "$h  16"; done ;;
  *"8.8.8.8"*) [ -z "$OPEN_ADDR" ] || echo " $OPEN_ADDR" ;;
  *"nc -w"*) for h in {" ".join(hosts)}; do [ "$h" = "$OPEN" ] || echo "nc: $h:443: No address associated with hostname"; done ;; esac
""")
        adb.chmod(0o755); s.env["ADB"] = str(adb)
        rc, out = s.row("check-blocked"); s.assertEqual(rc, 0, out); s.assertIn("allowed: api.runelite.net static.runelite.net; blocked:", out)
        s.assertEqual((st / "hello-api.runelite.net").read_bytes()[:1], b"\x16")   # a real ClientHello is pushed
        s.env["SHUT"] = "static.runelite.net"
        rc, out = s.row("check-blocked"); s.assertEqual(rc, 1); s.assertIn("NOT REACHED (no TLS answer on 443): static.runelite.net", out)
        s.env.pop("SHUT"); s.env["OPEN"] = "auth.jagex.com"
        rc, out = s.row("check-blocked"); s.assertEqual(rc, 1); s.assertIn("NOT BLOCKED (resolves or connects): auth.jagex.com", out)
        s.env.pop("OPEN"); s.env["OPEN_ADDR"] = "8.8.8.8"   # a public address connects with no lookup
        rc, out = s.row("check-blocked"); s.assertEqual(rc, 1); s.assertIn("NOT BLOCKED (resolves or connects): 8.8.8.8", out)

    def test_up_puts_the_mobile_on_the_allowlist(s):  # the allowlist container, the emulator asking it, the wifi path off
        log = s.fake_windows(); s.env["INSTALL"] = "Success"; s.row("up")
        calls = log.read_text()
        s.assertIn("-p 127.0.0.1:8053:53/tcp -p 127.0.0.1:443:443", calls)
        s.assertIn("-dns-server 127.0.0.2", calls); s.assertIn("shell svc wifi disable", calls)
        s.assertNotIn("private_dns", TRACK.read_text())

    def test_up_proves_the_allowlist_answers_on_the_windows_loopback(s):  # the emulator resolves from Windows: no answer there, the container is replaced once, then the port's holder is named
        log = s.fake_windows(); s.env.update(INSTALL="Success", NODNS="1")
        rc, out = s.row("up"); calls = log.read_text()
        s.assertEqual(rc, 1); s.assertIn("Windows udp 53 held by: svchost.exe (pid 3860, SharedAccess)", out)
        s.assertEqual((calls.count("docker run -d --rm --name mobile-allow"), calls.count("docker rm -f mobile-allow"), calls.count("nslookup api.runelite.net 127.0.0.2")), (2, 1, 2))
        s.assertNotIn("emulator -avd", calls)
        s.env.pop("NODNS"); log.write_text(""); s.row("up"); calls = log.read_text()
        s.assertLess(calls.index("nslookup api.runelite.net 127.0.0.2"), calls.index("emulator -avd")); s.assertNotIn("docker rm", calls)
        s.env["ALLOW"] = subprocess.run("sha256sum < " + str(TRACK.parent / "allow.py"), shell=True, capture_output=True, text=True).stdout[:12]
        log.write_text(""); s.row("up"); s.assertNotIn("docker run", log.read_text())   # the running container carries this allow.py: kept
        s.env["ALLOW"] = "0" * 12; log.write_text(""); s.row("up"); calls = log.read_text()   # run 301: it ran an older allow.py for days: replaced
        s.assertLess(calls.index("docker rm -f mobile-allow"), calls.index("docker run -d --rm --name mobile-allow --label allow=" + subprocess.run("sha256sum < " + str(TRACK.parent / "allow.py"), shell=True, capture_output=True, text=True).stdout[:12]))

    def test_the_mobiles_dns_is_its_own_relay_at_an_address_no_windows_process_holds(s):  # ICS holds 0.0.0.0:53, a stale relay 127.0.0.2:53
        log = s.fake_windows(); s.env.update(INSTALL="Success", STALE="1"); st = Path(s.env["HD_ROOT"]) / "state/x"
        s.row("up"); calls = log.read_text()   # up fails at check-blocked (the fake mobile reaches nothing), and its down runs
        s.assertIn("relay 127.0.0.3", calls); s.assertLess(calls.index("nslookup api.runelite.net 127.0.0.3"), calls.index("emulator -avd"))
        s.assertIn("-dns-server 127.0.0.3", calls); s.assertNotIn("127.0.0.1 ", calls.split("emulator -avd")[1].split("\n")[0])
        s.assertIn("taskkill /F /PID 423 /FI IMAGENAME eq powershell.exe", calls); s.assertFalse((st / "allow-relay.winpid").exists())
        s.assertNotIn("3070", calls)   # the stale holder is never stopped

    def test_a_dropped_interop_accept_is_asked_again(s):  # run 763: the relay listened, the netstat read of its bind lost its accept, and up failed
        DROP = '{{ touch {ev}/lost; echo "<3>WSL (1 - ) ERROR: UtilAcceptVsock:273: accept4 failed 110" >&2; exit 1; }}'
        for name, prog, when in (("the bind read", "netstat.exe", '"$*" = "-anop UDP" -a -n "$(ls {ev}/relays)"'), ("the held addresses", "netstat.exe", '"$*" = "-anop UDP"'),
                                 ("the relay's start", "WindowsPowerShell/v1.0/powershell.exe", '-n "$ALLOW_DNS"'), ("the free port", "netstat.exe", '"$*" = "-anp TCP"'),
                                 ("the DNS proof", "nslookup.exe", '-n "$1"'), ("the relay's stop", "taskkill.exe", '-n "$1"')):
            with s.subTest(name):
                s.tearDown(); s.setUp(); s.fake_windows(); s.env["STALE"] = "1"; f = s.ev / "sys32" / prog
                f.write_text(f.read_text().replace("#!/bin/sh\n", "#!/bin/sh\n" + f"[ -e {{ev}}/lost ] || [ ! \\( {when} \\) ] || {DROP}\n".format(ev=s.ev), 1))
                rc, out = s.row("up"); calls = (s.ev / "win.log").read_text()
                s.assertTrue((s.ev / "lost").exists()); s.assertIn("install failed", out)   # up reached the install, the fake's own end
                s.assertEqual(re.findall(r"-dns-server (\S+)", calls), ["127.0.0.3"]); s.assertIn("relay 127.0.0.3\n", calls)   # 127.0.0.2 is held (STALE)
                s.assertEqual(calls.count("docker run"), 1); s.assertEqual(os.listdir(s.ev / "relays"), [])   # the shared container kept; down left no relay

    def test_allow_answers_only_the_allowed_names(s):  # tools/allow.py: DNS and the TLS relay admit api/static.runelite.net alone
        import ssl, struct, sys; from unittest import mock; sys.path.insert(0, str(TRACK.parent)); import allow
        q = lambda n, t=1: b"\x12\x34\x01\x00\x00\x01\0\0\0\0\0\0" + b"".join(bytes([len(p)]) + p.encode() for p in n.split(".")) + b"\0" + struct.pack(">HH", t, 1)
        a = allow.answer(q("Static.RuneLite.net")); s.assertEqual((a[:2], a[3] & 15, a[7], a[-4:]), (b"\x12\x34", 0, 1, bytes([10, 0, 2, 2])))
        a = allow.answer(q("api.runelite.net", 28)); s.assertEqual((a[3] & 15, a[7]), (0, 0))   # no AAAA: IPv4 alone reaches the relay
        for n in ("auth.jagex.com", "sdk.iad-01.braze.com", "app-measurement.com", "runelite.net", "x.api.runelite.net"):
            a = allow.answer(q(n)); s.assertEqual((a[3] & 15, a[7]), (3, 0), n)   # NXDOMAIN
        def hello(n):
            o = ssl.MemoryBIO(); t = ssl.create_default_context().wrap_bio(ssl.MemoryBIO(), o, server_hostname=n)
            try: t.do_handshake()
            except ssl.SSLWantReadError: return o.read()
        s.assertEqual(allow.sni(hello("api.runelite.net")), "api.runelite.net"); s.assertEqual(allow.sni(hello("auth.jagex.com")), "auth.jagex.com")
        s.assertIsNone(allow.sni(b"GET / HTTP/1.1\r\n")); s.assertIsNone(allow.sni(hello("api.runelite.net")[:40]))
        import socket; x, y = socket.socketpair(); h = hello("static.runelite.net"); x.sendall(h[:100])
        threading = __import__("threading"); threading.Timer(0.2, x.sendall, (h[100:],)).start()
        s.assertEqual(allow.record(y), h); x.close(); y.close()   # a hello split across segments is read whole
        l = socket.create_server(("127.0.0.1", 0)); c = socket.create_connection(l.getsockname())
        t = threading.Thread(target=allow.relay, args=(l.accept()[0],)); t.start()
        c.sendall(hello("auth.jagex.com")); s.assertEqual(c.recv(5), b""); t.join(); c.close(); l.close()   # closed with no connect out
        l = socket.create_server(("127.0.0.1", 0)); c = socket.create_connection(l.getsockname()); c.settimeout(5)
        t = threading.Thread(target=allow.relay, args=(l.accept()[0],)); t.start()
        g = socket.create_server(("127.0.0.1", 0)); js5 = bytes([15]) + struct.pack(">I", 241) + bytes(16)
        with mock.patch.object(allow, "GAME", g.getsockname()):   # run 301: the client's js5 on 443, held or closed, stopped its load at 20%: it reaches the game server, as on a world
            c.sendall(js5); v = g.accept()[0]; s.assertEqual(v.recv(64), js5); v.sendall(b"\0"); s.assertEqual(c.recv(5), b"\0")
            v.close(); c.close(); t.join(); l.close(); g.close()
        u = socket.create_server(("127.0.0.1", 0)); real, asked = socket.getaddrinfo, []
        def flaky(*a, **k):   # Docker's resolver says "Try again" once, then answers
            asked.append(a[0])
            if len(asked) == 1: raise socket.gaierror(socket.EAI_AGAIN, "Try again")
            return real("127.0.0.1", u.getsockname()[1], socket.AF_INET, socket.SOCK_STREAM)
        l = socket.create_server(("127.0.0.1", 0)); c = socket.create_connection(l.getsockname()); h = hello("api.runelite.net")
        with mock.patch("socket.getaddrinfo", flaky):
            t = threading.Thread(target=allow.relay, args=(l.accept()[0],)); t.start(); c.sendall(h)
            v = u.accept()[0]; s.assertEqual(allow.record(v), h); v.close(); c.close(); t.join(); l.close(); u.close()
        s.assertEqual(asked, ["api.runelite.net", "api.runelite.net"])   # resolved again after EAI_AGAIN, relayed the hello

    def test_network_qa_allows_three_hosts(s):  # the skill's allowed list: the local server and the two RuneLite hosts, nothing else
        skill = (TRACK.parent.parent.parent / ".claude/skills/network-qa/SKILL.md").read_text()
        allowed = skill[skill.index("- Allowed"):skill.index("- Any other host is a FAIL")]
        s.assertEqual(set(re.findall(r"10\.0\.2\.2|127\.0\.0\.1|[\w.-]+\.(?:net|com|io)", allowed)), {"127.0.0.1", "10.0.2.2", "api.runelite.net", "static.runelite.net"})
        for t in ("Braze", "OneTrust", "Google", "singular", "jagex", "runescape"): s.assertNotIn(t, allowed)

    def test_windows_programs_by_absolute_path(s):  # a .ps1 runs as its text (Windows refuses the file from the UNC path); no bare .exe (a lost PATH)
        src = "\n".join(l for l in TRACK.read_text().splitlines() if not l.lstrip().startswith("#"))
        s.assertEqual(re.findall(r'"\$ps"[^\n]*?-(\w*File|EncodedCommand)', src), ["EncodedCommand"]); s.assertEqual(re.findall(r'(?:^|[\s(|;&])[\w.-]+\.exe\b', src), [])

    def test_a_missing_windows_program_names_its_variable(s):
        st = Path(s.env["HD_ROOT"]) / "state/x"; st.mkdir(parents=True); (st / "serial").write_text("emulator-5560\n")
        s.env.pop("ADB", None); s.env["ANDROID_SDK"] = "/nonexistent"
        rc, out = s.row("down"); s.assertEqual(rc, 2); s.assertIn("/nonexistent/platform-tools/adb.exe not found: set ANDROID_SDK", out)

    def test_slug_from_env(s):  # hd rows runs a contract row with no slug argument, SLUG in the env
        s.env["SLUG"] = "x"; (s.ev / "login.logcat.txt").write_text("x")
        r = subprocess.run([str(TRACK), "check-evidence"], env=s.env, capture_output=True, text=True)
        s.assertEqual(r.returncode, 0, r.stderr)

    def test_slug_names_a_change(s):  # `log PATTERN` would read the pattern as the slug
        r = subprocess.run([str(TRACK), "log", "Have a nice day"], env=s.env, capture_output=True, text=True)
        s.assertEqual(r.returncode, 2); s.assertIn('no change or goal "Have a nice day"', r.stderr)
        s.assertFalse((Path(s.env["HD_ROOT"]) / "state").exists())


    def test_repo_from_worktree(s):  # run from a worktree, the script's repo is the main checkout
        m = Path(tempfile.mkdtemp()); w = m / ".worktrees" / "tools-wt"
        g = lambda *a, c=m: subprocess.run(["git", "-C", str(c), *a], check=True, capture_output=True)
        g("init", "-q"); g("config", "user.name", "t"); g("config", "user.email", "t@t"); g("commit", "-q", "--allow-empty", "-m", "c")
        g("update-ref", "refs/remotes/origin/HEAD", "HEAD"); g("worktree", "add", "-q", "--detach", str(w))
        (w / "tools").mkdir(); place(w / "tools")
        apk(s.ev / "t.apk"); live(s.env["HD_ROOT"]); (s.ev / "t.devtools.jar").write_text(""); (s.ev / "t.devtools-desktop.jar").write_text("")
        r = subprocess.run([str(w / "tools" / "track.sh"), "build", "x"], env={**s.env, "HD_REPO": str(m)}, capture_output=True, text=True)
        s.assertIn("cached", r.stdout, r.stderr)
        s.assertTrue((m / ".worktrees" / "x").is_dir()); s.assertFalse((w / ".worktrees").exists())
        shutil.rmtree(m, ignore_errors=True)


class Endpoint(unittest.TestCase):
    def test_the_apk_takes_every_jagex_url_from_openrune_endpoint(s):  # the user's word: one variable points every Jagex endpoint at our server
        import importlib.util
        spec = importlib.util.spec_from_file_location("patch_server", TRACK.parent / "patch_server.py"); ps = importlib.util.module_from_spec(spec); spec.loader.exec_module(ps)
        old = next(iter(ps.URLS)); url = ps.padded_url("http://10.0.2.2:8080", "/jav_config.ws?m=0", len(old))
        s.assertTrue(url.startswith(b"http://10.0.2.2:8080/jav_config.ws?m=0&p=jagex.com")); s.assertEqual(len(url), len(old))
        for bad in ("https://oldschool.config.runescape.com:443", "http://auth.jagex.com:80", "10.0.2.2:8080"):
            with s.assertRaises(SystemExit): ps.padded_url(bad, "/slr.ws?order=LPWM", len(old))
        src = (TRACK.parent / "repack.sh").read_text()
        s.assertIn("OPENRUNE_ENDPOINT=${OPENRUNE_ENDPOINT:-http://127.0.0.1:8443}", src); s.assertIn('--endpoint "$OPENRUNE_ENDPOINT"', src)
        s.assertNotRegex(src, r"\$\{?SERVER\b")


class Progress(unittest.TestCase):  # h-client-progress-criterion: docs/progress.md carries the numbers progress.py computes at the head
    def setUp(s):
        import importlib.util
        spec = importlib.util.spec_from_file_location("progress", TRACK.parent / "progress.py"); s.p = importlib.util.module_from_spec(spec); spec.loader.exec_module(s.p)

    def test_check_names_a_stale_row_and_passes_current_ones(s):
        head = [("Mobile packets mapped", 240, 253, ""), ("RuneLite API implemented", 661, 866, "")]
        md = "Generated on 2026-01-01 at `abc`.\n\n| **Mobile packets mapped** | 240 | 253 | 94.9% | `x` |\n| **RuneLite API implemented** | 650 | 866 | 75.1% | `x` |\n"
        s.assertEqual(s.p.stale(md, head), ["RuneLite API implemented: 650/866, computed 661/866"])
        s.assertEqual(s.p.stale(md.replace("| 650 |", "| 661 |").replace("2026-01-01", "2026-11-13"), head), [])   # a line that is no metric row is not compared
        s.assertEqual(s.p.stale("| Mobile packets mapped | 240/253 (94.9%) |\n", head[:1]), ["Mobile packets mapped: missing, computed 240/253"])   # the old table form

    STAMPED = ("# Progress\n\nGenerated by osrs-harness `tracks/client/progress.py` on 2026-12-25 at `996a360`. Do not edit by hand;\n"
               "history is in [`progress-history.csv`](progress-history.csv).\n\n| Metric | Done | Total | % | |\n|---|---:|---:|---:|---|\n")

    def test_two_changes_that_regenerate_progress_merge_cleanly(s):  # h-progress-stamp-conflicts: progress.py's own main() in each branch, merged as act.py's candidate is
        import contextlib, io
        from unittest import mock
        d = Path(tempfile.mkdtemp()); (d / "docs").mkdir(); doc = d / "docs/progress.md"
        def g(*a): return subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout
        def sources(api=857, core=1, hub=1):   # the three metrics a client change moves, adjacent in the table
            (d / "api").write_text(str(api))
            table = lambda n: "".join(f"| P{i} | {'runs' if i < n else 'starts'} |\n" for i in range(4))
            (d / "docs/plugin-host.md").write_text(f"## Core plugin status\n{table(core)}\n## Plugin Hub status\n{table(hub)}")
        def protocol():
            s.p.S2C_TOTAL, s.p.C2S_TOTAL = 153, 110
            return {"s2c_ident": 149, "s2c_impl": 145, "dead": 13, "unverified": 0, "c2s_ident": 100, "c2s_impl": 98, "s2c_unknown": [103], "c2s_unknown": [0, 11]}
        def progress(*args):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), mock.patch.multiple(s.p, ROOT=str(d), OUT=str(d), android_sources=lambda: "", protocol=protocol, api=lambda: [("Client", int((d / "api").read_text()), 866)]), \
                 mock.patch.object(sys, "argv", ["progress.py", *args]): s.p.main()
            return out.getvalue()
        def branch(name, base, **moved):
            g("checkout", "-qb", name, base); (d / name).write_text(name); sources(**moved)
            g("add", "."); g("commit", "-qm", name); progress(); progress("--check"); g("add", "."); g("commit", "-q", "--allow-empty", "-m", f"{name}: progress")
        def merged(case, base, a, b):
            branch(f"{case}-a", base, **a); branch(f"{case}-b", base, **b)
            r = subprocess.run(["git", "-C", str(d), "merge-tree", "--write-tree", "--name-only", f"{case}-a", f"{case}-b"], capture_output=True, text=True)
            s.assertEqual(r.returncode, 0, f"{case}: {r.stdout}")
            return g("show", f"{r.stdout.split()[0]}:docs/progress.md")
        g("init", "-q", "-b", "stamped"); sources(); (d / "docs/android-protocol.md").write_text("## Zone packets\n| 1 | MAP_ANIM | 6 | g1 |\n")
        rows = [("Mobile packets mapped", 249, 263), ("Live packets mapped", 249, 250), ("Mobile packets mapped, verified", 249, 263), ("Mobile packets implemented", 243, 263),
                ("Server→client mapped", 149, 153), ("Client→server mapped", 100, 110), ("Zone sub-prots implemented", 1, 15), ("RuneLite API implemented", 857, 866),
                ("Plugins running on Android", 1, 4), ("Plugin Hub plugins running", 1, 4)]
        doc.write_text(s.STAMPED + "".join(f"| **{n}** | {a} | {b} | x | x |\n" for n, a, b in rows))
        (d / "docs/progress-history.csv").write_text("date,commit\n2026-12-25,996a360\n")
        g("add", "."); g("commit", "-qm", "main as progress.py stamped it"); progress("--check")
        merged("stamped-none", "stamped", {}, {})
        s.assertIn("| **RuneLite API implemented** | 858 |", merged("stamped-one", "stamped", {}, {"api": 858}))

        g("checkout", "-qb", "main", "stamped"); doc.unlink(); progress(); g("add", "."); g("commit", "-qm", "main regenerated")
        g("commit", "-q", "--allow-empty", "-m", "another commit"); (d / "docs/android-protocol.md").write_text((d / "docs/android-protocol.md").read_text() + "dirty\n"); progress()
        s.assertEqual(g("status", "--porcelain").split(), ["M", "docs/android-protocol.md"]); g("checkout", "-q", ".")   # nothing moves with the commit, the date or a dirty checkout
        merged("none", "main", {}, {})
        s.assertIn("| **RuneLite API implemented** | 858 |", merged("one", "main", {"api": 858}, {}))
        both = merged("both", "main", {"api": 858, "hub": 3}, {"core": 2})
        for row in ("| **RuneLite API implemented** | 858 |", "| **Plugins running on Android** | 2 |", "| **Plugin Hub plugins running** | 3 |"): s.assertIn(row, both)
        g("merge", "-q", "--no-edit", "both-a"); g("merge", "-q", "--no-edit", "both-b"); progress("--check")   # the merged file is the merged sources' own
        log = g("log", "-p", "--format=", "--", "docs/progress.md")   # the history: both changes' numbers
        s.assertIn("+| **RuneLite API implemented** | 858 |", log); s.assertIn("+| **Plugins running on Android** | 2 |", log)
        s.assertFalse((d / "docs/progress-history.csv").exists())

    def test_protocol_is_the_staging_pinned_module_commit(s):
        def repo(**files):
            d = Path(tempfile.mkdtemp()); g = lambda *a: subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True)
            g("init", "-q", "-b", "staging")
            for n, t in files.items(): (d / n).parent.mkdir(parents=True, exist_ok=True); (d / n).write_text(t)
            g("add", "."); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c"); return d, g
        fork, _ = repo(**{"gradle/libs.versions.toml": '[versions]\nrsprot = "1.0.0-X"\n[libraries]\nrsprot-android = { module = "net.rsprot:osrs-242-android", version.ref = "rsprot" }\n'})
        a = "protocol/osrs-242/osrs-242-android/src/main/kotlin/net/rsprot/protocol/android"
        rsprot, g = repo(**{f"{a}/AndroidGameServerProt.kt": "enum\n", f"{a}/unverified/W.kt": "", "protocol/other/X.kt": ""})
        g("tag", "android-1.0.0-X")
        s.assertEqual(sorted(os.listdir(s.p.android_sources(str(fork), str(rsprot)))), ["AndroidGameServerProt.kt"])   # the module commit's, by its tag
        g("tag", "-d", "android-1.0.0-X")
        with s.assertRaises(subprocess.CalledProcessError): s.p.android_sources(str(fork), str(rsprot))   # a version no module commit is tagged with: no protocol


class ProtocolDoc(unittest.TestCase):  # h-official-archive-protocol-tables: docs/protocol/<build>.md, the tables and the diff from the predecessor
    def test_diff(s):
        import importlib.util
        spec = importlib.util.spec_from_file_location("protocol_doc", TRACK.parent / "protocol_doc.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        dirs = []
        for rev, tsv in (("241", "s2c\t0\tA\t1\tby hand\t\t\ns2c\t1\tB\t2\tby hand\t\t\nc2s\t0\tOPLOC6\t3\tby hand\t\t\n"),
                         ("242", "s2c\t0\tB\t4\tcarry-over\t\t\ns2c\t1\tA\t1\tcarry-over\t\t\ns2c\t2\tOP_2\t-1\tdead\t\t\nc2s\t0\tOPLOC6_V1\t2\tsize\t\t\n")):
            d = Path(tempfile.mkdtemp()) / rev; d.mkdir(); dirs.append(str(d))
            (d / "mapping.tsv").write_text("# side\topcode\tprot\tsize\tidentified\tlayout\tnote\n" + tsv)
            (d / "anchors.json").write_text('{"so": "x.so", "dispatcher": "0x1"}')
            (d / "mapping.md").write_text("# title\n\n## Server->client\n\n| t |\n")
        out = m.doc("242.3", dirs[1], "241.4", dirs[0])
        s.assertIn("## Change from 241.4", out)
        s.assertIn("- 2 prots in both; 0 keep their opcode, 2 move", out)   # OP_2, a dead opcode, is no prot
        s.assertIn("- resized: B 2 -> 4", out)
        s.assertIn("- added: OPLOC6_V1 (0, size 2)", out); s.assertIn("- removed: OPLOC6 (was 0)", out)
        s.assertIn("## Tables: Server->client", out); s.assertNotIn("# title", out)
        s.assertIn("the bootstrap", m.doc("241.4", dirs[0]))
        s.assertIn("Build 242.3, revision 242, from", out)   # a revision-keyed dir names its revision
        Path(dirs[1], "anchors.json").write_text('{"so": "x.so", "dispatcher": "0x1", "revision": "243"}')
        s.assertIn("Build 243.3, revision 243, from", m.doc("243.3", dirs[1]))   # a build's dir: its anchors name the revision


class Official(unittest.TestCase):  # h-official-archive-protocol-tables: the official build from Google Play, Jagex-signed, into the archive, never replaced
    def setUp(s):
        import importlib.util
        spec = importlib.util.spec_from_file_location("official", TRACK.parent / "official.py"); s.m = importlib.util.module_from_spec(spec); spec.loader.exec_module(s.m)
        s.repo, d = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        s.m.CREDENTIALS = d / "google-play.ini"
        s.served = "243.3"
        s.fake = d / "apkeep"   # writes the app's split APKs as apkeep's google-play source does, printing the account
        s.fake.write_text('#!/usr/bin/env bash\nout=${@: -1}; mkdir -p "$out/com.jagex.oldscape.android"\necho "logged in as someone@example.com"\n'
                          f'python3 -c \'import sys; sys.path.insert(0, "{Path(__file__).parent}"); import test_track as t; t.official_apks(sys.argv[1], sys.argv[2])\' "$out/com.jagex.oldscape.android" "$SERVED"\n')
        s.fake.chmod(0o755); s.m.apkeep = lambda: str(s.fake)
        s.m.signer = lambda apk: s.m.JAGEX
        s.indexer(FAKE_INDEX)

    def indexer(s, text):   # the archive repo's tools/protmap/index.py (client-reverse-archive-243-rest): its columns, a row per base.apk by versionName
        (s.repo / "tools/protmap").mkdir(parents=True, exist_ok=True); (s.repo / "tools/protmap/index.py").write_text(text)

    def run_(s, build="243.3"):
        os.environ["SERVED"] = s.served
        try:
            return s.m.archive(build, s.repo)
        finally:
            os.environ.pop("SERVED")

    def creds(s, mode=0o600):
        s.m.CREDENTIALS.write_text("[google]\nemail = someone@example.com\naas_token = aas_et/SECRET\n"); s.m.CREDENTIALS.chmod(mode)

    def test_no_credentials_names_the_file_and_its_format(s):
        ok, why = s.run_()
        s.assertFalse(ok); s.assertIn(str(s.m.CREDENTIALS), why); s.assertIn("aas_token", why)
        s.creds(0o644)
        s.assertIn("chmod 600", s.run_()[1])

    def test_archived_jagex_signed_never_replaced(s):
        s.creds()
        import io, contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ok, detail = s.run_()
        s.assertTrue(ok, detail)
        s.assertEqual(sorted(os.listdir(s.repo / "243.3")), ["base.apk", "split_config.arm64_v8a.apk", "split_config.xxhdpi.apk"])
        s.assertNotIn("someone@example.com", out.getvalue()); s.assertIn("<redacted>", out.getvalue())   # the account never reaches the log
        s.assertEqual(s.m.version(s.repo / "243.3/base.apk"), "243.3")
        before = (s.repo / "243.3/base.apk").stat().st_mtime_ns
        s.assertEqual(s.run_(), (True, f"243.3 already archived in {s.repo / '243.3'}"))
        s.assertEqual((s.repo / "243.3/base.apk").stat().st_mtime_ns, before)
        s.assertEqual(sorted(os.listdir(s.repo)), ["243.3", "index.tsv", "tools"])   # no download dir left behind

    def test_index_rewritten_with_the_new_build(s):  # h-official-reads-index
        s.creds()
        ok, detail = s.run_()
        s.assertTrue(ok, detail); s.assertIn("index.tsv row build=243.3 revision=243 so_sha256=", detail); s.assertIn("archive=243.3", detail)
        rows = s.m.index(s.repo)[0]
        s.assertEqual((rows["243.3"]["archive"], rows["243.3"]["revision"]), ("243.3", "243"))

    def test_index_answers_archived_and_where_never_hashing(s):  # h-official-reads-index: 242/ holds 242.3; no index.tsv yet is written first
        s.creds(); (s.repo / "242").mkdir()
        official_apks(s.repo / "242", "242.3"); os.rename(s.repo / "242/com.jagex.oldscape.android.apk", s.repo / "242/base.apk")
        s.m.signer = lambda apk: s.fail("hashed an APK")
        s.assertFalse((s.repo / "index.tsv").exists())
        s.assertEqual(s.run_("242.3"), (True, f"242.3 already archived in {s.repo / '242'}"))
        s.assertTrue((s.repo / "index.tsv").is_file()); s.assertFalse((s.repo / "242.3").exists())
        s.m.signer = lambda apk: s.m.JAGEX; s.served = "242.3"
        ok, why = s.run_("242.4")   # Play still serving 242.3: the index names its directory, nothing moved
        s.assertFalse(ok); s.assertIn(f"Play serves 242.3, already archived in {s.repo / '242'}", why); s.assertFalse((s.repo / "242.3").exists())

    def test_index_py_absent_or_failing_is_reported_and_keeps_the_archive(s):  # h-official-reads-index
        s.creds(); (s.repo / "index.tsv").write_text("build\trevision\tso_sha256\tpredecessor\tarchive\n")
        s.indexer("import sys; sys.exit('broken')")
        ok, why = s.run_()
        s.assertFalse(ok); s.assertIn("archived in", why); s.assertIn("index.tsv not rewritten", why); s.assertIn("broken", why)
        s.assertTrue((s.repo / "243.3/base.apk").is_file())
        os.remove(s.repo / "index.tsv"); os.remove(s.repo / "tools/protmap/index.py")
        ok, why = s.run_()
        s.assertFalse(ok); s.assertIn("index.tsv unreadable (no ", why)

    def test_not_jagex_signed_archives_nothing(s):
        s.creds(); s.m.signer = lambda apk: "" if "xxhdpi" in str(apk) else s.m.JAGEX
        ok, why = s.run_()
        s.assertFalse(ok); s.assertIn("not Jagex-signed", why); s.assertEqual(sorted(os.listdir(s.repo)), ["index.tsv", "tools"])

    def test_play_serving_a_newer_build_archives_that_one_and_fails_the_asked(s):
        s.creds(); s.served = "243.4"
        ok, why = s.run_("243.3")
        s.assertFalse(ok); s.assertIn("Play serves 243.4", why)
        s.assertTrue((s.repo / "243.4/base.apk").is_file()); s.assertFalse((s.repo / "243.3").exists())


FAKE_INDEX = """import glob, os, re, sys, zipfile
a = sys.argv[1]
rows = []
for b in sorted(glob.glob(os.path.join(a, '*', 'base.apk'))):
    d = zipfile.ZipFile(b).read('AndroidManifest.xml').decode('utf-16le', 'replace')
    v = re.findall(r'(?<![\\d.])(\\d{3}\\.\\d+)(?![\\d.])', d)[0]
    rows.append('\\t'.join((v, v.split('.')[0], 'f' * 64, '-', os.path.basename(os.path.dirname(b)), '-', '-', '-', '-')))
open(os.path.join(a, 'index.tsv'), 'w').write('build\\trevision\\tso_sha256\\tpredecessor\\tarchive\\tre\\tprotmap\\tdocs\\tmodule\\n' + ''.join(r + '\\n' for r in rows))
"""


def official_apks(d, build):  # official.py's fake apkeep: a base whose manifest names the build, and two configuration splits
    import zipfile
    for n, v in (("com.jagex.oldscape.android.apk", build), ("config.arm64_v8a.apk", ""), ("config.xxhdpi.apk", "")):
        with zipfile.ZipFile(Path(d) / n, "w") as z:
            z.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00" + "theme".encode("utf-16le") + b"\x00\x00" + v.encode("utf-16le") + b"\x00\x00")


class CallerEnv(unittest.TestCase):  # h-gate-tests-read-live-state: a caller's OPENRUNE_CENTRAL_HTTP_PORT would move up's adb reverse off the fake's map
    def test_the_suite_gives_one_result_whatever_the_caller_holds(s):
        repo = str(TRACK.parents[2]); head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        hostile = {**os.environ, "FILESTORE": f"{repo}:{head}", "CENTRAL": f"{repo}:{head}", "HD_ROOT": repo, "TCOMMIT": head, "ADB": "/nonexistent",
                   "OPENRUNE_CENTRAL_HTTP_PORT": "9999", "OPENRUNE_GAME_PORT": "1", "TREE": "zz", "self": "/nonexistent", "BASH_FUNC_boot%%": "() { exit 9; }"}
        r = subprocess.run([sys.executable, "-m", "unittest", "tracks.client.test_track.Rows.test_boot_pushes_the_changes_own_devtools_jar"], cwd=repo, capture_output=True, text=True, env=hostile)
        s.assertEqual(r.returncode, 0, r.stderr[-3000:])


if __name__ == "__main__":
    unittest.main()
