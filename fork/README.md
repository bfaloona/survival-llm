# How this fork is kept

## Branches

| Branch | Content | Updated by | Force-pushed |
|---|---|---|---|
| `main` | The original's main branch, nothing else | Fast-forward to `upstream/main` | Never |
| `fork-main` (default) | `main`, the tests workflow (upstream PR 42), `.github/README.md`, this folder | Merge of `upstream/main` | Never |
| `fork-integration` | `fork-main` plus each row of `integration-manifest.tsv` | `rebuild-integration.sh` | Yes, with `--force-with-lease` |
| Tags `fork-integration-YYYYmonDD` | One pushed build each | Made after a push | Never |
| Pull request branches | Start from `upstream/main` | By hand | As needed |

The root `README.md` and `docs/` are never changed here. Installed copies of the app read `docs/` from the original's web page.

## Rules

- Start every pull request branch from `upstream/main`, never from `fork-main` or `fork-integration`.
- Write "upstream PR 33" in commit messages and pull request text. A `#33` or a link to the PR from the fork adds a "referenced" entry on the upstream PR.
- Name the repo and base in every pull request command on the fork: `gh pr create -R bfaloona/survival-llm --base fork-main ...`. Without them, `gh` can open the pull request on the original.
- Do not push parked or dated branches. Each pushed branch shows on the original's network graph.
- `fork-integration` is source only: no installer, no releases, no GitHub Pages.

## Guard before each push

`check-pr-branch.sh BRANCH` fails if the branch holds fork-only files (`fork/`, `.github/README.md`, or `.github/workflows/` outside `ci/tests-workflow`). Install it as a local `pre-push` hook in the main checkout's `.git/hooks/pre-push`:

```sh
#!/bin/sh
# Blocks fork-only files on branches meant for upstream pull requests.
# The pushed-to branch name decides, so "fork-main:fix/x" is checked too.
script=$(git show fork-main:fork/check-pr-branch.sh) || {
  echo "pre-push: no local fork-main to read the guard from; run git fetch origin fork-main:fork-main" >&2
  exit 1
}
while read -r local_ref local_sha remote_ref remote_sha; do
  case $remote_ref in
    refs/heads/fork-main|refs/heads/fork-integration|refs/tags/*) continue ;;
  esac
  [ "$local_sha" = 0000000000000000000000000000000000000000 ] && continue
  printf '%s\n' "$script" | zsh -s -- "$local_sha" "${remote_ref#refs/heads/}" || exit 1
done
```

## Rebuild `fork-integration`

The rebuild needs the `upstream` remote (`https://github.com/anonnerdfrenzy/survival-llm.git`), `gh`, and rerere (`git config rerere.enabled true`).

1. Run `fork/rebuild-integration.sh --check` at the start of a work session, or weekly.
2. If `upstream/main` moved: fast-forward `main`, then merge `upstream/main` into `fork-main`.
3. If an upstream PR merged, delete its row from `integration-manifest.tsv`. If one closed without a merge, decide whether to drop it. A patch row stays until the pull requests it joins carry the fix; then delete it. Commit the change to `fork-main`: the script reads the manifest and patches from the `fork-main` branch, not from the working copy.
4. Run `PYTHON=python3.12 fork/rebuild-integration.sh WORKTREE`, where WORKTREE is a clean worktree that the script leaves detached. It merges each row, applies the patches, runs the tests, and moves the local `fork-integration`. It never pushes.
5. If the manifest changed, run `fork/rebuild-integration.sh --readme .github/README.md` on `fork-main` and commit the result.

A conflict the script has not seen stops it. Fix the files, run `git commit` in WORKTREE, then run the script again: rerere records the fix and replays it on later rebuilds. Set `git config gc.rerereResolved 365` so a fix that goes unused for a while is kept.

## Push a build

Push only when the tree changed and something needs it: a CI run, or a person who tries the build.

1. Run `git push --force-with-lease origin fork-integration`.
2. Run `fork/rebuild-integration.sh --tag-message > MSGFILE`, then `git tag -a fork-integration-YYYYmonDD -F MSGFILE fork-integration`, then `git push origin` with the tag name. Keep the newest three tags.
3. Run `fork/rebuild-integration.sh --pr-body > BODYFILE`, then `gh api -X PATCH repos/bfaloona/survival-llm/pulls/NUMBER -F body=@BODYFILE` with the standing draft pull request's number (`gh pr edit` fails on this repo with a Projects (classic) error).
4. Watch the test run on that pull request.

To follow the branch after a force-push, run `git fetch`, then `git reset --hard origin/fork-integration`, or check out a tag.

## CI

The tests workflow runs for each pull request on the fork, and for pushes to `main`. A push to `fork-main` or `fork-integration` starts no run. To test one branch, open a draft pull request into `fork-main` and close it after the run:

`gh pr create -R bfaloona/survival-llm --base fork-main --head BRANCH --draft --title "CI: BRANCH" --body "CI run only. Do not merge."`

One draft pull request from `fork-integration` into `fork-main` stays open, so each push of a build runs the tests.
