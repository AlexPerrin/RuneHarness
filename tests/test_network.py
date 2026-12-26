"""What a client replay's network sample refuses, on lines as netd and /proc/net/tcp write them."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "stack"))
import network  # noqa: E402

ASK = '''[pid   542] 10:12:17.477718 getsockopt(54<socket:[%d]>, SOL_SOCKET, SO_PEERCRED, {pid=1724, uid=%s, gid=1}, [12]) = 0
[pid   542] 10:12:17.480088 read(54<socket:[%d]>, "getaddrinfo %s ^ 1024 0 1 0 0\\0", 4096) = 60
'''
ROW = "   1: 0F02000A:ADCE %s 01 00000000:00000000 03:00001412 00000000 %s        0 0 3 0000000000000000\n"
OURS, RELAY, OTHER, LOOP = "10234", "0202000A:01BB", "08080808:01BB", "0100007F:AA4A"
ALLOWED = ("api.runelite.net", "static.runelite.net")


class Sample(unittest.TestCase):
    def test_the_apps_own_names_and_remotes_alone_are_held_to_the_allowed(self):
        dns = ASK % (1, OURS, 1, "api.runelite.net") + ASK % (2, "10230", 2, "www.googleapis.com")
        sockets = "T\n" + ROW % (RELAY, OURS) + ROW % (LOOP, OURS) + ROW % (OTHER, "10230")
        self.assertEqual(network.findings(dns, sockets, OURS, ALLOWED), ["network: 1 samples, the app's lookups {'api.runelite.net': 1}, its remotes {'10.0.2.2:443': 1}"])
        said = network.findings(dns + ASK % (3, OURS, 3, "sdk.fra-01.braze.eu"), sockets + ROW % (OTHER, OURS), OURS, ALLOWED)
        self.assertEqual(said[:2], ["FAIL client/network the app asked for sdk.fra-01.braze.eu (1 times) -> only api.runelite.net, static.runelite.net are its to ask",
                                    "FAIL client/network the app connected to 8.8.8.8:443 -> only the mobile's loopback and the relay at 10.0.2.2:443"])

    def test_a_sample_that_recorded_nothing_fails(self):
        self.assertIn("FAIL client/network nothing was recorded", network.findings("", "", OURS, ALLOWED)[0])


if __name__ == "__main__":
    unittest.main()
