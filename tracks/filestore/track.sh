#!/usr/bin/env bash
# tracks/filestore/track.sh <verb> <slug> [key]: the FileStore track (docs/ARCHITECTURE.md §11). FileStore is the cache library the game
# server and its cache tools use, so a FileStore head reaches the test server only inside a server
# image built with it (the fork's build with FILESTORE=<clone>:<commit>). Env from hd: HD_ROOT HD_KEY HD_TREE HD_TCOMMIT HD_HEAD
# HD_REPO HD_BUILDS and the short names SLUG HEAD T TCOMMIT BASE CLONE BUILD EVIDENCE. Verbs:
#   recipe            one version per verb the pass keys a job by (build, gate)
#   build <slug> [key]  the candidate compiled (gradle assemble) in the build copy <repo>/.worktrees/<slug>-build, in a container
#   test              every module's tests (gradle test) in the build copy (a criterion: cwd the build copy), data/cache the fork staging revision's cache
#   gate <slug> <key> the build copy at the candidate, then `hd gate`: every scripted criterion
#   publish <slug> <commit>  the commit's modules and its all POM published (gradle publish) to <repo>/.worktrees/<slug>-filestore/.m2,
#                     the Maven directory a fork build with FILESTORE resolves every dev.or2 module it holds from (fork build/filestore.init.gradle)
#   up <slug> [N]     a test server built from the fork's staging and Central's (as the deploy builds it) with this head as its
#                     FileStore; N desktops (1 by default) logged in by token (the fork's up N)
#   down | log        the fork's, for that server
set -euo pipefail
verb=$1; slug=${2:-${SLUG:-}}; arg=${3:-}
self=$(cd "$(dirname "$0")" && pwd)
root=${HD_ROOT:-$(cd "$self/../.." && pwd)}; hd="python3 $root/harness/hd.py"
repo=${HD_REPO:-$HOME/src/OpenRune-FileStore}
fork=${FORK_REPO:-$HOME/src/OpenRune-Server}; central=${CENTRAL_REPO:-$HOME/src/OpenRune-Central-Server}
case "$verb" in recipe) printf 'build filestore-2\ngate filestore-2\n'; exit 0 ;; esac
[ -f "$root/harness/changes/$slug.md" ] || case $slug in live|staging) ;; *) echo "no change \"$slug\": tracks/filestore/track.sh <verb> <slug> [key]" >&2; exit 2 ;; esac   # staging, live: the fork deploy's composite publishes through here
state=$root/state/$slug; mkdir -p "$state"
copy=$repo/.worktrees/$slug-build
size=(--cpus=4 --memory=5g)
slot() {  # slot <command...>: the command under one of the HD_BUILDS build slots (the first free, else waiting on the first)
  local n=${HD_BUILDS:-3} i fd rc tried=; mkdir -p ~/.cache/hd
  for i in $(seq 1 "$n") 1; do exec {fd}> ~/.cache/hd/build.$i.lock   # machine-wide, as the gradle-<i> volume it guards: every checkout takes the same slots
    if [ "$i" = 1 ] && [ -n "$tried" ]; then flock "$fd"; else flock -n "$fd" || { exec {fd}>&-; tried=1; continue; }; fi
    "${@//@SLOT@/$i}"; rc=$?; exec {fd}>&-; return $rc
  done
}
gradle() {  # gradle <tasks...>: in the build copy, in a container, the build slot's Gradle home;
  # JDK 17: the head's own wrapper (Gradle 7.4.2) runs on none newer; gradlew is committed 100644, so bash runs it;
  # the build script resolves HOSTING_DIRECTORY (the publish target) at configuration, its default a Windows path no URI takes
  local i; for i in $(seq 1 "${HD_BUILDS:-3}"); do docker run --rm -v "gradle-$i:/gradle" eclipse-temurin:21 chown 1000:1000 /gradle; done
  slot docker run --rm --init "${size[@]}" --name "filestore-$slug-$$" -u 1000:1000 -e HOME=/gradle/home -e GRADLE_USER_HOME=/gradle \
    -e HOSTING_DIRECTORY="${HOSTING_DIRECTORY:-$copy/.m2}" -v "gradle-@SLOT@:/gradle" -v "$repo/.git:$repo/.git:ro" -v "$copy:$copy" -w "$copy" \
    eclipse-temurin:17 bash ./gradlew --console=plain --no-daemon --max-workers=4 -Dorg.gradle.jvmargs=-Xmx1536m "$@"
}
checkout() {  # the build copy at the candidate commit
  local tc=${TCOMMIT:-${arg:-dev/$slug}}  # no key before the first candidate: the dev ref
  if [ -d "$copy" ]; then git -C "$copy" reset -q --hard "$tc" && git -C "$copy" clean -fdq; else git -C "$repo" worktree add -q --detach "$copy" "$tc"; fi
  $hd own worktree "$copy" "$slug"   # released with the change (docs/ARCHITECTURE.md §6)
}
case "$verb" in
  build) checkout; if gradle assemble -x test; then [ -z "${HD_KEY:-}" ] || $hd job build "$HD_KEY" ok "assembled ${T:-}"; else [ -z "${HD_KEY:-}" ] || $hd job build "$HD_KEY" fail "gradle assemble"; exit 1; fi ;;
  test) copy=${BUILD:-$copy}   # upstream's tools tests read ../data/cache (git-ignored): the OSRS cache of the revision the fork's staging builds from
      gk=$(git -C "$fork" rev-parse -q --verify "staging:game.example.yml" | cut -c1-12); cs=or-cache-store-$gk; $hd own volume "$cs" "$slug"
      rm -rf "$copy/data/cache"; mkdir -p "$copy/data/cache"   # a copy, never the store mounted: a test may open it read-write
      docker run --rm -u 1000:1000 -v "$cs:/store:ro" -v "$copy/data/cache:/cache" eclipse-temurin:21 cp -a "/store/g-$gk/.data/cache/LIVE/." /cache/ \
        || { echo "no cache of revision $gk in volume $cs: build the fork's staging (tracks/fork/track.sh build) first" >&2; exit 1; }
      gradle test ;;
  publish) copy=$repo/.worktrees/$slug-filestore; checkout; rm -rf "$copy/.m2"; gradle publish ;;   # to HOSTING_DIRECTORY: $copy/.m2
  gate) checkout; BUILD=$copy exec $hd gate "$slug" "${HD_KEY:-${T:-$HD_TREE}:filestore-1}" "$copy" ;;
  up) tc=$(git -C "$fork" rev-parse staging)   # the tree live desktops log in to: token login, built with the Central the deploy carries
      c=$(git -C "$central" rev-parse --verify -q staging) && export CENTRAL="$central:$c"
      FILESTORE="$repo:${HEAD:-$(git -C "$repo" rev-parse "dev/$slug")}" TCOMMIT=$tc HD_KEY= HD_REPO=$fork bash "$self/../fork/track.sh" build "$slug" "$tc"
      HD_REPO=$fork exec bash "$self/../fork/track.sh" up "$slug" "$arg" ;;
  down|log) HD_REPO=$fork exec bash "$self/../fork/track.sh" "$verb" "$slug" "$arg" ;;
  *) echo "verbs: recipe build test publish gate up down log" >&2; exit 2 ;;
esac
