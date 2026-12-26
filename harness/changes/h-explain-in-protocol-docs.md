---
slug: h-explain-in-protocol-docs
track: harness
priority: P2
deps:
- client-reverse-archive-243-rest
---
# docs/protocol/README.md and the reverse skill name 'protmap.py explain <build> <side> <opcode>' as the first step when a protmap row is wrong

From client-reverse-archive-243-rest's section 'protmap explain' (the user's standing word, 2026-12-24): once that client change lands, docs/protocol/README.md (the per-build process) and .claude/skills/reverse/SKILL.md name tools/protmap/protmap.py explain <build> <side> <opcode> as the first step when a row is wrong, with what it prints (sender/handler with Ghidra address and decomp file, parsed fields with transforms and source lines, the mapped prot and how identified, the round-trip comparison), replacing throwaway python -c probes of cparse. These are harness files a client run cannot commit. Done when both name it and its output matches the landed command.
