---
name: rebase-stack
description: >-
  Compose, resume, test or promote a CrossPoint release stack from the rebases worktree.
  Use for feature selection, stacked rebases, release branches and recording rebase decisions.
---

# Rebase a release stack

Run `scripts/rebase_stack.py` from this worktree with Python 3.11+, Git, and `requirements.txt` installed.
Keep the manifest, tool, notes and run records here. The sibling `stack-RELEASE-PROFILE` worktree contains the firmware.

## Plan before changing branches

1. Read `manifest.toml`. Use the latest **accepted** `source` for each selected feature. Check the exact
   `old_parent..source` range with `git log`; anything below that boundary belongs to its old parent.
   Never use the current tip of that old parent to guess the boundary. An empty range contributes no commits.
2. Read `notes/FEATURE.md` if present for the selected features. Look up prior run decisions for those features
   when upstream changed the same behavior; do not copy old records wholesale.
3. Run `scripts/rebase_stack.py plan 2.0.0 daily` (example). By default `2.0.0` means the local tag, not a branch.
   Use `--base origin/develop` or an exact SHA for another starting point. Fetch first if a fresh ref is needed.
   Apply the common features (`serial-harness`, then `fork-readme`) before the profile features.
   The README is common documentation and does not get a release feature code.
4. Review the resolved sources, ranges, and order. Report dirty source worktrees rather than stashing or discarding
   changes. If only unrelated untracked files remain after inspection, `start --allow-untracked` leaves them in place.
   For multiple profiles on the same release, use `--qualified` on both plan and start so destinations are unique.

## Compose and resolve

When the user requests a rebase, run the script for them and handle conflicts through to `resume`. Ask the user when
a conflict requires a behavior decision that the feature notes, tests and upstream changes do not settle.
A human can also start the script directly and hand the saved run to the agent at any conflict.

Run `scripts/rebase_stack.py start 2.0.0 daily`. This pins the inputs in `runs/2.0.0/daily.toml` before replaying.
It creates local destination branches only; it does not fetch, push, or change the source branches.
Use `resume 2.0.0 daily` after an interrupted run. For conflicts, inspect `git status` and
`git rebase --show-current-patch` in the **firmware worktree**, stage the resolution and finish `git rebase --continue`
there before resuming the script. `git rebase --abort` returns the current feature to its pinned source for a retry.

Record non-obvious decisions when made, even during a failed run:

```sh
scripts/rebase_stack.py note 2.0.0 daily controls-lock-2 \
  --trigger 'Upstream changed Confirm routing' \
  --decision 'Keep the local Files action while unlocked' \
  --verification 'Pending: hold Confirm in Files, then release'
```

Only keep a lesson if it changes a future resolution or test. Put reusable feature guidance in `notes/FEATURE.md`;
edit the existing note instead of appending release history. Put workflow-wide lessons here. Prefer an executable
serial check over repeating instructions. Omit routine Git conflicts, raw logs, and serial screenshots from notes.

## Test the final build and promote it

1. In the firmware worktree, check the pinned SDK submodule and follow the firmware repo's build and handoff rules.
   The serial harness is part of the actual final firmware. Verify the selected board environment enables
   `SERIAL_TEST_HOOKS`; a release tag alone does not enable them. Build once the full stack is assembled.
2. Record `git rev-parse HEAD` at build time. With device access authorized, flash that exact binary and follow
   `.agents/skills/device-test/SKILL.md` in the assembled firmware. Check that `device_ctl.py info` answers and run
   the selected features' behavior checks. Record failures as run notes. Do not mark the run tested on a failure.
3. Put fixes on the **owning candidate branch**, with human approval for new commits. If a parent changed, replay
   each descendant in order in the firmware worktree:

   ```sh
   git -c rebase.updateRefs=false rebase --onto NEW_PARENT RECORDED_PARENT CHILD_BRANCH
   ```

   Use the recorded parent SHA for that child, preserving its own patches. Inspect
   `git range-diff` for unexpected changes. Return to the final branch, rebuild, and repeat affected checks.
4. Record the passing result (substitute the actual board, build SHA and binary path):

   ```sh
   scripts/rebase_stack.py tested 2.0.0 daily --board default --tested-commit "$build_sha" \
     --binary "$tested_bin" --result 'Serial info and selected feature checks passed: ...'
   ```

   This records the actual artifact hash and the current branch tips. It attests to tests already performed.
5. Ask whether this run should become the source for **future rebases**. A working experimental profile need not
   supersede an accepted stack. Only after explicit acceptance run `scripts/rebase_stack.py accept 2.0.0 daily`.
   It updates each selected `source` and `old_parent` together. Review the manifest and run record. Metadata commits
   require separate approval; synchronize approved commits as described below.

## Keep every created branch synchronized with `my`

Every branch created by this workflow must track the same-named branch on `my`. This includes the `rebases` metadata
branch and every intermediate feature branch, even for an experimental stack. Check synchronization after composition,
after fixes or restacking, and after committing metadata. The user explicitly authorizes the agent to push these
branches to `my` automatically during this workflow. No per-push confirmation is needed.

- Fetch `my` and compare the affected local and remote tips. Push only the workflow branches by name. This permission
  excludes other remotes, tags, branch deletions, and branches merely used as rebase inputs.
- For a new branch or a fast-forward, use `git push --set-upstream my "$branch:refs/heads/$branch"`.
- Before restacking a published candidate, record its synchronized local and remote tip. After restacking, push with
  `--force-with-lease=refs/heads/$branch:$previous_tip`. If the remote has unexpected commits or the lease fails,
  stop and report the divergence; do not retry with a refreshed lease.
- Verify each branch against `git ls-remote --heads my "refs/heads/$branch"`; the SHA must match the local tip.
