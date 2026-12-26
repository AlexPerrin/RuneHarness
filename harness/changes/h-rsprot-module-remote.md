---
slug: h-rsprot-module-remote
track: harness
priority: P2
---
# The android RSProt module branches and tags are pushed to a remote the harness owns

The user's word (2026-12-25). h-rsprot-module-versioned landed (module commits on branches android/<rev> in ~/src/rsprot, tagged android-<version>, the build keyed on them, track.sh rsprot publishing), but its 'pushed, so it survives a lost checkout' part did not: ~/src/rsprot has only origin = blurite/rsprot (upstream, never pushed to), so android/242 (fa35a113), android/243 (a28df3b5) and the tags android-1.0.0-ALPHA-20261106.102, -20261211.93, -20261211.94 exist on this machine alone; a lost or re-cloned checkout loses the modules every fork build pins. Create or name a remote the harness owns (e.g. a fork AlexPerrin/rsprot, as the server and FileStore forks are), add it to ~/src/rsprot under a name that is not origin, push the android/* branches and android-* tags, and have track.sh rsprot push the branch and tag it makes; a fresh clone restores every pinned module from that remote. hd.yaml or the fork track names the remote. Done when the three tags and two branches are on the remote, track.sh rsprot pushes new ones (a test), and nothing is ever pushed to blurite/rsprot.
