#!/bin/zsh
# Builds fork-integration: fork-main plus each row of fork/integration-manifest.tsv.
# It never pushes. See fork/README.md for when to run it and how to push.
#
# Usage:
#   rebuild-integration.sh WORKTREE        rebuild in WORKTREE (a clean worktree, left detached)
#   rebuild-integration.sh --check         report what changed since the last build
#   rebuild-integration.sh --readme FILE   rewrite the PR table in FILE (.github/README.md)
#   rebuild-integration.sh --pr-body       print the draft pull request's description
#   rebuild-integration.sh --tag-message   print the message for a build tag
#
# PYTHON names the Python that runs the tests (default python3). Use 3.12, the shipped version.

UPSTREAM_REPO=anonnerdfrenzy/survival-llm
BASE=fork-main
TARGET=fork-integration
START='<!-- fork-integration-list:start -->'
END='<!-- fork-integration-list:end -->'

typeset -a rows

die() { print -u2 -- "rebuild-integration: $*"; exit 1 }

# Every mode reads the manifest and patches from the fork-main branch, so the
# script works the same from any worktree of the repo.
# Loads the manifest rows into $rows. Stops on a read failure or an empty
# manifest, so a rebuild never moves fork-integration to bare fork-main.
load_rows() {
  local text
  text=$(git show "$BASE:fork/integration-manifest.tsv") || die "cannot read the manifest on $BASE"
  rows=(${(f)"$(print -r -- "$text" | tail -n +2 | grep -v '^[[:space:]]*$')"})
  (( $#rows )) || die "the manifest on $BASE has no rows"
  # An edit that is not committed to fork-main is not used; say so.
  local top; top=$(git rev-parse --show-toplevel 2>/dev/null)
  if [[ -f $top/fork/integration-manifest.tsv ]] && ! git diff --quiet "$BASE" -- "$top/fork/integration-manifest.tsv"; then
    print -u2 "rebuild-integration: warning: this worktree's manifest differs from $BASE; commit it to $BASE to use it"
  fi
}

pr_field() {
  local v
  v=$(gh pr view "$1" -R "$UPSTREAM_REPO" --json "$2" --jq ".$2") && [[ -n $v ]] || return 1
  print -r -- "$v"
}

fetch_pr() { git fetch -q upstream "+pull/$1/head:refs/remotes/upstream-pr/$1" }

# The list says "upstream PR 33" in plain text. A link or "#33" from the fork
# would add a "referenced" entry on the upstream PR each time the text changes.
table() {
  print '| Change | What it does |'
  print '|---|---|'
  local row kind item reason title
  for row in $rows; do
    IFS=$'\t' read -r kind item reason <<< "$row"
    if [[ $kind == pr ]]; then
      title=$(pr_field $item title) || return 1
      print -r -- "| upstream PR $item | ${title//|/\\|} |"
    else
      print -r -- "| fork patch \`$item\` | $reason |"
    fi
  done
}

mode=${1:-}
case $mode in --check|--readme|--pr-body|--tag-message) load_rows ;; esac
case $mode in
  --check)
    git fetch -q upstream main || die "fetch failed"
    git merge-base --is-ancestor upstream/main "$BASE" \
      && print "$BASE contains upstream/main" \
      || print "upstream/main moved: merge it into $BASE, then rebuild"
    git merge-base --is-ancestor "$BASE" "$TARGET" 2>/dev/null \
      || print "$BASE moved past $TARGET: rebuild"
    for row in $rows; do
      IFS=$'\t' read -r kind item reason <<< "$row"
      [[ $kind == pr ]] || continue
      state=$(pr_field $item state) || state="state unknown (gh failed)"
      if ! fetch_pr $item; then
        print "upstream PR $item: $state, could not fetch its head"
      elif git merge-base --is-ancestor "upstream-pr/$item" "$TARGET" 2>/dev/null; then
        print "upstream PR $item: $state, head is in $TARGET"
      else
        print "upstream PR $item: $state, head changed: rebuild"
      fi
    done
    exit 0 ;;
  --readme)
    file=${2:-}; [[ -f $file ]] || die "no such file: $file"
    grep -qF -- "$START" "$file" && grep -qF -- "$END" "$file" || die "markers missing in $file"
    body=$(table) || die "could not read the PR titles"
    # macOS awk refuses a newline in -v, so the table goes in through the environment.
    BODY=$body awk -v s="$START" -v e="$END" '
      { line = $0; sub(/[ \t\r]+$/, "", line) }
      line == s && !seen { print s; print ""; print ENVIRON["BODY"]; print ""; skip = 1; seen = 1; next }
      line == e && skip { skip = 0; done = 1 }
      !skip
      END { exit !done }' "$file" > "$file.tmp" && mv "$file.tmp" "$file" \
      || { rm -f "$file.tmp"; die "the start marker must come before the end marker in $file" }
    exit 0 ;;
  --pr-body)
    print "The open upstream pull requests merged together on $BASE. Rebuilt and force-pushed; each push runs the tests here."
    print "\nCI run only. Do not merge.\n"
    table
    print "\nBuild: \`$(git rev-parse --short $TARGET)\`, $(git log -1 --format=%cd --date=short $TARGET)"
    exit 0 ;;
  --tag-message)
    print "fork-integration build $(git log -1 --format=%cd --date=short $TARGET)\n"
    table
    exit 0 ;;
  -*|'')
    sed -n '4,11p' "$0"; exit 1 ;;
esac

W=$mode
[[ -d $W ]] || die "no such worktree: $W"
g() { git -C "$W" "$@" }
[[ -z $(g status --porcelain) ]] || die "$W has uncommitted changes"

g fetch -q upstream main || die "fetch failed"
load_rows
g merge-base --is-ancestor upstream/main "$BASE" || die "upstream/main moved: merge it into $BASE first"
g checkout -q --detach "$BASE" || die "checkout failed"

for row in $rows; do
  IFS=$'\t' read -r kind item reason <<< "$row"
  if [[ $kind == patch ]]; then
    git show "$BASE:fork/patches/$item" | g am -q || die "patch $item did not apply; run git -C $W am --abort"
    continue
  fi
  state=$(pr_field $item state) || die "gh could not read upstream PR $item"
  case $state in
    MERGED) print "upstream PR $item is merged: delete its row"; continue ;;
    OPEN) ;;
    *) die "upstream PR $item is $state: decide whether to drop its row" ;;
  esac
  fetch_pr $item || die "could not fetch upstream PR $item"
  if g merge-base --is-ancestor "upstream-pr/$item" HEAD; then continue; fi
  title=$(pr_field $item title) || die "gh could not read upstream PR $item"
  if ! g merge --no-ff -q "upstream-pr/$item" -m "Merge upstream PR $item: $title"; then
    # rerere fills in conflicts it has seen before but leaves the merge open.
    # "rerere remaining" also lists conflicts rerere cannot handle (a file
    # deleted on one side), so a non-empty list means a person must look.
    unresolved=$(g rerere remaining)
    if [[ -n $unresolved ]]; then
      die "conflict in upstream PR $item: ${unresolved//$'\n'/ }. Fix it, run git -C $W commit, then rerun (rerere keeps the fix)"
    fi
    left=(${(f)"$(g diff --name-only --diff-filter=U)"})
    g add -- $left && g commit -q --no-edit || die "commit failed for upstream PR $item"
  fi
done

"${PYTHON:-python3}" "$W/tests/run_all.py" || die "tests failed; $TARGET not moved"
g branch -f "$TARGET" HEAD || die "could not move $TARGET"
head=$(g rev-parse --short HEAD)
print "built $TARGET at $head, tree $(g rev-parse --short 'HEAD^{tree}')"
g fetch -q origin "$TARGET" 2>/dev/null
if g rev-parse -q --verify "origin/$TARGET" >/dev/null; then
  if [[ -z $(g diff "origin/$TARGET" HEAD --stat) ]]; then
    print "same tree as origin/$TARGET: no push needed"
  else
    print "tree differs from origin/$TARGET"
  fi
fi
