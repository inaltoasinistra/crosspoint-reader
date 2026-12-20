---
name: rebase-stack
description: >-
  Compose, resume, test or promote a CrossPoint release stack from a firmware checkout.
  Use for feature selection, stacked rebases, release branches, recording rebase decisions and
  publishing firmware or GitHub releases, even when the stack is already assembled.
---

# Rebase a release stack

Run `rebases/rebase_stack.py` from the last accepted tooling checkout with Python 3.11+, Git and
`rebases/requirements.txt` installed. Run its tests with `python3 -B -m unittest discover -s rebases/tests`.
The tool stays in that checkout while it replays itself and the firmware in a separate `stack-RELEASE-PROFILE`
worktree under `../worktree/PROJECT/` relative to the main checkout. All checkouts share local records under
`$(git rev-parse --git-common-dir)/rebase-stack/RELEASE/PROFILE.toml`. Keep machine paths and run records out of Git.

## Block releases on failed checks

Before tagging, publishing firmware or promoting a stack, review the current and earlier run records, feature
notes and reported test results for the included features. Check any older rebase worktree for local `runs/`
records too. Restacking changes commit IDs and can carry an unresolved bug into a new candidate.

If a relevant check failed, tell the user immediately what failed, how to reproduce it and which builds it affects.
Stop publication, including any push that triggers a release. A request to release does not waive a failure.
Documenting the issue in release notes, a successful build or a verified flash cannot clear a behavior failure.

Fix the cause on the owning branch, add a regression test, rebuild and repeat the failed scenario and affected
checks. For a device failure, require a passing retest on the affected hardware with the exact production binary
to be published. Use `rebases/rebase_stack.py note` for each production retest. Include the board, commit,
binary SHA-256, scenario and result. Keep `tested` for the development build because it stores only one artifact.
If the retest is blocked, report what is missing and keep the release unpublished. Publish only verified artifacts.

## Plan before changing branches

1. Read `rebases/manifest.toml`. A source is a local branch or a pinned commit. Check the exact
   `old_parent..source` range with `git log`; anything below that boundary belongs to its old parent.
   The initial stack uses explicit `parent_branch` references because the manifest precedes those commits.
   Keep those branches aligned until promotion. If a parent has moved, inspect the original fork point and pin
   its SHA as `old_parent` before replay. Never infer a boundary from the selected profile order.
2. Read `rebases/notes/FEATURE.md` if present for the selected features. Look up prior run decisions for those features
   when upstream changed the same behavior; do not copy old records wholesale.
3. Run `rebases/rebase_stack.py plan 2.1.0 daily` (example). By default `2.1.0` means the local tag.
   Use `--base origin/develop` or an exact SHA for another starting point. Fetch first if a fresh ref is needed.
   Apply `rebases`, `serial-harness`, then `fork-readme` before the profile features. Tooling and the README
   have no release feature codes. `daily` adds Controls Lock, Dayglyph and generated covers in that order.
4. Review the resolved sources, ranges, and order. Report dirty source worktrees rather than stashing or discarding
   changes. If only unrelated untracked files remain after inspection, `start --allow-untracked` leaves them in place.
   For multiple profiles on the same release, use `--qualified` on both plan and start so destinations are unique.

## Compose and resolve

When the user requests a rebase, run the script for them and handle conflicts through to `resume`. Ask the user when
a conflict requires a behavior decision that the feature notes, tests and upstream changes do not settle.
A human can also start the script directly and hand the saved run to the agent at any conflict.

Run `rebases/rebase_stack.py start 2.1.0 daily`. This pins the source and parent SHAs in the local run before replay.
It creates local destination branches only; it does not fetch, push, or change the source branches.
Use `resume 2.1.0 daily` after an interrupted run. For conflicts, inspect `git status` and
`git rebase --show-current-patch` in the **firmware worktree**, stage the resolution and finish `git rebase --continue`
there before resuming the script. `git rebase --abort` returns the current feature to its pinned source for a retry.

Record non-obvious decisions when made, even during a failed run:

```sh
rebases/rebase_stack.py note 2.1.0 daily controls-lock-2 \
  --trigger 'Upstream changed Confirm routing' \
  --decision 'Keep the local Files action while unlocked' \
  --verification 'Pending: hold Confirm in Files, then release'
```

Only keep a lesson if it changes a future resolution or test. Put reusable guidance in `rebases/notes/FEATURE.md`;
edit the existing note instead of appending release history. Put workflow-wide lessons here. Prefer an executable
serial check over repeating instructions. Omit routine Git conflicts, raw logs, and serial screenshots from notes.

## Test the final build and promote it

1. In the firmware worktree, check the pinned SDK submodule and follow the firmware repo's build and handoff rules.
   For serial diagnostics, use a development build with `SERIAL_TEST_HOOKS`. Production builds omit these
   commands. Test production behavior with the device's physical controls before publishing.
2. Record `git rev-parse HEAD` at build time. With device access authorized, flash that exact binary and follow
   `.agents/skills/device-test/SKILL.md` in the assembled firmware. Check that `device_ctl.py info` answers and run
   the selected features' behavior checks on the development build. Record failures as run notes. Keep the run
   untested until they are resolved. Follow the release checks above for production binaries.
3. Put fixes on the **owning candidate branch**, with human approval for new commits. If a parent changed, replay
   each descendant in order in the firmware worktree:

   ```sh
   git -c rebase.updateRefs=false rebase --onto NEW_PARENT RECORDED_PARENT CHILD_BRANCH
   ```

   Use the recorded parent SHA for that child, preserving its own patches. Inspect
   `git range-diff` for unexpected changes. Return to the final branch, rebuild, and repeat affected checks.
4. Record the passing result (substitute the actual board, build SHA and binary path):

   ```sh
   rebases/rebase_stack.py tested 2.1.0 daily --board default --tested-commit "$build_sha" \
     --binary "$tested_bin" --result 'Serial info and selected feature checks passed: ...'
   ```

   This records the actual artifact hash and the current branch tips. It attests to tests already performed.
5. Ask whether this run should become the source for **future rebases**. A working experimental profile need not
   supersede an accepted stack. Only after explicit acceptance, check out the candidate tooling branch
   (`2.1.0/rebases` here) and run `rebases/rebase_stack.py accept 2.1.0 daily` there. It updates each selected
   `source` and `old_parent` together. Review the manifest and local record. Commit the promoted manifest only
   on the tooling branch with explicit approval. Use that checkout to plan the next release. The tested firmware
   keeps its original manifest and commit ID.

## Synchronize with the fork on request

Push only on explicit human instruction. Include the versioned tooling branch and each requested intermediate
branch. Verify the destination before publishing and keep unrelated branches, tags and deletions out of the push.

- Fetch `my` and compare the affected local and remote tips. Push only the requested branches by name.
- For a new branch or a fast-forward, use `git push --set-upstream my "$branch:refs/heads/$branch"`.
- Before restacking a published candidate, record its synchronized local and remote tip. After restacking, push with
  `--force-with-lease=refs/heads/$branch:$previous_tip`. If the remote has unexpected commits or the lease fails,
  stop and report the divergence; do not retry with a refreshed lease.
- Verify each branch against `git ls-remote --heads my "refs/heads/$branch"`; the SHA must match the local tip.

## Publish the latest firmware and refresh the installer

The fork's default branch `master` shows the latest stable release. Keep `develop` for upstream work.
Before preparing a new stack, compare the last stable tag with `my/master`. Carry any approved documentation
changes into their owning layers (`rebases` for this skill and `fork-readme` for the installer link).
Check for unexpected changes before moving `master`. Include that update in the explicit push authorization.

1. Link [the USB installer](https://inaltoasinistra.github.io/crosspoint-installer/) in the README and every
   release description. Keep the upstream README link first. Include the SD card procedure and USB lock warning.
   Publish `crosspoint-VERSION-x3-x4.bin`, `crosspoint-VERSION-x4pro.bin` and `SHA256SUMS` with full feature tags.
   Use `sha256sum` on the two basenames. The installer checks these against GitHub's asset digests.
2. Record the current remote `master` SHA before publishing. After the release checks above, verify that GitHub
   marks the intended stable tag Latest, that its commit matches the tested tree and that all downloads match.
   Leave `master` unchanged for drafts, prereleases and older releases.
3. With authorization, push the verified release commit to `refs/heads/master` using the recorded SHA in
   `--force-with-lease=refs/heads/master:PREVIOUS_SHA`. Restacks can change the whole history. Stop on divergence.
   Verify the remote SHA and the default branch. Never move an existing release tag.
4. Run `gh workflow run pages.yml -R inaltoasinistra/crosspoint-installer --ref master` and check its outcome.
   Verify `https://inaltoasinistra.github.io/crosspoint-installer/releases.json` lists the new tag first and
   download both Pages images to compare their SHA-256 with the published files. Report any deployment failure.
