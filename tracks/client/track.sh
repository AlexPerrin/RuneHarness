#!/usr/bin/env bash
# tracks/client/track.sh <verb> <slug> [arg]: the client track (docs/ARCHITECTURE.md §11). Env from hd (act.start): HD_ROOT HD_DB
# HD_SLUG HD_KEY HD_TREE HD_TCOMMIT HD_HEAD HD_BASE HD_REPO HD_CLONE HD_LOG HD_RC and the short names SLUG HEAD T TCOMMIT BASE
# CLONE BUILD EVIDENCE. The Windows programs (adb, the emulator) run through WSL interop, by absolute path. build, check-log and
# tree are build/build.sh's (the code a build runs); gate and the other check-* criteria but check-blocked gate/gate.sh's. Verbs:
#   up                refuses an APK not carrying the live stack's modulus or not of its revision (state/live/tree.json, written by the server track's ship), naming both, or not reading
#                     jav_config from http://127.0.0.1:8443; boots the change's emulator once Windows has its guest RAM available, one boot at a time (no console window, its log in state/<slug>/emulator.log) on the network
#                     allowlist (its own DNS relay on Windows answering first, check-blocked after), maps the mobile's 127.0.0.1:8443 and :43594 to the live Central's http and game ports (adb reverse), installs the APK once no install of the app is pending, logs
#                     in as the slug's own account: its Central session seeded as the app's saved sign-in before the app's one start (run-as: the build is debuggable), Play Now
#                     the one tap (tools/mobile_login.py: each screen read, acted on once; a sign-in screen, the browser, an unknown one or a refusal fails); once the game scene draws (a black one fails), prints LOGGED_IN <serial> <devtools port>;
#                     an up over this slug's recorded mobile (state/<slug>/serial) runs down first: one emulator per slug
#   up <slug> browser the same without the seed: the start signs in at Central's form in the browser (the check of a change that touches sign-in)
#                     a failed up or measure runs down (state/<slug>/serial is written as the emulator starts)
#   avd               prepares the agents' AVD Agent_Lite once (avd() names the state every start inherits); every mobile down first
#   down              stops every login the change's ups started (mobile_login.py <slug>), removes devtools, clears the debug props, checks the plugins dir (when up made one) is the three defaults;
#                     stops the emulator (until its Windows process has exited) and its DNS relay
#   check-blocked     the running mobile gets a TLS answer from api.runelite.net and static.runelite.net (resolved to the
#                     relay of tools/allow.py), resolves none of the Jagex, RuneScape, telemetry and Google hosts and connects
#                     to no public address (the Windows Firewall group osrs-harness); up runs it
#   ship <key>        the candidate on the live tip (hd candidate), gated there if its tree differs from the gated one, pushed fast-forward to origin main
#   recipe            one version per verb the pass keys a job by (build, gate, ship): bump a verb's when its output changes
#   measure GOAL [TCOMMIT]  build and up at the target (origin/HEAD by default), the API probe; state/<goal>/measure.json. When the mobile does not come up, the probe runs on one
#                     RuneLite desktop on the live stack (fork track live-desktop); the report's first line names the platform
#   measure GOAL BUILD:archive  official.py BUILD: the official build from Google Play, Jagex-signed, into ~/osrs-plugins-reverse/<BUILD>/ (the client-official goal)
#   log <slug> PATTERN  logcat since the run's marker, filtered
#   progress          progress.py on the slug's build copy (after build): docs/progress.md and progress.svg written into
#                     the dev clone when a metric moved, for the dev to commit (check-progress, gate/gate.sh, checks them)
#   netqa start|stop  samples the app's sockets and DNS between the two calls
# Windows locations, run through WSL interop (override in the environment):
#   ANDROID_SDK       /mnt/c/Users/Alex/AppData/Local/Android/Sdk   platform-tools/adb.exe (ADB overrides adb alone), emulator/emulator.exe
#   WINDOWS_SYSTEM32  /mnt/c/Windows/System32                      netstat.exe, nslookup.exe, tasklist.exe, taskkill.exe, WindowsPowerShell/v1.0/powershell.exe
#   ANDROID_AVD_HOME  /mnt/c/Users/Alex/.android/avd                Agent_Lite.ini, Agent_Lite.avd/
#   DOCKER            docker                                       the allowlist container (mobile-allow)
set -euo pipefail
verb=$1; slug=${2:-${SLUG:-}}; arg=${3:-}   # a criterion passes no slug: hd exports SLUG
self=$(cd "$(dirname "$0")" && pwd)
root=${HD_ROOT:-$(cd "$self/../.." && pwd)}; hd="python3 $root/harness/hd.py"
repo=${HD_REPO:-$HOME/osrs-plugins-reverse}   # the main checkout (re/ lives there)
case $verb in recipe) printf 'build client-2\ngate client-1\nship client-1\n'; exit 0 ;; esac
[ -f "$root/harness/changes/$slug.md" ] || [ -f "$root/harness/goals/$slug.md" ] || case $slug in live) ;; *) echo "no change or goal \"$slug\": tracks/client/track.sh <verb> <slug> [arg]" >&2; exit 2 ;; esac
case ${1:-} in build|check-log|tree) exec "$self/build/build.sh" "$@" ;; gate|check-evidence|check-probe|check-netqa|check-state-doc|check-progress) exec "$self/gate/gate.sh" "$@" ;; esac
state=$root/state/$slug; mkdir -p "$state"
ev=${EVIDENCE:-$root/evidence/$slug}; mkdir -p "$ev"
copy=$repo/.worktrees/$slug-build   # measure probes in it
sdk=${ANDROID_SDK:-/mnt/c/Users/Alex/AppData/Local/Android/Sdk}; sys32=${WINDOWS_SYSTEM32:-/mnt/c/Windows/System32}; adb=${ADB:-$sdk/platform-tools/adb.exe}; ps=$sys32/WindowsPowerShell/v1.0/powershell.exe
need() { [ -x "$1" ] || { echo "$1 not found: set $2" >&2; exit 2; }; }   # need <program> <the variable that locates it>
pkg=com.jagex.oldscape.android; files=/sdcard/Android/data/$pkg/files; defaults="grounditems.jar opponentinfo.jar quest-helper.jar"
addrs="8.8.8.8 1.1.1.1 142.250.80.46 104.26.8.233"   # public addresses (Google DNS, Cloudflare DNS, google.com, runelite.net): none connects
allowed="api.runelite.net static.runelite.net"   # tools/allow.py: these resolve to its relay, which reaches them on 443
hosts="legal.jagex.com auth.jagex.com oldschool.runescape.com www.runescape.com sdk.iad-01.braze.com cdn.cookielaw.org app-measurement.com firebaseinstallations.googleapis.com sdk-api-v1.singular.net google.com connectivitycheck.gstatic.com"
reverse="8443:${OPENRUNE_CENTRAL_HTTP_PORT:-8084} ${OPENRUNE_CENTRAL_HTTP_PORT:-8084}:${OPENRUNE_CENTRAL_HTTP_PORT:-8084} 43594:${OPENRUNE_GAME_PORT:-43594}"   # the mobile's 127.0.0.1 port: the live stack's host port (Central's http, which the APK's endpoint and Central's jav_config name, and again on its own port, jav_config's world list; the game)
docker=${DOCKER:-docker}; fork=${FORK_TRACK:-$self/../fork/track.sh}
atomic() { cat > "$1.$$.tmp"; if [ -s "$1.$$.tmp" ]; then mv -f "$1.$$.tmp" "$1"; else rm -f "$1.$$.tmp"; return 1; fi; }   # a state record whole or not at all: hd reads it at any moment
record() {  # record KEY=VALUE... | -KEY...: sets or drops fields of the stack record state/<slug>/up.json, which this slug's live desktop (fork track live-desktop) shares: its token, desktops; the record and its ledger row go once it names neither a mobile nor a desktop
  python3 -c 'import json, sys
try: d = json.load(open(sys.argv[1]))
except (OSError, ValueError): d = {}
for a in sys.argv[2:]:
    if a[0] == "-": d.pop(a[1:], None)
    else: k, v = a.split("=", 1); d[k] = v
if d.get("mobile") or d.get("desktops"): print(json.dumps(d))' "$state/up.json" "$@" | atomic "$state/up.json" && { $hd stack "$slug" "$state/up.json"; return; }
  rm -f "$state/up.json"; $hd stack "$slug" --clear; }
serial() { cat "$state/serial" 2>/dev/null || { echo "no mobile for $slug: run up"; return 1; }; }
win() { wslpath -w "$1"; }
interop() {  # interop CMD...: a Windows program's output (both streams, no CR) and exit code, run again while WSL interop drops the call ("accept4 failed": its output is lost, whether it ran or not); for calls that may run twice
  local o rc; while o=$("$@" 2>&1 < /dev/null | tr -d '\r') && rc=0 || rc=$?; [[ $o == *"accept4 failed"* ]]; do echo "WSL interop dropped ${1##*/}: run again" >&2; sleep 1; done
  printf '%s\n' "$o"; return $rc
}
A() { interop "$adb" -s "$s" "$@" || true; }   # adb on the run's mobile ($s); callers judge its output
poll() {  # poll CMD...: until CMD succeeds (1: not yet; any other failure ends the wait with it), or the emulator is gone: every boot wait ends on that fact
  local rc; until "$@"; do rc=$?; [ $rc = 1 ] || return $rc
    [[ $(A get-state) != *"not found"* ]] || { echo "the emulator $s exited while booting (its log: $state/emulator.log)" >&2; return 1; }; sleep 1; done
}
booted() { [ "$(A shell getprop sys.boot_completed)" = 1 ]; }
cellular() { local c; c=$(A shell dumpsys connectivity); [[ $c =~ ni\{MOBILE[^\ ]*\ CONNECTED && $c != *"ni{WIFI"* ]]; }   # the cellular path up, the wifi one off
pm_idle() {  # the package manager is up (its dump lists the install sessions) and no active or legacy session installs $pkg
  local d; d=$(A shell "dumpsys package | sed -n '/^Active install sessions:/,/^Finalized install sessions:/p;/^Legacy install sessions:/,+1p'" | tr -d ' \n')
  [[ $d == "Activeinstallsessions:"* && $d != *"$pkg"* ]]   # the dump wraps long lines: joined, the package name is whole
}
# a Windows process a run started through WSL interop outlives the run's Linux processes: each is recorded, its Windows pid
# and image, under the run's systemd slice (osrs-harness R5: hd ends them with the run); down drops the record
winpid() { local sl; sl=$(grep -o 'hd-run-[0-9]*\.scope' /proc/self/cgroup) || return 0; mkdir -p "$root/state/winpids/$sl" && echo "$2" > "$root/state/winpids/$sl/$1"; }   # hd stop ends them with the run
holder() { interop "$sys32/netstat.exe" -ano -p TCP | awk -v p="$1" '$4=="LISTENING"{n=split($2,a,":"); if (a[n]==p) {print $5; exit}}' || true; }   # the Windows pid listening on port $1
kill_emu() {  # kill_emu <winpid or empty>: emu kill to the run's mobile ($s) (taskkill of its recorded process when the console refuses), until that process has exited
  local o; o=$(A emu kill); [[ $o == *OK* || -z $1 ]] || interop "$sys32/taskkill.exe" /F /PID "$1" /FI "IMAGENAME eq qemu*" >/dev/null 2>&1 || true
  while [ -n "$1" ] && interop "$sys32/tasklist.exe" /FO CSV /NH /FI "PID eq $1" | grep qemu >/dev/null; do sleep 1; done   # no -q: its early exit SIGPIPEs the writer, a pipefail failure
}
listening() { interop "$sys32/netstat.exe" -anp TCP | awk '$4=="LISTENING"{n=split($2,a,":");print a[n]}'; }   # the Windows listening ports

up() {
  [ ! -f "$state/serial" ] || { echo "the mobile $(cat "$state/serial") of $slug is still recorded: down first" >&2; down >&2 || true; }   # one emulator per slug: a second would overwrite its record and outlive down
  T=${T:-$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["T"])' "$state/build.json")}
  [ -f "$ev/$T.apk" ] && [ -f "$ev/$T.devtools.jar" ] || { echo "no APK or devtools jar for $T: build first"; return 1; }
  EVIDENCE=$ev "$self/build/build.sh" check-log "$slug" >/dev/null
  live=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("modulus", ""))' "$root/state/live/tree.json" 2>/dev/null || true)
  mine=$(unzip -p "$ev/$T.apk" lib/arm64-v8a/liblibs.hal.system.osclient.so 2>/dev/null | grep -aoE '[0-9a-f]{256}' | grep -vE '^(00010203|80818283)' | head -1 || true)   # the patched modulus (the library's other 256-hex runs are byte tables)
  [ -n "$live" ] && [ "$mine" = "$live" ] || { l=${live:0:8}; echo "refused: $T.apk carries modulus ${mine:0:8}, the live stack (state/live/tree.json) ${l:-none, deployed before its key pair}: its login would be refused 'Invalid RSA check'"; return 1; }
  unzip -p "$ev/$T.apk" lib/arm64-v8a/liblibs.hal.system.osclient.so 2>/dev/null | grep -aF "http://127.0.0.1:8443/jav_config.ws" >/dev/null || { echo "refused: $T.apk does not read jav_config from http://127.0.0.1:8443 (built before Central served it): build again"; return 1; }
  served=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("revision", ""))' "$root/state/live/tree.json" 2>/dev/null || true)
  [ -n "$served" ] || served=$(sed -nE 's/^revision:[[:space:]]*([0-9]+)[[:space:]]*$/\1/p' "$root/state/live/game.yml" 2>/dev/null | head -1)   # shortcut: a record of a deploy before the field, read from its game.yml; drop once every live record names it
  rev=$(unzip -p "$ev/$T.apk" AndroidManifest.xml 2>/dev/null | python3 -c 'import re,sys;d=sys.stdin.buffer.read();print(next((m for e in ("utf-16le","utf-8") for m in re.findall(r"(?<![\d.])(\d{3})\.\d+(?![\d.])", d.decode(e, "replace"))), ""))' || true)   # the manifest versionName 241.4 → 241 (binary XML: a UTF-16 or UTF-8 string pool)
  [ -n "$served" ] && [ "$rev" = "$served" ] || { echo "refused: $T.apk is client revision ${rev:-unknown}, the live stack (state/live/tree.json) serves ${served:-no recorded revision}: the client would never complete its update-server handshake"; return 1; }
  record live=1 mobile=1 started="$(date -u +%FT%TZ)"   # the stack row: no deploy is planned while this mobile plays on the live stack, until down
  mkdir -p "$root/state/live"; flock -s "$root/state/live/stack.lock" true   # a deploy already started (it holds the lock) ends first
  boot
  ANDROID_SERIAL=$(serial) python3 "$self/mobile_login.py" "$slug" ${arg:+"$arg"}   # its command line names the change: down stops it when up's caller died
  drawn || { echo "the game scene draws black on $(serial): the screen holds only the overlays' colours" >&2; return 1; }
  date +%s.000 > "$state/log-mark"   # epoch: logcat -T reads a date-time as the device's local time
  echo "LOGGED_IN $(serial) 7780"
}
drawn() {  # the screen holds the scene's many colours, not only RuneLite's boxes and text over black (a guest GL the game cannot render with); raw screencap: a header, then RGBA
  "$adb" -s "$s" exec-out screencap | python3 -c 'import sys;d=sys.stdin.buffer.read();w,h=(int.from_bytes(d[i:i+4],"little") for i in (0,4));p=d[len(d)-w*h*4:]
sys.exit(w*h==0 or len({p[i:i+3] for i in range(0,len(p),4*97)})<256)'
}
udp53() { interop "$sys32/netstat.exe" -anop UDP | awk '$1=="UDP" && $2 ~ /:53$/ {print $2, $NF}'; }   # each Windows udp 53 bind: address:53 pid
bound() { udp53 | awk -v a="$1:53" '$1==a{print $2}'; }   # the Windows pid bound to udp $1:53
allow() {  # the mobile's resolver and relay (tools/allow.py), one container for every mobile, outliving the run, and the mobile's own
  # DNS relay on Windows (tools/allow-relay.ps1) at the first 127.0.0.N no Windows process holds udp 53 on and whose console port,
  # 5556+2N, none listens on: an address goes with its emulator's port, so none is taken again while that emulator lives, even
  # when its relay ended first, as down ends it (Internet Connection
  # Sharing holds 0.0.0.0:53, which a more specific bind overrides; the mirrored loopback carries no UDP from Windows to WSL, nor
  # TCP on port 53, so the relay asks the container over TCP on 127.0.0.1:8053); a Windows DNS query there must get its answer
  # (the emulator asks from Windows), else the container is replaced once, else the holders of udp 53 are named
  local n h held ports
  held=$(udp53 | cut -d' ' -f1) || { echo "the Windows udp 53 binds are unread: netstat failed" >&2; return 1; }
  ports=$(listening) || { echo "the Windows listening ports are unread: netstat failed" >&2; return 1; }
  n=$(for n in $(seq 2 21); do grep -qxF "127.0.0.$n:53" <<< "$held" || grep -qx "$((5556 + 2 * n))" <<< "$ports" || { echo "$n"; break; }; done)
  [ -n "$n" ] || { echo "no even port in 5560-5598 free with its relay address (127.0.0.2-21, udp 53)" >&2; return 1; }
  dns=127.0.0.$n; port=$((5556 + 2 * n)); s=emulator-$port
  while :; do
    (cd /mnt/c && ALLOW_DNS=$dns WSLENV=${WSLENV:+$WSLENV:}ALLOW_DNS exec setsid "$ps" -NoProfile -NonInteractive -EncodedCommand "$(iconv -t UTF-16LE "$self/allow-relay.ps1" | base64 -w0)") \
      < /dev/null > "$state/allow-relay.log" 2>&1 9>&- &   # its text, never a file Windows runs from the UNC path; its log: "listening", or why it could not bind
    while sleep 1; w=$(bound "$dns"); [ -z "$w" ] && kill -0 $! 2>/dev/null; do :; done   # up once Windows lists its bind, whatever interop dropped of its start or its log
    w=${w:-$(bound "$dns")}; [ -z "$w" ] || break   # it ended after that read: its bind, if any, is in this one
    grep -q 'accept4 failed' "$state/allow-relay.log" || { echo "the DNS relay did not bind $dns:53: $(head -c 500 "$state/allow-relay.log")" >&2; return 1; }
  done   # dropped and not bound: started again (when the dropped one still binds first, the second ends refused and the first is read)
  winpid "$w" "${ps##*/}"; echo "$w" > "$state/allow-relay.winpid"
  sum=$(sha256sum < "$self/allow.py" | cut -c1-12)   # the container runs the allow.py it started with: one of another text is replaced
  for n in 1 2; do
    c=$($docker inspect -f '{{.State.Running}} {{index .Config.Labels "allow"}}' mobile-allow 2>/dev/null || true)
    if [ "$c" != "true $sum" ]; then
      [ "${c%% *}" != true ] || $docker rm -f mobile-allow >/dev/null 2>&1 || true
      $docker run -d --rm --name mobile-allow --label allow="$sum" --add-host host.docker.internal:host-gateway -p 127.0.0.1:8053:53/tcp -p 127.0.0.1:443:443 -v "$self/allow.py:/allow.py:ro" python:3.13-alpine python /allow.py >/dev/null
      until $docker logs mobile-allow 2>&1 | grep '^listening' >/dev/null; do [ "$($docker inspect -f '{{.State.Running}}' mobile-allow 2>/dev/null)" = true ] || break; sleep 1; done
    fi
    interop "$sys32/nslookup.exe" api.runelite.net "$dns" | grep '10\.0\.2\.2' >/dev/null && return 0
    [ $n = 2 ] || $docker rm -f mobile-allow >/dev/null 2>&1 || true
  done
  h=$(for p in $(udp53 | cut -d' ' -f2 | sort -u); do
    interop "$sys32/tasklist.exe" /SVC /FO CSV /NH /FI "PID eq $p" | tr -d '"' | awk -F, '{printf "%s (pid %s, %s) ", $1, $2, $3}'; done)
  echo "mobile-allow does not answer DNS at $dns from Windows (nslookup api.runelite.net $dns; the relay's log: $state/allow-relay.log); Windows udp 53 held by: ${h:-none}" >&2
  return 1
}
guest_mb=$(sed -n 's/^hw.ramSize=//p' "$self/Agent_Lite.ini")   # Agent_Lite's guest RAM (-lowram: the emulator keeps it)
hostmem() {  # waits until Windows has the guest's RAM available: an emulator booted on an overcommitted host pages the WSL VM (the live server, Central) out, freezing it past the app's timeouts
  local kb said=
  until kb=$("$ps" -NoProfile -NonInteractive -Command '(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory' | tr -d '\r'); [[ $kb =~ ^[0-9]+$ ]] && [ $((kb / 1024)) -ge $guest_mb ]; do
    [[ -z $kb || $kb =~ ^[0-9]+$ ]] || { echo "Windows available memory unread: $kb" >&2; return 1; }   # empty: WSL interop dropped powershell's stdio (accept4 failed), read again
    [ -n "$said" ] || { echo "waiting for $guest_mb MB available on Windows (now $([ -n "$kb" ] && echo "$((kb / 1024)) MB" || echo unread))" >&2; said=1; }; sleep 5
  done
}
emu() {  # an Agent_Lite emulator (Google APIs without Play, -lowram: its 2 GB honoured, the host GPU) on a free even console port behind its own DNS relay, booted;
  # $@ the start's own flags; the serial goes to state/<slug>/serial as the emulator starts
  need "$adb" ANDROID_SDK; need "$sdk/emulator/emulator.exe" ANDROID_SDK; need "$sys32/netstat.exe" WINDOWS_SYSTEM32; need "$sys32/nslookup.exe" WINDOWS_SYSTEM32; need "$sys32/tasklist.exe" WINDOWS_SYSTEM32; need "$sys32/taskkill.exe" WINDOWS_SYSTEM32; need "$ps" WINDOWS_SYSTEM32
  exec 9> "$root/state/emulator-port.lock"; flock 9   # one boot at a time, from its memory wait until its emulator has booted
  hostmem || return 1
  allow || return 1
  (cd /mnt/c && exec setsid "$sdk/emulator/emulator.exe" -avd Agent_Lite "$@" -lowram -no-boot-anim -gpu host -feature GuestAngle -port "$port" -dns-server "$dns" < /dev/null > "$state/emulator.log" 2>&1 &) 9>&-   # the lock is not inherited; no console window: its log is a file, down is the only stop
  # GuestAngle: the guest's GLES is ANGLE over the host GPU's Vulkan (the emulator turns it off above API 35; its gfxstream GLES offers ES 3.1 but makes only 3.0 contexts, and the game draws a black scene)
  echo "$s" > "$state/serial"
  A wait-for-device >/dev/null
  w=$(holder "$port")   # the emulator's Windows pid: its console port's holder
  img=$([ -z "$w" ] || interop "$sys32/tasklist.exe" /FO CSV /NH /FI "PID eq $w" | tr -d '"' | awk -F, -v p="$w" '$2==p{print $1}' || true)
  [ -z "$img" ] || { winpid "$w" "$img"; echo "$w" > "$state/emulator.winpid"; }
  poll booted || return 1   # offline while it boots
  exec 9>&-   # booted: its guest RAM is taken, the next boot's memory wait sees it
}
boot() {  # a -read-only start of the prepared Agent_Lite (avd), the APK in place of the official app, the change's own devtools jar and the three default plugins pushed
  emu -read-only || return 1
  A uninstall "$pkg" >/dev/null
  poll pm_idle || return 1   # an install while one of $pkg is pending fails INSTALL_FAILED_DUPLICATE_PACKAGE
  r=$(A install -r "$(win "$ev/$T.apk")"); case $r in *Success*) ;; *) echo "install failed: $r" >&2; return 1 ;; esac
  path=$(A shell pm path "$pkg"); path=${path#package:}
  [ "$(A shell "unzip -l $path | grep -c libosrsrl")" = 1 ] || { echo "the APK carries no libosrsrl" >&2; return 1; }
  for r in $reverse; do A reverse "tcp:${r%:*}" "tcp:${r#*:}" >/dev/null   # the APK's servers on its own loopback, through adb: no address of the host's network
    A reverse --list | grep -F " tcp:${r%:*} tcp:${r#*:}" >/dev/null || { echo "adb reverse did not map tcp:${r%:*} to tcp:${r#*:} on $s" >&2; return 1; }; done
  A shell svc wifi disable >/dev/null   # the wifi path (netsimd) resolves through Windows; the cellular one asks -dns-server
  poll cellular || return 1
  blocked >&2 || return 1
  A shell mkdir -p "$files/plugins" >/dev/null; A shell chmod 777 "$files/plugins" >/dev/null   # made before the app's first start (mobile_login's): the app starts once
  for j in $defaults; do A push "$(win "$repo/re/host/plugins/$j")" "$files/plugins/$j" >/dev/null; done
  [ "$(A shell ls -1 "$files/plugins" | LC_ALL=C sort | paste -sd' ')" = "$defaults" ] || { echo "the three default plugins are not in place" >&2; return 1; }
  A push "$(win "$ev/$T.devtools.jar")" "$files/plugins/devtools.jar" >/dev/null
  A shell setprop debug.osrsrl.devtools 1 >/dev/null
  [ "$arg" = browser ] || ANDROID_SERIAL=$s python3 "$self/mobile_login.py" seed "$slug" >&2 || return 1   # the app's saved sign-in, the slug's own account's Central session, before its one start
}
avd() {  # prepares Agent_Lite once (its config tracks/client/Agent_Lite.ini, the google_apis image): one writable boot sets the state every -read-only start
  # inherits: no launcher (the system's fallback home), no animations, error/ANR dialogs, heads-up or autofill, no IME over the hardware keyboard,
  # wifi off (the cellular path asks the relay), Chrome's first run and prompts off and the local network granted; the boot's quickboot snapshot is saved
  local home=${ANDROID_AVD_HOME:-/mnt/c/Users/Alex/.android/avd} k
  [ -d "$sdk/system-images/android-37.0/google_apis/x86_64" ] || { echo "no system-images/android-37.0/google_apis/x86_64 in $sdk (sdkmanager 'system-images;android-37.0;google_apis;x86_64')" >&2; return 1; }
  rm -rf "$home/Agent_Lite.avd" && mkdir -p "$home/Agent_Lite.avd" || { echo "$home/Agent_Lite.avd is in use: down every mobile first" >&2; return 1; }
  cp "$self/Agent_Lite.ini" "$home/Agent_Lite.avd/config.ini"
  printf 'avd.ini.encoding=UTF-8\r\npath=%s\r\npath.rel=avd\\Agent_Lite.avd\r\ntarget=android-37.0\r\n' "$(win "$home/Agent_Lite.avd")" > "$home/Agent_Lite.ini"
  emu || return 1
  for k in "global window_animation_scale 0" "global transition_animation_scale 0" "global animator_duration_scale 0" "global hide_error_dialogs 1" \
      "secure anr_show_background 0" "global heads_up_notifications_enabled 0" "secure show_ime_with_hard_keyboard 0" "secure autofill_service null" \
      "secure immersive_mode_confirmations confirmed"; do A shell settings put $k >/dev/null; done   # immersive: SystemUI's "Viewing full screen" prompt
  A shell svc wifi disable >/dev/null   # the wifi path (netsimd) resolves through Windows
  A shell "echo '_ --disable-fre --no-first-run --no-default-browser-check --disable-features=SigninPromo,PasswordManagerOnAndroid' > /data/local/tmp/chrome-command-line" >/dev/null
  A shell am set-debug-app --persistent com.android.chrome >/dev/null   # Chrome reads the command line file as the debug app
  A shell pm grant com.android.chrome android.permission.ACCESS_LOCAL_NETWORK >/dev/null
  A shell pm disable-user --user 0 com.google.android.apps.nexuslauncher >/dev/null
  w=$(cat "$state/emulator.winpid" 2>/dev/null || true); kill_emu "$w"; rm -f "$state/serial"   # its snapshot is saved as it exits: a start before that finds none
  rm -f "$root"/state/winpids/*/"$w" "$state/emulator.winpid"; echo "prepared $home/Agent_Lite.avd"
}
check_blocked() { s=$(serial) && need "$adb" ANDROID_SDK && blocked; }
blocked() {  # each allowed host answers a TLS ClientHello with a handshake record (0x16); every other host fails to resolve
  local out no h fail=0   # (a connect by name needs a resolve first) and no public address connects
  for h in $allowed; do
    python3 -c 'import ssl,sys;o=ssl.MemoryBIO();t=ssl.create_default_context().wrap_bio(ssl.MemoryBIO(),o,server_hostname=sys.argv[1])
try: t.do_handshake()
except ssl.SSLWantReadError: sys.stdout.buffer.write(o.read())' "$h" > "$state/hello-$h"
    A push "$(win "$state/hello-$h")" "/data/local/tmp/hello-$h" >/dev/null
  done
  out=$(A shell "for h in $allowed; do echo \"\$h \$(nc -q 10 -w 15 \$h 443 < /data/local/tmp/hello-\$h | head -c 1 | od -An -tx1)\" & done; wait")
  no=$(for h in $allowed; do grep -qE "^$h +16$" <<< "$out" || echo "$h"; done)
  [ -z "$no" ] || { echo "NOT REACHED (no TLS answer on 443):" $no; fail=1; }
  out=$(A shell "for h in $hosts; do nc -w 15 \$h 443 </dev/null & done; wait")
  no=$(for h in $hosts; do grep -q "$h:443: No address associated with hostname" <<< "$out" || echo "$h"; done)
  no+=$(A shell "for a in $addrs; do nc -w 5 \$a 443 </dev/null 2>/dev/null && echo \" \$a\" & done; wait")   # by address, no lookup
  [ -z "$no" ] || { echo "NOT BLOCKED (resolves or connects):" $no; fail=1; }
  [ $fail = 0 ] && echo "allowed: $allowed; blocked: $hosts $addrs"
}
down() {  # judges what the harness put on the mobile (the default plugins, the debug props) against its baseline; the
  # app's own writes (settings.properties, cache) are not checked: they differ after any login and the read-only AVD drops them
  local p v w s bad   # measure calls down between its value and its report: a global v here emptied it
  for p in $(pgrep -f "mobile_login\.py (seed )?$slug( browser)?\$" || true); do kill $p $(pgrep -P "$p") 2>/dev/null || true; done   # every login of the change's ups, with its adb children; never another change's
  if w=$(cat "$state/allow-relay.winpid" 2>/dev/null); then   # the mobile's DNS relay, by its pid and image (a reused pid is left alone)
    interop "$sys32/taskkill.exe" /F /PID "$w" /FI "IMAGENAME eq ${ps##*/}" >/dev/null 2>&1 || true; rm -f "$root"/state/winpids/*/"$w" "$state/allow-relay.winpid"
  fi
  record -mobile   # deploys go on, unless this slug's live desktop still plays
  s=$(serial) || return 0; need "$adb" ANDROID_SDK
  w=$(cat "$state/emulator.winpid" 2>/dev/null || true)
  if [[ $(A get-state) == *"not found"* ]] || { [ -n "$w" ] && [ "$(holder "${s#emulator-}")" != "$w" ]; }; then   # the emulator is gone (it exited), or its port is another run's emulator now: nothing of ours to restore or kill
    rm -f "$state/serial"; if w=$(cat "$state/emulator.winpid" 2>/dev/null); then rm -f "$root"/state/winpids/*/"$w" "$state/emulator.winpid"; fi; echo "restored (the emulator $s had exited)"; return 0
  fi
  bad=()
  A shell rm -f "$files/plugins/devtools.jar" >/dev/null
  for p in devtools probe set; do A shell setprop "debug.osrsrl.$p" '""' >/dev/null; done
  [ "$(A shell "[ -d $files/plugins ] && echo y")" != y ] \
    || [ "$(A shell ls -1 "$files/plugins" | LC_ALL=C sort | paste -sd' ')" = "$defaults" ] || bad+=("plugins dir is not the three defaults")   # no dir: up never got the app to its plugins
  for p in netallow probe set where say wdump keylog projlog camlog selflog tmodelog netlog netwrite agent devtools soundlog; do
    v=$(A shell getprop "debug.osrsrl.$p" | tr -d '[:space:]'); [ -z "$v" ] || [ "$v" = 0 ] || bad+=("prop debug.osrsrl.$p = $v")
  done
  kill_emu "$w"; rm -f "$state/serial"
  if w=$(cat "$state/emulator.winpid" 2>/dev/null); then rm -f "$root"/state/winpids/*/"$w" "$state/emulator.winpid"; fi
  [ ${#bad[@]} = 0 ] || { (IFS=';'; echo "RESTORE FAILED: ${bad[*]}"); return 1; }; echo restored
}
ship() {  # the candidate on the live tip: the gated one, or a new merge gated here (build and criteria); then origin main fast-forwards to it
  local tree tcommit
  if ! read -r tree tcommit < <($hd candidate "$slug"); then $hd job ship "$HD_KEY" fail "the head no longer merges with main"; return 1; fi
  if [ "$tree" != "$HD_TREE" ]; then
    HD_TREE=$tree HD_TCOMMIT=$tcommit T=$tree TCOMMIT=$tcommit HD_KEY= bash "$self/gate/gate.sh" gate "$slug" "$tcommit" || { $hd job ship "$HD_KEY" fail "gate failed on the merge with the live tip"; return 1; }
  fi
  git -C "$repo" push -q origin "$tcommit:refs/heads/main" && $hd job ship "$HD_KEY" ok "main at ${tcommit:0:9}"
}
measure_desktop() {  # the mobile did not come up: the probe on one RuneLite desktop on the live stack (the fork track's live-desktop), its report where the plugin writes it
  trap '[ $? = 0 ] || down >&2 || true; "$fork" live-desktop-down "$slug" >&2 || true' EXIT
  "$copy/host/plugins/api-probe/build.sh" >/dev/null   # the plugin classes jar, undexed: the desktop loads it beside its devtools plugin
  local out d dir gone
  out=$(EXTRA_PLUGINS="$copy/host/plugins/api-probe/build/api-probe-classes.jar" "$fork" live-desktop "$slug") || return 1
  d=$(tail -1 <<< "$out"); set -- $d; port=$2; dir=$3; dl=$(dirname "$fork")/server/desktop_login.py
  until r=$(find "$dir/home" -name api-probe.tsv 2>/dev/null | head -1); [ -n "$r" ] || [ ! -f "$dir/owner" ] || ! python3 "$dl" "$port" state >/dev/null 2>&1 || gone=$(python3 "$dl" "$port" out 2>/dev/null); do sleep 3; done   # the plugin renames its .part whole; a client gone (stopped, crashed) or logged out (a probe call that left the game: the live client stays up, answering state) ends the wait
  [ -n "$r" ] || [ -z "${gone:-}" ] || { echo "api-probe: no report: the desktop's client logged out before the probe wrote it ($gone)"; return 1; }
  [ -n "$r" ] || { echo "api-probe: no report: the desktop's client is gone"; return 1; }
  ! grep -q '^# error' "$r" || { echo "api-probe: $(head -1 "$r")"; return 1; }
  cp "$r" "$ev/api-probe.tsv"
}
measure() {
  tc=$(git -C "$repo" rev-parse "${TCOMMIT:-${arg:-origin/HEAD}}^{commit}"); arg=$tc; T=$(git -C "$repo" rev-parse "$tc^{tree}"); T=$T TCOMMIT=$tc HD_KEY= "$self/build/build.sh" build "$slug" "$tc"   # the pass passes its commit in TCOMMIT (the argument is the job key)
  export T; platform=mobile
  if "$self/track.sh" up "$slug"; then (cd "$copy" && ANDROID_SERIAL=$(serial) tools/api-probe.sh "$ev")   # the mobile first; its own process: a failed up runs its down
  else platform=desktop; echo "measure: the mobile did not come up; the probe runs on a RuneLite desktop" >&2; measure_desktop; fi
  sed -i "1i # platform: $platform" "$ev/api-probe.tsv"
  v=$(grep -oE '^# result: pass [0-9]+ / [0-9]+ = [0-9.]+%' "$ev/api-probe.tsv" | grep -oE '[0-9.]+%$' | tr -d %)
  python3 -c 'import json,sys;print(json.dumps({"tree":sys.argv[1],"value":float(sys.argv[2]),"report":sys.argv[3],"platform":sys.argv[4]}))' "${TREE:-$T}" "$v" "$ev/api-probe.tsv" "$platform" | atomic "$state/measure.json"
  if [ $platform = mobile ]; then down; else "$fork" live-desktop-down "$slug" >&2; fi; echo "client-api ($platform): $v"; $hd measure "$slug" "${TREE:-$T}" "$v" "$ev/api-probe.tsv"; [ -z "${HD_KEY:-}" ] || $hd job measure "$HD_KEY" ok "$v"
}
progress() { [ -d "$copy/re/host/classes" ] || { echo "no build copy with re/host/classes for $slug: build first"; return 1; }; python3 "$self/progress.py" "$copy" --out "$repo/.worktrees/$slug"; }
log() { "$adb" -s "$(serial)" logcat -d -v threadtime -T "$(cat "$state/log-mark" 2>/dev/null || echo 1)" 2>/dev/null | tr -d '\r' | grep -E "${arg:-.}" || true; }
netqa() {  # start: a sampler on the mobile; stop: the distinct remote addresses of the app's uid (as installed: pm list) and the DNS lookups
  s=$(serial); f=/sdcard/Download/netqa-$slug.txt
  if [ "$arg" = start ]; then "$adb" -s "$s" logcat -c; "$adb" -s "$s" shell "nohup sh -c 'while :; do date +%s; cat /proc/net/tcp /proc/net/tcp6; sleep 0.5; done' > $f 2>/dev/null &"; echo "sampling"
  else "$adb" -s "$s" shell pkill -f "/proc/net/tcp" || true
    uid=$("$adb" -s "$s" shell pm list packages -U "$pkg" | tr -d '\r' | sed -n "s/^package:$pkg uid:\([0-9]*\).*/\1/p")
    [ -n "$uid" ] || { echo "netqa: $pkg is not installed on $s" >&2; exit 1; }
    "$adb" -s "$s" exec-out cat "$f" | python3 -c '
import sys, socket, struct
seen = set()
for l in sys.stdin:
    p = l.split()
    if len(p) > 7 and p[3] == "01" and p[7] == sys.argv[1]:
        a, port = p[2].split(":"); ip = socket.inet_ntoa(struct.pack("<I", int(a[-8:], 16))) if len(a) <= 8 else socket.inet_ntop(socket.AF_INET6, b"".join(struct.pack("<I", int(a[i:i+8], 16)) for i in range(0, 32, 8)))
        seen.add(f"{ip}:{int(port, 16)}")
print("\n".join(sorted(seen)))' "$uid"
    "$adb" -s "$s" shell rm -f "$f"; echo "--- dns"; "$adb" -s "$s" logcat -d | tr -d '\r' | grep -i "asked for" || true
  fi
}

case $verb:$arg in measure:*:archive) exec python3 "$self/official.py" "${arg%%:*}" ;; esac   # the client-official goal's job: the official build from Google Play into the archive
case $verb in up|avd|measure|measure-desktop) trap '[ $? = 0 ] || down >&2 || true' EXIT ;; esac   # a failed boot leaves no mobile behind
case $verb in up|down|avd|check-blocked|ship|measure|measure-desktop|log|netqa|progress) "${verb//-/_}" ;;
  *) echo "verbs: build avd up down gate check-blocked check-log check-evidence check-probe check-netqa check-state-doc check-progress tree ship measure log netqa progress" >&2; exit 2 ;; esac
