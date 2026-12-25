# PR lab track

AlexPerrin/pr-lab is our own repo and its own upstream: the loop's GitHub paths run against it with no maintainer in them. A
change here is a test of the harness, named `lab-*`; its definition says exactly what to commit, nothing more. The live
branch is the one hd.yaml names; the check fails when a file named `FAIL` is at the root. No build, no server, no game, no
skills.

## Standing criteria
- A change: the diff of its branch against its base is what the definition says, and nothing else.
- A package: its branch holds its members' commits on upstream main and nothing else, and every claim in `pr-title.txt`,
  `pr-body.md` and `pr-comment.md` is true of that head. Plain text, a line each is enough; no template.
