---
slug: h-client-gate-readme-not-apk
track: harness
priority: P2
---
# client gate: README.md is no APK input (noapk in tracks/client/gate/gate.sh), so a progress-only change passes mobile-evidence, probe and state-doc with nothing to measure

tracks/client/gate/gate.sh noapk='^(docs|protmap|tools/protmap)/' omits README.md. track.sh progress always rewrites the README progress block, so every progress refresh (client-progress-refresh head 1b7bf84: README.md + docs/progress*) fails check-evidence ('no logcat extract'), check-probe ('no api-probe.tsv') and check-state-doc ('no probe result') although the APK is unchanged from origin/main b81b49f. Fix: noapk='^(README\.md$|docs/|protmap/|tools/protmap/)' (and track.md's Seed criteria line naming the paths); test: untouched() passes on a diff of README.md and docs/ only.
