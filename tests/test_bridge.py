"""The devtools bridge over a client that is busy, not gone."""
import importlib.util
import json
import os
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location("devtools_bridge", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp/devtools_bridge.py"))
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
BUSY = {"result": {"content": [{"type": "text", "text": f"Error: {bridge.BUSY}; is the client running?"}], "isError": True}}


class Bridge(unittest.TestCase):
    def test_a_call_naming_no_port_goes_to_the_urls_own_with_its_token(self):
        asked = []
        with mock.patch.object(bridge, "token", side_effect=lambda port: asked.append(port) or ""), \
                mock.patch.object(bridge.urllib.request, "urlopen", side_effect=OSError("nothing there")):
            r = bridge.post("http://127.0.0.1:7780/mcp", "tools/list", {})
        self.assertEqual(["7780"], asked)
        self.assertIn("no desktop client answers", r["error"]["message"])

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
            r = bridge.walk(["http://x:1/"], {"arguments": {"x": 30, "y": 0, "port": 7}})["result"]
        self.assertNotIn("isError", r)
        self.assertIn("at 30,0", r["content"][0]["text"])
        self.assertEqual({7}, {p for _, p in asked})

    def test_a_client_that_never_answers_ends_and_an_act_is_not_repeated(self):
        for tool, times in (("get_dialogue", bridge.LOOKS), ("interact_npc", 1)):
            with mock.patch.object(bridge, "backend", return_value=BUSY) as asked, mock.patch.object(bridge, "session", lambda c, p, r: r), \
                    mock.patch.object(bridge, "reply") as said:
                bridge.answer("desktop", ["http://x:1/"], {"id": 1, "method": "tools/call", "params": {"name": tool, "arguments": {"port": 7}}})
            self.assertEqual(times, asked.call_count)
            self.assertTrue(said.call_args.kwargs["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
