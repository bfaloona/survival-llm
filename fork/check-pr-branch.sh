#!/bin/zsh
# Fails when a branch meant for an upstream pull request holds fork-only files.
# Usage: check-pr-branch.sh BRANCH_OR_COMMIT [BRANCH_NAME]
# The pre-push hook in fork/README.md runs it for every branch except
# fork-main and fork-integration.

ref=$1; name=${2:-$1}
[[ -n $ref ]] || { print -u2 "usage: check-pr-branch.sh BRANCH_OR_COMMIT [BRANCH_NAME]"; exit 2 }
# A stale upstream/main gives an old merge base, and upstream's own newer
# files would then look like fork files. A failed fetch is not fatal.
git fetch -q upstream main 2>/dev/null
base=$(git merge-base upstream/main "$ref") || { print -u2 "no common history with upstream/main: $ref"; exit 2 }

pattern='^(fork/|\.github/README\.md$|\.github/workflows/)'
# The tests workflow is upstream PR 42 itself, so that branch may carry it.
[[ $name == ci/tests-workflow ]] && pattern='^(fork/|\.github/README\.md$)'

bad=$(git diff --name-only "$base" "$ref" | grep -E "$pattern")
if [[ -n $bad ]]; then
  print -u2 "$name holds fork-only files; it must start from upstream/main:"
  print -u2 -- "$bad"
  exit 1
fi
