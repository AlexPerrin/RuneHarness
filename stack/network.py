"""What the app asked the network for during a client replay (docs/ARCHITECTURE.md "Stack"): every name its uid had resolved
(netd's lookups, each with its asker) and every remote of its sockets (/proc/net/tcp, twice a second), from before the
install to the end of the scenarios. Anything but the allowed names, the mobile's loopback and the relay is a FAIL line, and
so is a name that is not allowed whose asker was not read: it may be the app's. So is a sample that holds no socket of the uid:
the app has its connections on the loopback whatever else it asks for, so what was sampled is not it."""
import base64
import collections
import re

T = "/data/local/tmp"
RELAY = "10.0.2.2:443"


def capture(adb, shell_in_background) -> None:
    """Start both recordings on a mobile whose adbd runs as root."""
    adb("shell", f"rm -rf {T}/dns {T}/sockets.txt; mkdir {T}/dns")
    # a file for each thread (-ff): in one file for all, strace cuts a call in two where another thread speaks, and a half names no asker
    shell_in_background(f"strace -ff -o {T}/dns/thread -tt -y -s 300 -e trace=read,recvfrom,getsockopt -p $(pidof netd)")
    shell_in_background(f"while :; do echo T; cat /proc/net/tcp /proc/net/tcp6; sleep 0.5; done > {T}/sockets.txt 2>/dev/null")


def uid(adb, package: str) -> str:
    """The uid of that package alone, '' when the phone has none: pm lists every name that holds the one it is given."""
    m = re.search(rf"(?m)^package:{re.escape(package)} uid:(\d+)$", adb("shell", "pm", "list", "packages", "-U", package))
    return m[1] if m else ""


def collect(adb) -> tuple:
    adb("shell", "pkill strace; while pidof strace >/dev/null; do sleep 0.1; done; pkill -f sockets.txt")
    return adb("shell", f"grep -rE 'PEERCRED|getaddrinfo |gethostbyname |resnsend ' {T}/dns"), adb("shell", "cat", f"{T}/sockets.txt")


def names(dns: str, uid: str) -> tuple:
    """The names the uid asked for, and those whose asker was not read. A socket's asker is read by one thread and its lookup
    by another, so a line is joined to its asker by the socket it names itself, in any order; a line that names none has none."""
    who, mine, unread = collections.defaultdict(set), collections.Counter(), collections.Counter()
    for sock, asker in re.findall(r"socket:\[(\d+)\]>, SOL_SOCKET, SO_PEERCRED, \{pid=\d+, uid=(\d+)", dns):
        who[sock].add(asker)
    for l in dns.splitlines():
        if m := re.search(r'"(getaddrinfo|gethostbyname|resnsend) (?:\d+ )?(\S+)(?: \S+)?', l):
            name = m[2]
            if m[1] == "resnsend":
                q, parts = base64.b64decode(re.search(r'"resnsend \d+ \d+ ([^\\" ]+)', l)[1] + "==")[12:], []
                while q and q[0]:
                    parts.append(q[1:1 + q[0]].decode(errors="replace")); q = q[1 + q[0]:]
                name = ".".join(parts)
            sock = re.search(r"socket:\[(\d+)\]", l)
            askers = who.get(sock[1]) if sock else None
            if not askers:
                unread[name.lower()] += 1
            elif uid in askers:
                mine[name.lower()] += 1
    return mine, unread


def address(h: str) -> str:
    ip, port = h.split(":")
    ip = ip[-8:]
    return ".".join(str(int(ip[i:i + 2], 16)) for i in (6, 4, 2, 0)) + f":{int(port, 16)}"


def remotes(sockets: str, uid: str) -> tuple:
    """The remotes of the uid's connections that are not its own loopback, how many samples were taken, and how many sockets in them are the uid's."""
    out, n, own = collections.Counter(), 0, 0
    for l in sockets.splitlines():
        f = l.split()
        if f[:1] == ["T"]:
            n += 1
        elif len(f) > 9 and f[7] == uid:
            own += 1
            if f[3] != "0A" and not address(f[2]).startswith("127."):
                out[address(f[2])] += 1
    return out, n, own


def findings(dns: str, sockets: str, uid: str, allowed) -> list:
    mine, unread = names(dns, uid)
    rem, n, own = remotes(sockets, uid)
    out = [f"FAIL client/network the app asked for {name} ({c} times) -> only {', '.join(sorted(allowed))} are its to ask" for name, c in sorted(mine.items()) if name not in allowed]
    out += [f"FAIL client/network {name} was asked for ({c} times) and its asker was not read -> it may be the app's: its line in replay.dns.txt names no socket, or one with no SO_PEERCRED"
            for name, c in sorted(unread.items()) if name not in allowed]
    out += [f"FAIL client/network the app connected to {r} -> only the mobile's loopback and the relay at {RELAY}" for r in sorted(rem) if r != RELAY]
    if not n or not dns.strip():
        out.append("FAIL client/network nothing was recorded -> the sample did not run")
    elif not own:
        out.append(f"FAIL client/network no socket of the app (uid {uid or 'none: its package is not installed'}) was recorded -> what was sampled is not the app")
    out.append(f"network: {n} samples, the app's lookups {dict(mine)}, its remotes {dict(rem)}"
               + (f", lookups whose asker was not read: {', '.join(sorted(unread))}" if unread else ""))
    return out
