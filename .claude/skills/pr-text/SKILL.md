---
name: pr-text
description: "Write or judge a package's texts against its commit: a PR's title, body and comment, or a release's notes. A judge reads the package's standing criteria by it: claims, one-change, no-deferral, net-change, reviewed; notes for a release."
---
# A package's texts

They are files in the package's folder, `changes/<package>/`: `pr-title.txt`, `pr-body.md` and, on a PR that exists, `pr-comment.md`, or a release's
`release-notes.md`, its first line the title. The card shows them and the publish posts them as they stand. Upstream's
rules are read on its `main` as they stand now: `git show origin/main:<file>` for CONTRIBUTING.md, AGENTS.md and
`.github/pull_request_template.md`.

## The body
`pr-body.md` begins at the template's first section. Of a PR that builds on open ones of ours, the publish writes what stands above it,
from git and GitHub: `Depends on #N, which should be merged first.`, then the link to its own changes in the PR; the card shows both, and once those are merged they are gone. The template's sections, and in them:
- **Summary** opens with the PR's place, by upstream's numbers: the issue it is part of, the PR it supersedes, the open or merged PR it
  builds on, or that others build on it. Then what `main` lacks, and what this adds, one bullet a mechanic.
- **How it was tested** says on which `main`, and which PRs' heads, the head was built alone, and apart from it what was played on a client and on what tree;
  then what was not played.
- **Notes for reviewers**, each under its bold name where there is something to say: why a box is unticked, state kept outside
  varbits and varps, **Recordings**, what `main` does not have that this needs, and **Guesses**, a list of each value no source gives. Each
  has its line `// UNVERIFIED: <what> (<basis>)` where the code makes it (`#` in TOML), one in `.data/raw-cache` or an `npcs.toml` at the code that uses the data or
  in this list alone, never in the data file; `hd ready` refuses a list with no such line in a head that has code.
- **Recordings** is a table with a row for each recording the change rests on: its number linked to
  `https://rsprox.net/download/<number>`, or its id to its `https://rsprox.com/recordings/<id>/?from=<tick>&to=<tick>`; its revision and
  its world (`~/osrs-plugins-reverse/re/ref/rsprox/index.json` has both, for rsprox.com the recording's own answer: `accuracy` skill), a
  Leagues world named as one; what it was used for; the ticks where it shows that. The numbers are those the members' criteria, code and evidence
  cite, and each is opened: one that does not show what is claimed of it is left out. Below the table: which were compared
  with this version and what matched, each value that only a Leagues recording shows, said to be so (where a normal-world recording shows
  it too, that one decides), that no rate or XP rests on a Leagues recording (one that does is a guess), and what no recording was found for.
  No player's name or chat is quoted. With no recording at all, it says so in a line.

## claims
Every id, file, test name, result, "matches the wiki" tick and "verified in game" statement is true of the exact head: checked against
the diff, the results the brief prints and the source each criterion of the members cites. The form is read here too, for no program
checks it: the body as above, each recording's link, world and ticks true; the template's sections all there and its checks verbatim, only those as checkboxes, a ticked one true, the one on the build and the boot
ticked by the pass of the head alone that the brief prints; the title a
`feat:` or `fix:` subject; no link to our fork; the comment naming the head. Every test file the diff adds is named as the dupe test,
the multi-case rule or the reviewer's request it is. Each guess listed has its `UNVERIFIED:` line in the diff, or is one in `.data/raw-cache` or an `npcs.toml`, which the list may hold alone, and each such line is listed.
## one-change
One quest, feature or fix; nothing unrelated, the commits of the PRs it depends on aside; no open upstream PR for the same content; a PR it needs is stated.
## no-deferral
No not-done list, no open question, nothing promised for a later PR: every reported defect is fixed in this one.
## net-change
A new PR has no comment: its body says it all. Every push to a PR that exists has one: `pr-comment.md`, a few lines, covers exactly what the push changes since the last published head, and answers every finding
in one comment.
## reviewed
The questions of `harness/brief/judge.md`, on the code and the tests of the diff.
## notes (a release)
A few lines, as `tracks/client/release-notes.md` has them, and no more: the official build and the server it needs (the commit of our fork it was played on), in one
line; **Protocol**, unchanged from the build before or what changed, linked with the offsets at the tag; **RuneLite API**, the methods that pass and what is new, such as a plugin shown to work; a line for a fix a player
notices. How to install, what was tried and the privacy patches are the README's. A program wrote the titles of the changes since the release before it: make those lines of them, and leave out what only our own tools and checks see. Rewrite, then judge:
each is true of that build, a number only where it was measured on it (`state/probe/<the head's tree>.tsv`, its rows that `pass`), and each link at the tag names a file the head holds, of that build.

A judge that finds a text alone wrong fixes the text in the package's folder and passes the row. What is wrong in the code fails it.
