"""What a client replay refuses in the device's log."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "stack"))
import client_replay  # noqa: E402

LOG = """12-26 01:12:54.1  100  200 I osrsrl-host: plugin started: Quest Helper
12-26 01:12:54.2  100  200 E osrsrl-host: uncaught exception in event subscriber
12-26 01:12:54.2  100  200 E osrsrl-host: java.lang.NullPointerException: ModelData.cloneColors()
12-26 01:12:54.2  100  200 E osrsrl-host: \tat Cheerer.zoinkwizOutfit
12-26 01:13:00.0  100  200 E osrsrl-host: uncaught exception in event subscriber
12-26 01:13:00.0  100  200 E osrsrl-host: java.lang.NullPointerException: ModelData.cloneColors()
"""


class Thrown(unittest.TestCase):
    def test_an_exception_the_host_caught_is_one_fail_line_and_a_clean_log_none(self):
        self.assertEqual(client_replay.thrown(LOG), ["FAIL client/exception uncaught exception in event subscriber: java.lang.NullPointerException: ModelData.cloneColors() -> the plugin host's log must be clean on a new install"])
        self.assertEqual(client_replay.thrown(LOG.splitlines()[0]), [])


if __name__ == "__main__":
    unittest.main()
