"""The devtools bridge over a client that is busy, not gone."""
import importlib.util
import json
import os
import queue
import socket
import tempfile
import threading
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location("devtools_bridge", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp/devtools_bridge.py"))
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
BUSY = {"result": {"content": [{"type": "text", "text": f"Error: {bridge.BUSY}; is the client running?"}], "isError": True}}


class Bridge(unittest.TestCase):
    def test_a_walk_goes_on_through_a_client_that_stalls(self):
        at, asked, clicks = [0, 0], [], []

        def client(cmd, method, params):
            tool, a = params["name"], params["arguments"]
            asked.append((tool, a.pop("port")))   # as post() does
            if len(asked) % 3 == 1:
                return BUSY
            if tool == "click":
                clicks.append(a.get("continues", False))
                at[0] = min(30, at[0] + 12)
            said = {"get_client_state": {"worldX": at[0], "worldY": 0}, "get_combat_state": {"loggedIn": True, "moving": False, "animating": False}}.get(tool, "clicked")
            return {"result": {"content": [{"type": "text", "text": json.dumps(said) if isinstance(said, dict) else said}]}}

        with mock.patch.object(bridge, "backend", client), mock.patch.object(bridge, "minimap", return_value=(0, 0)):
            r = bridge.walk(["http://x:1/"], {"arguments": {"x": 30, "y": 0, "port": "7-k"}})["result"]
        self.assertNotIn("isError", r)
        self.assertIn("at 30,0", r["content"][0]["text"])
        self.assertEqual({"7-k"}, {p for _, p in asked})
        self.assertNotIn("wait_for", {tool for tool, _ in asked})   # one that ends hides from the caller's next wait what the walk caused
        self.assertEqual([False, True, True], clicks)   # else that wait counts from the last click alone

    def test_a_client_that_never_answers_ends_and_an_act_is_not_repeated(self):
        for tool, times in (("get_dialogue", bridge.LOOKS), ("interact_npc", 1)):
            with mock.patch.object(bridge, "backend", return_value=BUSY) as asked, mock.patch.object(bridge, "session", lambda c, p, r: r), \
                    mock.patch.object(bridge, "reply") as said:
                bridge.answer("desktop", ["http://x:1/"], {"id": 1, "method": "tools/call", "params": {"name": tool, "arguments": {"port": "7-k"}}})
            self.assertEqual(times, asked.call_count)
            self.assertTrue(said.call_args.kwargs["result"]["isError"])

    def desktop(self, serve):
        """A port on which `serve(connection, the request)` answers each call."""
        s = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(s.close)

        def run():
            while True:
                try:
                    c, _ = s.accept()
                except OSError:
                    return
                with c:
                    asked = b""
                    while b"tools/call" not in asked and (more := c.recv(65536)):
                        asked += more
                    serve(c, asked)
        threading.Thread(target=run, daemon=True).start()
        return s.getsockname()[1]

    def said(self, port, **given):
        return bridge.post("http://127.0.0.1:1/mcp", "tools/call", {"name": "press_key", **given, "arguments": {**given.get("arguments", {}), "port": f"{port}-k"}})

    def test_a_desktops_connection_is_closed_by_the_caller_alone(self):   # both at once left the port dead: a later call that drew it was never answered
        ends = queue.Queue()

        def serve(c, asked):
            c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 13\r\n\r\n" + b'{"result":{}}')
            c.settimeout(5)
            ends.put((b"connection: close" in asked.lower(), c.recv(1)))   # b"": the caller closed, and this side had not
        port = self.desktop(serve)
        self.assertEqual({"result": {}}, self.said(port))
        self.assertEqual((False, b""), ends.get(timeout=10))

    def test_a_call_no_desktop_took_is_not_said_to_hang_one(self):
        with mock.patch.object(bridge, "ANSWER_WAIT", .3):
            self.assertIn("took the call and did not answer", self.said(self.desktop(lambda c, asked: c.recv(1)))["error"]["message"])
        with mock.patch.object(bridge.endpoint.http.client.HTTPConnection, "connect", side_effect=TimeoutError("timed out")):
            self.assertIn("the call reached none", self.said(7780)["error"]["message"])

    def test_a_batch_has_the_time_its_steps_may_wait(self):   # eight batches that were still waiting were called hung
        wait = lambda **a: {"tool": "wait_for", "arguments": {"condition": "ticks", **a}}
        self.assertEqual(0, bridge.waits("press_key", {"key": "Escape"}))
        self.assertEqual(60, bridge.waits("wait_for", {"timeoutMs": 60000}))
        self.assertEqual(5 + 5 + 60 + 5 + 10, bridge.waits("run_batch", {"steps": [{"tool": "get_status"}, wait(timeoutMs=60000), wait()]}))

    def test_the_tools_are_asked_of_whichever_mobile_is_up(self):
        for d in "mobile", "mobile-a-change":
            with self.subTest(d), tempfile.TemporaryDirectory() as t, mock.patch.object(bridge, "STACKS", t), \
                    mock.patch.object(bridge.subprocess, "run", return_value=mock.Mock(stdout='{"result": {"tools": []}}')) as ran:
                os.makedirs(f"{t}/live/mobile-0-stopped")
                os.symlink("removed", f"{t}/live/mobile-0-stopped/serial")   # listed, and not there when it is read
                os.makedirs(f"{t}/try/{d}")
                with open(f"{t}/try/{d}/serial", "w") as f:
                    f.write("emulator-5560\n")
                self.assertEqual(["emulator-5560"], bridge.mobiles())
                bridge.request(["bridge"], "tools/list", {})
                self.assertEqual("emulator-5560", ran.call_args.kwargs["env"]["ANDROID_SERIAL"])

    def test_the_tools_are_asked_of_a_desktop_that_is_up_or_of_none(self):   # of a port nobody listens on, each scenario player waited out a connect
        with tempfile.TemporaryDirectory() as t, mock.patch.object(bridge, "DESKTOPS", t), mock.patch.dict(os.environ, HOME=t), \
                mock.patch.object(bridge, "post", return_value={"result": {"tools": []}}) as post:
            self.assertEqual(bridge.SNAPSHOT["tools"], bridge.tools("desktop", ["http://127.0.0.1:7780/mcp"], {})["tools"])
            post.assert_not_called()
            for n, at in ("2", 5), ("4", 9), ("5", None), ("npc-read", 12):   # 5 is starting; the last is no desktop
                os.mkdir(f"{t}/{n}")
                if at:
                    with open(f"{t}/{n}/first", "w"):
                        pass
                    os.utime(f"{t}/{n}/first", (at, at))
            bridge.tools("desktop", ["http://127.0.0.1:7780/mcp"], {})
            self.assertEqual("7783", post.call_args.args[2]["arguments"]["port"])

    def test_the_tools_of_a_client_asked_for_by_name_are_its_own_or_an_error(self):   # a replay was told those of another run's mobile
        own = '{"result": {"tools": [{"name": "own"}]}}'
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, HOME=t), mock.patch.object(bridge, "mobiles", return_value=["theirs"]), mock.patch.object(bridge, "reply") as reply, \
                mock.patch.object(bridge.subprocess, "run", return_value=mock.Mock(stdout=own)) as ran, mock.patch.object(bridge.endpoint, "ask", return_value=(200, own)) as asked:
            for cmd, where in (["bridge"], {"serial": "mine"}), (["http://127.0.0.1:7780/mcp"], {"port": "7783-k"}):
                ask = {"id": 1, "method": "tools/list", "params": {"arguments": where}}
                bridge.answer("x", cmd, ask)
                self.assertEqual("own", reply.call_args.kwargs["result"]["tools"][0]["name"])
                with mock.patch.object(bridge, "request", return_value={"error": {"message": "gone"}}):
                    self.assertRaisesRegex(RuntimeError, "gone", bridge.answer, "x", cmd, ask)
            self.assertEqual("mine", ran.call_args.kwargs["env"]["ANDROID_SERIAL"])
            self.assertEqual((7783, "k"), asked.call_args.args[:2])
            self.assertEqual([], os.listdir(t))   # not kept: a later freeze reads what is


if __name__ == "__main__":
    unittest.main()
