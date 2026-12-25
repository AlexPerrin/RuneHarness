import os, signal, subprocess, tempfile, unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "mcp", "osrs-mcp.sh")
# stands in for docker: logs its arguments; a container is a file, there half a second after it is asked for; its server
# echoes its stdin and, like osrs-mcp, ends only when the container is removed; `ps` names the client's predecessor
DOCKER = """#!/bin/bash
echo "$*" >> "$D/log"
make() { while [ "$1" != --name ]; do shift; done; c="$D/c/$2"; sleep 0.5; : > "$c"; }
serve() { cat <&0 & while [ -e "$c" ]; do sleep 0.02; done; kill $! 2>/dev/null; exit 137; }
case $1 in
  create) make "$@" ;;
  start) c="$D/c/${!#}"; [ -e "$c" ] || exit 1; serve ;;
  run) make "$@"; serve ;;
  rm) rm -f "$D/c/$3" ;;
  ps) echo old1 ;;
esac
"""


class Launcher(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = d = t.name
        os.makedirs(f"{d}/src/tools/osrs-mcp/build/install/osrs-mcp/lib")
        os.mkdir(f"{d}/c")
        with open(f"{d}/docker", "w") as f:
            f.write(DOCKER)
        os.chmod(f"{d}/docker", 0o755)
        open(f"{d}/log", "w").close()

    def start(self):
        d = self.d
        env = {**os.environ, "SERVER_TOOLS": d, "PATH": f"{d}:{os.environ['PATH']}", "D": d, "MCP_CLIENT": "4242"}
        return subprocess.Popen(["bash", SCRIPT], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env,
                                start_new_session=True)

    def log(self):
        with open(f"{self.d}/log") as f:
            return f.read().splitlines()

    def test_the_server_gets_its_clients_stdin_and_ends_when_it_closes(self):
        p = self.start()
        p.stdin.write("from-client\n")
        p.stdin.flush()
        self.assertEqual(p.stdout.readline(), "from-client\n")
        p.communicate(timeout=20)   # closes the client's end; the server ignores EOF: the launcher removes it
        self.assertEqual(os.listdir(f"{self.d}/c"), [])

    def test_a_start_removes_the_clients_predecessor(self):
        self.start().communicate(timeout=20)
        log = self.log()
        self.assertEqual(log[:2], ["ps -aq --filter label=osrs-mcp.client=4242", "rm -f old1"])
        self.assertIn("--label osrs-mcp.client=4242", log[2])

    def test_ended_before_its_container_exists_it_leaves_none(self):
        for end in (None, signal.SIGTERM, signal.SIGINT, signal.SIGHUP, signal.SIGKILL):   # None: stdin closes alone
            with self.subTest(end=end):
                open(f"{self.d}/log", "w").close()
                p = self.start()
                while not any("--name" in line for line in self.log()):   # docker is asked for the container
                    self.assertIsNone(p.poll())
                if end:
                    os.killpg(p.pid, end)
                if end in (None, signal.SIGKILL):   # a killed launcher's client is gone too
                    p.communicate(timeout=20)       # stdout's end: the launcher's last process is gone
                else:
                    p.wait(timeout=20)
                self.assertEqual(os.listdir(f"{self.d}/c"), [])
                p.communicate(timeout=20)


if __name__ == "__main__":
    unittest.main()
