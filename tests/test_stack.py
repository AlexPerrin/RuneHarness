"""The server's bring-up, where it needs no docker (PRD H5, H8)."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stack"))
import desktop  # noqa: E402
import javcheck  # noqa: E402
import mobile  # noqa: E402
import verify  # noqa: E402
import server  # noqa: E402


class Stack(unittest.TestCase):
    def test_the_clients_config_names_this_machine_alone_and_leaves_no_placeholder(self):
        got = server.jav_config("243", 41000)
        self.assertEqual([], javcheck.foreign(got))
        self.assertNotIn("{{", got)
        self.assertIn("param=17=https://127.0.0.1:41000/worldslist.ws", got)

    def test_a_server_has_one_key_pair_until_its_state_goes(self):
        with tempfile.TemporaryDirectory() as d:
            server.keys(d)
            first = open(f"{d}/client.key").read()
            server.keys(d)
            self.assertEqual(first, open(f"{d}/client.key").read())
            self.assertRegex(first, r"^Exponent: 10001\nModulus: [0-9a-f]{256}$")

    def test_a_desktops_connection_to_a_jagex_address_is_seen_and_no_other(self):
        netstat = ("  TCP    10.0.0.2:1  203.0.113.7:443  ESTABLISHED  11\n"    # its own, to Jagex
                   "  TCP    10.0.0.2:2  203.0.113.7:443  ESTABLISHED  99\n"    # another program's
                   "  TCP    10.0.0.2:3  198.51.100.1:443  ESTABLISHED  11\n")
        with mock.patch.object(desktop, "marked", return_value=["11"]), mock.patch.object(desktop, "windows", return_value=netstat), \
                mock.patch.object(desktop.socket, "getaddrinfo", return_value=[(0, 0, 0, "", ("203.0.113.7", 443))]):
            self.assertEqual(["203.0.113.7:443"], desktop.foreign("1"))

    def test_a_mobile_with_any_way_out_but_the_allowed_one_is_refused(self):
        def phone(resolves="", opens="", silent=""):
            def adb(_, command):
                if "hello-$h" in command:
                    return "".join(f"{h}  16\n" for h in mobile.ALLOWED if h != silent)
                if "$h 443 </dev/null" in command:
                    return "".join(f"nc: {h}:443: No address associated with hostname\n" for h in mobile.BLOCKED if h != resolves)
                return (f"open {opens}\n" if opens else "") + "done\n" if "nc -w 5" in command else ""
            return mobile.reachable(adb)
        self.assertEqual("", phone())
        self.assertEqual("auth.jagex.com resolves", phone(resolves="auth.jagex.com"))
        self.assertEqual("8.8.8.8", phone(opens="8.8.8.8"))
        self.assertEqual("static.runelite.net does not answer", phone(silent="static.runelite.net"))
        self.assertIn("were not tried", mobile.reachable(lambda *a: ""))   # adb that answers nothing proves nothing

    def test_what_is_said_is_compared_as_a_reader_sees_it(self):
        said = {"text": "for I am<br>the <col=ff0000>Doomsayer</col>! I roam", "options": [{"text": "Yes."}, {"text": "No."}]}
        self.assertEqual("", verify.differs({"text": "I am the Doomsayer!", "options": [{"text": "No."}]}, said))
        self.assertIn("without 'the Doomsayers'", verify.differs({"text": "the Doomsayers"}, said))
        self.assertIn("options has no", verify.differs({"options": [{"text": "Maybe."}]}, said))


if __name__ == "__main__":
    unittest.main()
