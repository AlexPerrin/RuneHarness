"""One request to a desktop's devtools endpoint, over a connection this side alone closes, once the answer is whole.

Asked with "Connection: close", as urllib asks, both sides close at once: WSL's mirrored loopback then loses this side's FIN, the
socket stays in CLOSING, and a later connect that draws the same port (WSL has 4096) is never answered, from a client that is well."""
import http.client

CONNECT = 10   # seconds a connect may take: a listening desktop accepts within milliseconds, and WSL drops, not refuses, one to a port nobody listens on


class Unreached(OSError):
    """No connection was made: the client was not asked, so asking again is asking once."""


def ask(port, key, path="/mcp", body=None, within=None):
    """(status, text) of the endpoint's answer. within: seconds each read may wait; None: as long as it takes."""
    c = http.client.HTTPConnection("127.0.0.1", int(port), timeout=CONNECT)
    try:
        try:
            c.connect()
        except OSError as e:
            raise Unreached(f"no connection to port {port}: {e}") from e
        c.sock.settimeout(within)
        c.request("POST" if body else "GET", path, body, {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                                                          "Authorization": f"Bearer {key}"})
        r = c.getresponse()
        return r.status, r.read().decode()
    except http.client.HTTPException as e:   # it closed without a whole answer
        raise OSError(f"{type(e).__name__}: {e}") from e
    finally:
        c.close()
