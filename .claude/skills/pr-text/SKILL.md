---
name: pr-text
description: "Write or judge a package's texts against its commit: a PR's title, body and comment, or a release's notes. A judge reads the package's standing criteria by it: claims, one-change, no-deferral, net-change; notes-needs and notes-changes for a release."
---
# A package's texts

They are files in the package's folder, `changes/<package>/`: `pr-title.txt`, `pr-body.md` and `pr-comment.md`, or a release's
`release-tag.txt`, `release-title.txt` and `release-notes.md`. The card shows them and the publish posts them as they stand. Upstream's
rules are read on its `main` as they stand now: `git show origin/main:<file>` for CONTRIBUTING.md, AGENTS.md and
`.github/pull_request_template.md`.

## claims
Every id, file, test name, result, "matches the wiki" tick and "verified in game" statement is true of the exact head: checked against
the diff, the results the brief prints and the source each criterion of the members cites. The form is read here too, for no program
checks it: the template's sections all there and its checks verbatim, only those as checkboxes, a ticked one true, the one on the build and the boot
ticked by the pass of the head alone that the brief prints; the title a
`feat:` or `fix:` subject; no link to our fork; the comment naming the head. Every test file the diff adds is named as the dupe test,
the multi-case rule or the reviewer's request it is.
## one-change
One quest, feature or fix; nothing unrelated; no open upstream PR for the same content; a PR it needs is stated.
## no-deferral
No not-done list, no open question, nothing promised for a later PR: every reported defect is fixed in this one.
## net-change
On a PR that exists, `pr-comment.md` covers exactly what the push changes since the last published head, and answers every finding
in one comment.
## notes-needs, notes-changes (a release)
The notes say what the release needs to run, and name each member's change and nothing that is not in the commit.

A judge that finds a text alone wrong fixes the text in the package's folder and passes the row. What is wrong in the code fails it.
