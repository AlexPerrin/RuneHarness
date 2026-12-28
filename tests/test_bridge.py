"""The devtools bridge over a client that is busy, not gone."""
import importlib.util
import json
import os
import tempfile
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location("devtools_bridge", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp/devtools_bridge.py"))
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
BUSY = {"result": {"content": [{"type": "text", "text": f"Error: {bridge.BUSY}; is the client running?"}], "isError": True}}


class Bridge(unittest.TestCase):
    def test_a_walk_goes_on_through_a_client_that_stalls(self):
        at, asked = [0, 0], []

        def client(cmd, method, params):
            tool, a = params["name"], params["arguments"]
            asked.append((tool, a.pop("port")))   # as post() does
            if len(asked) % 3 == 1:
                return BUSY
            if tool == "click":
                at[0] = min(30, at[0] + 12)
            said = {"get_client_state": {"worldX": at[0], "worldY": 0}, "wait_for": {"met": True}}.get(tool, "clicked")
            return {"result": {"content": [{"type": "text", "text": json.dumps(said) if isinstance(said, dict) else said}]}}

        with mock.patch.object(bridge, "backend", client), mock.patch.object(bridge, "minimap", return_value=(0, 0)):
            r = bridge.walk(["http://x:1/"], {"arguments": {"x": 30, "y": 0, "port": "7-k"}})["result"]
        self.assertNotIn("isError", r)
        self.assertIn("at 30,0", r["content"][0]["text"])
        self.assertEqual({"7-k"}, {p for _, p in asked})

    def test_a_client_that_never_answers_ends_and_an_act_is_not_repeated(self):
        for tool, times in (("get_dialogue", bridge.LOOKS), ("interact_npc", 1)):
            with mock.patch.object(bridge, "backend", return_value=BUSY) as asked, mock.patch.object(bridge, "session", lambda c, p, r: r), \
                    mock.patch.object(bridge, "reply") as said:
                bridge.answer("desktop", ["http://x:1/"], {"id": 1, "method": "tools/call", "params": {"name": tool, "arguments": {"port": "7-k"}}})
            self.assertEqual(times, asked.call_count)
            self.assertTrue(said.call_args.kwargs["result"]["isError"])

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


if __name__ == "__main__":
    unittest.main()
