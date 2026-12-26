---
slug: h-osrs-mcp-launcher-orphan-container
track: harness
priority: P2
---
# mcp/osrs-mcp.sh cleanup can miss a container not yet made, leaving it running

Run 714: tests/test_osrs_mcp_launcher.py test_a_start_removes_the_clients_predecessor errored once in 5 runs at load 10. By reading (not reproduced alone): mcp/osrs-mcp.sh's cleanup can run docker rm -f before the backgrounded docker run has made the container (in the fake: before it wrote its pid), so nothing ends the server: the test times out at 20 s and leaves a sleep 1000; the real launcher could leave a container the same way. Done when the launcher cannot leave its container behind whenever it is ended, with a test that ends it before the container exists.

## alert 131 fault 714 (×1, first 2026-12-25T19:01:49+00:00)
tests/test_osrs_mcp_launcher.py is flaky under load (test_a_start_removes_the_clients_predecessor errored once in 5 runs at load 10): mcp/osrs-mcp.sh's cleanup can run docker rm -f before the backgrounded docker run has made the container (in the fake: before it wrote its pid), so nothing ends the server: the test times out at 20 s and leaves a sleep 1000; the real launcher could leave a container the same way. By reading, not reproduced alone.
