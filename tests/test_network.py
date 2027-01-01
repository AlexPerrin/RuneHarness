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

    def test_a_sample_that_holds_nothing_of_the_app_fails(self):
        """The app's package is asked for by its whole name; of one the phone has not, and of another app's uid, no sample passes."""
        listed = lambda *a: "package:org.example.app.beta uid:10230\npackage:org.example.app uid:10234\npackage:xorg.example.app uid:10231\n"
        self.assertEqual((OURS, "", ""), (network.uid(listed, "org.example.app"), network.uid(listed, "org.example"), network.uid(lambda *a: "", "org.example.app")))
        dns, sockets = ASK % (1, OURS, 1, "api.runelite.net"), "T\n" + ROW % (LOOP, OURS)
        self.assertEqual([], [l for l in network.findings(dns, sockets, OURS, ALLOWED) if l.startswith("FAIL")])
        for uid in "", "10230":
            self.assertIn("what was sampled is not the app", network.findings(dns, sockets, uid, ALLOWED)[0])

    def test_a_call_cut_in_two_is_no_ones_and_a_forbidden_name_in_it_is_refused(self):
        """Lines of client-release-242.3's replay, when strace wrote every thread to one file: the halves have no thread and no socket."""
        dns = """{pid=6126, uid=10234, gid=10234}, [12]) = 0
[pid   541] 14:58:44.502114 getsockopt(51<socket:[27756]>, SOL_SOCKET, SO_PEERCRED, {pid=6126, uid=10234, gid=10234}, [12]) = 0
[pid   538] 14:58:44.507187 read(51<socket:[27756]>, "getaddrinfo api.runelite.net ^ 1024 0 1 0 0\\0", 4096) = 44
[pid   541] 14:58:44.590000 getsockopt(56<socket:[27770]>, SOL_SOCKET, SO_PEERCRED, {pid=6126, uid=10234, gid=10234}, [12]) = 0
[pid   538] 14:58:44.592709 read(56<socket:[27770]>, "getaddrinfo static.runelite.net ^ 1024 0 1 0 0\\0", 4096) = 47
[pid   538] 15:00:11.800309 getsockopt(52<socket:[40961]>, SOL_SOCKET, SO_PEERCRED, {pid=1058, uid=1073, gid=1073}, [12]) = 0
"resnsend 2147483748 0 pT8BAAABAAAAAAAAEWNvbm5lY3Rpdml0eWNoZWNrB2dzdGF0aWMDY29tAAAcAAE=\\0", 4096) = 87
"getaddrinfo connectivitycheck.gstatic.com ^ 1024 0 1 0 2147483748\\0", 4096) = 66
[pid   538] 15:00:09.027768 <... read resumed> "getaddrinfo static.runelite.net ^ 1024 0 1 0 0\\0", 4096) = 47
"""
        self.assertEqual(network.names(dns, OURS), ({"api.runelite.net": 1, "static.runelite.net": 1}, {"connectivitycheck.gstatic.com": 2, "static.runelite.net": 1}))
        said = network.findings(dns, "T\n" + ROW % (LOOP, OURS), OURS, ALLOWED)
        self.assertEqual([l.split(" and ")[0] for l in said if l.startswith("FAIL")], ["FAIL client/network connectivitycheck.gstatic.com was asked for (2 times)"])

    def test_each_thread_is_captured_to_a_file_of_its_own_and_read_in_any_order(self):
        shell, back = [], []
        network.capture(lambda *a: shell.append(a), back.append)
        self.assertRegex(back[0], r"^strace -ff -o \S+/dns/thread ")
        asked, read = (ASK % (7, OURS, 7, "sdk.fra-01.braze.eu")).splitlines()
        self.assertEqual(network.names(f"/dns/thread.538:{read}\n/dns/thread.541:{asked}\n", OURS), ({"sdk.fra-01.braze.eu": 1}, {}))


if __name__ == "__main__":
    unittest.main()
