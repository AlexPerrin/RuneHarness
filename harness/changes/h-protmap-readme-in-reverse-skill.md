---
slug: h-protmap-readme-in-reverse-skill
track: harness
priority: P2
deps:
- client-reverse-archive-243-rest
---
# The reverse skill points a protmap run to tools/protmap/README.md first

From client-reverse-archive-243-rest's section 'A map of tools/protmap so a run reads its entry points, not every file' (the user's standing word, 2026-12-25): once that client change lands with tools/protmap/README.md (each module's job, inputs, outputs and usual functions; the per-build data files; protmap explain for one row), .claude/skills/reverse/SKILL.md tells a run on tools/protmap to read that README first instead of cat-ing the modules. A harness file a client run cannot commit. Done when the skill names it and the path matches the landed README.
