"""The server's bring-up, where it needs no docker (PRD H5, H8)."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stack"))
import desktop  # noqa: E402
import javcheck  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
