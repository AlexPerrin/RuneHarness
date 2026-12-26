---
slug: client-docs-state-doc-line
track: client
priority: P3
deps:
- h-client-state-doc-conflicts
---
# CLAUDE.md names check-state-doc, which the harness gate no longer has: docs/client-state.md goes

The client repo's CLAUDE.md keeps docs/client-state.md 'only because the harness gate's check-state-doc reads the probe result from it; to go when that criterion is retired'. h-client-state-doc-conflicts retires it: no check reads the file, and a change's probe figure stays in evidence/<slug>/api-probe.tsv. Done when CLAUDE.md names no check-state-doc, docs/client-state.md is gone with the facts only it holds moved to the doc that owns each (docs/offsets.md, docs/plugin-host.md, docs/app-telemetry.md), and nothing in the repo links to it.
