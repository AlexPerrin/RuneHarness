---
track: harness
priority: P2
closed: v10 commits every change folder (facts.save); the user's close in chat
---
# harness: a change folder's files are never committed

PRD M4: a change is one folder of this repo, committed, and git holds its history. Nothing commits it: harness/hd.py (new, answer, the criterion edits) writes the files and .claude/agents/qa.md names no commit for criteria.json. Evidence, lab run 2026-12-25 on branch v10: changes/lab-v10-notes/criteria.json (written by the qa criteria run at 14:15) stayed untracked after lab-v10-notes passed QA and landed; git status in the harness repo shows it as untracked and git ls-files changes lists only the two change.md files.
