---
slug: h-build-cache-key-filestore-composite
track: harness
priority: P1
---
# The fork build's cache store key omits the FileStore/Central composite, so a FileStore change's up reuses a cache packed without its head



## alert 102 fault 502 (×1, first 2026-11-13T04:20:35+00:00)
tracks/fork/build/build.sh: the cache step's store key s$V-$CK (ck = the fork tree's or-cache/pack/gamevals/raw-cache entries) omits the FileStore (and Central) composite, so a build with FILESTORE=<head> reuses /store/s2-<ck> packed by a FileStore without the head (filestore-cs2-group-name-hash up of or:afdd657..._f463dc76491c6: no :or-cache:buildCache task ran). A FileStore change's served cache is then never its own, so no cache criterion of it (acc-1..acc-4 here) can be judged from its up; key s by the FileStore composite too (or rebuild the cache step when FDIR is set). Also seen in that reused cache: archive 12 group 3741 ([proc,in_tutorial], removed in official 242 openrs2 cache 2762, still 3741 in the fork's .data/gamevals/clientscript.rscm) carries hash 0.
