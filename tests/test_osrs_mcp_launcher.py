import json, os, signal, subprocess, sys, tempfile, unittest

MCP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mcp")
SCRIPT = os.path.join(MCP, "osrs-mcp.sh")
# stands in for docker: logs its arguments; a container is a file, there half a second after it is asked for; its server
# echoes its stdin and, like osrs-mcp, ends only when the container is removed; `ps` names the client's predecessor,
# or the tree in $D/tree, the live server's; with $D/lookup the server answers each request with its image's name
DOCKER = r"""#!/bin/bash
echo "$*" >> "$D/log"
make() { while [ "$1" != --name ]; do shift; done; c="$D/c/$2"; sleep 0.5; echo "$image" > "$c"; }
lookup() { while read -r l; do echo "$l" | sed -E "s/.*\"id\": ([0-9]+).*/{\"id\": \1, \"result\": \"$(cat "$c")\"}/"; done; }
serve() { [ ! -e "$D/lookup" ] || { lookup; exit; }; cat <&0 & while [ -e "$c" ]; do sleep 0.02; done; kill $! 2>/dev/null; exit 137; }
case $1 in
  create) image=${!#}; make "$@" ;;
  start) c="$D/c/${!#}"; [ -e "$c" ] || exit 1; serve ;;
  rm) rm -f "$D/c/$3" ;;
  ps) case "$*" in *hd.stack=live*) cat "$D/tree" ;; *) echo old1 ;; esac ;;
esac
"""


class Launcher(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = d = t.name
        self.live("tree242")
        os.mkdir(f"{d}/c")
        with open(f"{d}/docker", "w") as f:
            f.write(DOCKER)
        os.chmod(f"{d}/docker", 0o755)
        open(f"{d}/log", "w").close()

    def live(self, *trees):   # the live server's containers, newest first
        with open(f"{self.d}/tree", "w") as f:
            f.write("".join(t + "\n" for t in trees))

    def start(self, *cmd):
        d = self.d
        env = {**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "D": d, "MCP_CLIENT": "4242"}
        p = subprocess.Popen(cmd or ["bash", SCRIPT], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env,
                             start_new_session=True)
        self.addCleanup(lambda: p.stdin.closed or p.communicate(timeout=20))   # a failed test's server ends with its stdin
        return p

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
        i = log.index("ps -aq --filter label=osrs-mcp.client=4242")
        self.assertEqual(log[i + 1], "rm -f old1")
        self.assertIn("--label osrs-mcp.client=4242", log[i + 2])

    def test_a_session_answers_from_the_live_servers_tree_and_follows_it(self):   # fault 855: 242 answered while the server was 243
        open(f"{self.d}/lookup", "w").close()
        serve = [sys.executable, os.path.join(MCP, "serve.py"), "osrs-mcp"]
        p, n = self.start(*serve), 0

        def ask(method):
            nonlocal n
            n += 1
            p.stdin.write(json.dumps({"id": n, "method": method}) + "\n")
            p.stdin.flush()
            for line in p.stdout:
                m = json.loads(line)
                if m.get("id") == n:
                    return m["result"]
            self.fail("the server ended without answering")
        self.assertEqual(ask("initialize"), "osrs-mcp:tree242")
        self.assertEqual(ask("tools/call"), "osrs-mcp:tree242")
        self.live("tree243", "tree242")   # a deploy: the server before it is kept until the new one is ready
        self.assertEqual(ask("tools/call"), "osrs-mcp:tree243")   # the same session, no reload asked for
        self.live()                       # no server to ask: what was served goes on
        self.assertEqual(ask("tools/call"), "osrs-mcp:tree243")
        self.assertEqual(sum(line.startswith("create ") for line in self.log()), 2)   # started again for the move alone
        self.live("tree243")
        p.communicate(timeout=20)
        p = self.start(*serve)            # and a session started then
        self.assertEqual(ask("initialize"), "osrs-mcp:tree243")

    def test_with_no_live_server_it_says_so(self):
        self.live()
        r = subprocess.run(["bash", SCRIPT], capture_output=True, text=True, env={**os.environ, "PATH": f"{self.d}:{os.environ['PATH']}", "D": self.d})
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertIn('no server "live"', r.stderr)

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
