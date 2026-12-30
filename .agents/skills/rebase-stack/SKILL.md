---
name: rebase-stack
description: >-
  Compose, resume, test or promote a CrossPoint release stack from a firmware checkout.
  Use for stacked rebases, release branches, recording rebase decisions and
  publishing firmware or GitHub releases, even when the stack is already assembled.
---

# Rebase a release stack

Run `rebases/rebase_stack.py` from the last accepted tooling checkout with Python 3.11+, Git and
`rebases/requirements.txt` installed. Run its tests with `python3 -B -m unittest discover -s rebases/tests`.
The tool stays in that checkout while it replays itself and the firmware in a separate `stack-VERSION-REVISION`
worktree under `../worktree/PROJECT/` relative to the main checkout. All checkouts share local records under
`$(git rev-parse --git-common-dir)/rebase-stack/VERSION/REVISION.toml`. Keep machine paths and run records out of Git.

## One full stack

Use `VERSION/REVISION/FEATURE`, for example `2.1.0/0/generated-covers`. A fresh full rebase on
the same upstream version advances all six branches together. Fixes within a candidate keep its revision.
Start at revision 0 on a new upstream version. Reserve numbers even for incomplete runs.
Keep `VERSION/REVISION` free of branch refs so it can contain all six layers. Tags have a separate namespace.

For historical evidence, read the original `daily.toml` files in place. The original `2.1.0` branches map
to `2.1.0/0/`, `2.1.0-cl-dg-gc.2` to `2.1.0/1/` and `2.1.0-cl-dg-gc.3` to `2.1.0/2/`. Compare actual SHAs
before using those records. The accepted sources are on revision 0. Before the next real run, reconcile
the newer revision 2 Controls Lock, Dayglyph and OPDS changes with the accepted tooling and README.
Verify the ranges and obtain explicit approval
for source changes. Block publication if a required fix is missing.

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
   its SHA as `old_parent` before replay. Never infer a boundary from branch order.
2. Read `rebases/notes/FEATURE.md` if present for the selected features. Look up prior run decisions for those features
   when upstream changed the same behavior; do not copy old records wholesale.
3. Fetch `my` before allocating a revision. Run `rebases/rebase_stack.py plan 2.1.0` (example).
   The default base is `refs/tags/2.1.0`. Use `--base origin/develop` or an exact SHA for another starting point.
   Always apply `rebases`, `serial-harness`, `fork-readme`, `controls-lock-2`, `dayglyph-clock` and
   `generated-covers` in that order. Only the final branch contains the full release.
4. Review the resolved sources, ranges, and order. Report dirty source worktrees rather than stashing or discarding
   changes. If only unrelated untracked files remain after inspection, `start --allow-untracked` leaves them in place.
   Pin the printed revision with `--revision` on start. If it is stale, review a new plan.

## Compose and resolve

When the user requests a rebase, run the script for them and handle conflicts through to `resume`. Ask the user when
a conflict requires a behavior decision that the feature notes, tests and upstream changes do not settle.
A human can also start the script directly and hand the saved run to the agent at any conflict.

For revision 3, run `rebases/rebase_stack.py start 2.1.0 --revision 3`. This pins source and parent SHAs.
It creates local destination branches only; it does not fetch, push, or change the source branches.
Use `resume 2.1.0 --revision 3` after an interrupted run. For conflicts, inspect `git status` and
`git rebase --show-current-patch` in the **firmware worktree**, stage the resolution and finish `git rebase --continue`
there before resuming the script. `git rebase --abort` returns the current feature to its pinned source for a retry.

Record non-obvious decisions when made, even during a failed run:

```sh
rebases/rebase_stack.py note 2.1.0 --revision 3 controls-lock-2 \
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
   rebases/rebase_stack.py tested 2.1.0 --revision 3 --board default --tested-commit "$build_sha" \
     --binary "$tested_bin" --result 'Serial info and selected feature checks passed: ...'
   ```

   This records the actual artifact hash and the current branch tips. It attests to tests already performed.
5. Ask whether this run should become the source for **future rebases**.
   Only after explicit acceptance, check out the candidate tooling branch (`2.1.0/3/rebases` here)
   and run `rebases/rebase_stack.py accept 2.1.0 --revision 3` there. It updates each layer's
   `source` and `old_parent` together. Review the manifest and local record. Commit the promoted manifest only
   on the tooling branch with explicit approval. Use that checkout to plan the next release. The tested firmware
   keeps its original manifest and commit ID.

## Synchronize with the fork on request

Push only on explicit human instruction. Include the versioned tooling branch and each requested intermediate
branch. Verify the destination before publishing and keep unrelated branches, tags and deletions out of the push.

The original `VERSION/FEATURE` branches can coexist with `VERSION/REVISION/FEATURE`. Verify the new
branches before any separately authorized cleanup of old remote refs.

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

Before publishing, run `gh workflow list --all -R inaltoasinistra/crosspoint-reader --json path,state`.
Require `.github/workflows/release.yml` (Compile Release) to be `disabled_manually` on the fork.
Stop if its state cannot be verified or an upstream change introduces another automatic firmware publisher.
The inherited workflow expects an upstream tag and can overwrite tested binaries. Leave other CI jobs enabled.

Use the tested branch revision in `VERSION-REVISION` tags, e.g. `2.1.0-2` for `2.1.0/2/generated-covers`.
The hyphen avoids a ref conflict with the upstream `2.1.0` tag. Verify the installer accepts both images
and their embedded About version (`2.1.0/2` here). If the tag already exists, stop and prepare a new revision.

1. Link [the USB installer](https://inaltoasinistra.github.io/crosspoint-installer/) in the README and every
   release description. Keep the upstream README link first. Include the SD card procedure and USB lock warning.
   Publish `crosspoint-VERSION-rREVISION-x3-x4.bin`, `crosspoint-VERSION-rREVISION-x4pro.bin` and `SHA256SUMS`.
   Include all features, board limitations and changes since the previous release in the description.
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
