---
name: probe
description: "Find out what the test server does or sends, read-only: logs, packets, gamevals and cache data. Use when a client feature depends on server behaviour, or to write a blocker's repro for a server change."
---
# Probe (read-only)

- Logs: `python3 stack/server.py log <name> [regex]`. `<name>` is a server you brought up (`tracks/fork/track.md`, "Play it by hand") or
  the deployed one, `live`, which is only ever read.
- Packets of ours: the RSProx recording of a desktop on your own server. `python3 -c 'import sys; sys.path.insert(0, "stack"); import
  desktop; print("\n".join(desktop.transcripts("<name>", "<port>")[0].values()))'` logs out the desktop of that `port` (as its start printed it; each one that runs) and prints
  every recording of the server as text.
- Packets of the official game: `grep -liE <packet|text> ~/osrs-plugins-reverse/re/ref/rsprox/txt/*.txt`. They hold other players' names
  and chat: cite ids and packets, never quote them. The Android protocol's notes are in the client repo's docs.
- An account's state: the devtools' data tools on a client logged in as it (`get_var`, `get_inventory`, `get_skills`).
- Names, ids and game data: `osrs-mcp` (`gameval_search`, `cache_search`, `wiki_search`, `wiki_page`, `wiki_npc_spawns`).

## A blocker (the client's dev files a server change)
`python3 harness/hd.py new <slug> --track fork --title ... --body ... --blocks <the client change>`: the body holds the repro on the test
server, the expected behaviour and its source. Never a workaround in the client.
