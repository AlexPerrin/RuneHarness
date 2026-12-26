"""What the app asked the network for during a client replay (docs/ARCHITECTURE.md "Stack"): every name its uid had resolved
(netd's lookups, each with its asker) and every remote of its sockets (/proc/net/tcp, twice a second), from before the
install to the end of the scenarios. Anything but the allowed names, the mobile's loopback and the relay is a FAIL line."""
import base64
import collections
import re

T = "/data/local/tmp"
RELAY = "10.0.2.2:443"


def capture(adb, shell_in_background) -> None:
    """Start both recordings on a mobile whose adbd runs as root."""
    adb("shell", f"rm -f {T}/dns.txt {T}/sockets.txt")
    shell_in_background(f"strace -f -tt -y -s 300 -e trace=read,recvfrom,getsockopt -p $(pidof netd) 2>&1 | "
                        f"grep --line-buffered -E \"PEERCRED|uid=|getaddrinfo |gethostbyname |resnsend \" > {T}/dns.txt")
    shell_in_background(f"while :; do echo T; cat /proc/net/tcp /proc/net/tcp6; sleep 0.5; done > {T}/sockets.txt 2>/dev/null")


def collect(adb) -> tuple:
    adb("shell", "pkill strace; pkill -f sockets.txt")
    return adb("shell", "cat", f"{T}/dns.txt"), adb("shell", "cat", f"{T}/sockets.txt")


def names(dns: str, uid: str) -> tuple:
    """The names the uid asked for, and those whose asker could not be read."""
    who, last, mine, unread = {}, {}, collections.Counter(), collections.Counter()
    for l in dns.splitlines():
        t = re.match(r"(?:\[pid +(\d+)\] )?", l)[1]   # strace splits a call: its second half names no socket, its thread's last one is meant
        if s := re.search(r"socket:\[(\d+)\]", l):
            last[t] = s[1]
        sock = last.get(t)
        if m := re.search(r"uid=(\d+)", l):
            who[sock] = m[1]
        if m := re.search(r'"(getaddrinfo|gethostbyname|resnsend) (?:\d+ )?(\S+)(?: \S+)?', l):
            name = m[2]
            if m[1] == "resnsend":
                q, parts = base64.b64decode(re.search(r'"resnsend \d+ \d+ ([^\\" ]+)', l)[1] + "==")[12:], []
                while q and q[0]:
                    parts.append(q[1:1 + q[0]].decode(errors="replace")); q = q[1 + q[0]:]
                name = ".".join(parts)
            asker = who.get(sock)
            if asker == uid:
                mine[name.lower()] += 1
            elif asker is None:
                unread[name.lower()] += 1
    return mine, unread


def address(h: str) -> str:
    ip, port = h.split(":")
    ip = ip[-8:]
    return ".".join(str(int(ip[i:i + 2], 16)) for i in (6, 4, 2, 0)) + f":{int(port, 16)}"


def remotes(sockets: str, uid: str) -> tuple:
    """The remotes of the uid's connections that are not its own loopback, and how many samples were taken."""
    out, n = collections.Counter(), 0
    for l in sockets.splitlines():
        f = l.split()
        if f[:1] == ["T"]:
            n += 1
        elif len(f) > 9 and f[7] == uid and f[3] != "0A" and not address(f[2]).startswith("127."):
            out[address(f[2])] += 1
    return out, n


def findings(dns: str, sockets: str, uid: str, allowed) -> list:
    mine, unread = names(dns, uid)
    rem, n = remotes(sockets, uid)
    out = [f"FAIL client/network the app asked for {name} ({c} times) -> only {', '.join(sorted(allowed))} are its to ask" for name, c in sorted(mine.items()) if name not in allowed]
    out += [f"FAIL client/network the app connected to {r} -> only the mobile's loopback and the relay at {RELAY}" for r in sorted(rem) if r != RELAY]
    if not n or not dns.strip():
        out.append("FAIL client/network nothing was recorded -> the sample did not run")
    out.append(f"network: {n} samples, the app's lookups {dict(mine)}, its remotes {dict(rem)}"
               + (f", lookups whose asker was not read: {', '.join(sorted(unread))}" if unread else ""))
    return out
