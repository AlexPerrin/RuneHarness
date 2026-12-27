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


class Released(unittest.TestCase):
    def test_a_release_must_start_again_and_install_over_itself_with_a_clean_log(self):
        sys.modules.setdefault("mobile", type(sys)("mobile")).PKG = "pkg"
        sys.modules["mobile"].win = lambda p: p

        class Login:
            def __init__(self, got): self.got, self.at = iter(got), "LOGGED_IN"

            def run(self, browser=False):
                self.at = next(self.got)
                return self.at

            def left(self, since):
                assert self.at == "LOGGED_IN", "a player that never logged in is never logged out"
                return True
        adb = lambda log, install="Success": lambda *a: log if a[0] == "logcat" else install if a[0] == "install" else ""
        self.assertEqual(client_replay.as_released(adb(""), Login(["LOGGED_IN", "LOGGED_IN"]), "a.apk"), [])
        said = client_replay.as_released(adb(LOG, "Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]"), Login(["FAILED: the app died"]), "a.apk")
        self.assertEqual([l.split(" ", 2)[1] for l in said], ["client/restart", "client/upgrade", "client/exception"])


if __name__ == "__main__":
    unittest.main()
