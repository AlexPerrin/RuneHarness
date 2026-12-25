"""handshake.py [--host H] <game port> <revision> [<other revision>...]: which client revisions a server accepts.

For each revision, two fresh connections to the game port as an official client opens them (RSProt's login channel):
  js5    INIT_JS5REMOTE_CONNECTION: opcode 15, int revision, four int seeds; the reply byte 0 accepts, 6 is out of date
  login  INIT_GAME_CONNECTION (opcode 14, reply 0 and the session id), then GAMELOGIN's header (opcode 16, short size,
         int revision, int subrevision, int server version, client type 1 desktop, platform 0, authenticator 0): the
         server checks the revision first; 69 (the proof of work it asks next) accepts, 6 is out of date
Prints one line per revision and exits 0 only when the first revision is accepted on both and every other refused on both.
"""
import socket, struct, sys

ACCEPT = {"js5": 0, "login": 69}
OUT_OF_DATE = 6


def recv(s, n):
    b = b""
    while len(b) < n:
        part = s.recv(n - len(b))
        if not part:
            break
        b += part
    return b


def reply(host, port, rev, kind, timeout):
    """The first byte the server answers the revision with: an int, or 'closed' when it closes without one."""
    with socket.create_connection((host, port), timeout=timeout) as s:
        if kind == "js5":
            s.sendall(bytes([15]) + struct.pack(">i", rev) + b"\0" * 16)
        else:
            s.sendall(bytes([14]))
            init = recv(s, 9)
            if len(init) < 1 or init[0] != 0:
                return init[0] if init else "closed"
            body = struct.pack(">iiiBBB", rev, 0, 0, 1, 0, 0)
            s.sendall(bytes([16]) + struct.pack(">H", len(body)) + body)
        b = recv(s, 1)
        return b[0] if b else "closed"


def verdict(kind, code):
    if code == ACCEPT[kind]:
        return "accepted"
    if code == OUT_OF_DATE:
        return "refused 6 (out of date)"
    return f"unexpected {code}"


def main(argv):
    host = "127.0.0.1"
    if argv[:1] == ["--host"]:
        host, argv = argv[1], argv[2:]
    if len(argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    port, revs = int(argv[0]), [int(r) for r in argv[1:]]
    ok = True
    for i, rev in enumerate(revs):
        seen = {k: verdict(k, reply(host, port, rev, k, 10)) for k in ("js5", "login")}
        want = "accepted" if i == 0 else "refused"
        good = all(v.startswith(want) for v in seen.values())
        ok &= good
        print(f"{rev}: js5 {seen['js5']}, login {seen['login']}{'' if good else f'  (expected {want})'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
