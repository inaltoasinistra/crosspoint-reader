#!/usr/bin/env python3
"""Compose local release branches from pinned feature ranges."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import tomlkit
from tomlkit.toml_document import TOMLDocument
from tqdm import tqdm


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "rebases/manifest.toml"
COMMON = ["rebases", "serial-harness", "fork-readme"]


def git(directory: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", directory, *args], capture_output=True, text=True)
    if result.returncode:
        raise ValueError(f"git {' '.join(args)} in {directory}:\n{result.stderr or result.stdout}")
    return result.stdout.strip()


def commit(directory: Path, ref: str) -> str:
    return git(directory, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")


def require_ancestor(parent: str, tip: str) -> None:
    git(ROOT, "merge-base", "--is-ancestor", parent, tip)


def upstream_version(value: str) -> str:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise argparse.ArgumentTypeError("Expected an upstream version such as 2.1.0")
    return value


def revision_number(value: str) -> int:
    if not re.fullmatch(r"0|[1-9][0-9]*", value):
        raise argparse.ArgumentTypeError("Expected a nonnegative revision number")
    return int(value)


def next_revision(common: Path, version: str) -> int:
    # A partial run reserves its number even if only one branch or the run record survives.
    used = set()
    refs = git(ROOT, "for-each-ref", "--format=%(refname)", f"refs/heads/{version}/",
               f"refs/remotes/my/{version}/")
    for ref in refs.splitlines():
        parts = ref.split(f"/{version}/", 1)[1].split("/")
        if len(parts) >= 2 and parts[0].isdecimal():
            used.add(int(parts[0]))
    records = common / "rebase-stack" / version
    used.update(int(p.stem) for p in records.glob("*.toml") if p.stem.isdecimal())
    directory = common.parent.parent / "worktree" / common.parent.name
    prefix = f"stack-{version}-"
    for path in directory.glob(prefix + "*"):
        suffix = path.name.removeprefix(prefix)
        if suffix.isdecimal():
            used.add(int(suffix))
    return max(used, default=-1) + 1


def load(path: Path) -> TOMLDocument:
    return tomlkit.parse(path.read_text())


def save(path: Path, data: dict | TOMLDocument) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(tomlkit.dumps(data))
            output.flush()
            os.fsync(output.fileno())
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def worktrees() -> dict[str, Path]:
    result = {}
    for record in git(ROOT, "worktree", "list", "--porcelain", "-z").split("\0\0"):
        fields = dict(field.split(" ", 1) for field in record.split("\0") if " " in field)
        if "branch" in fields and "prunable" not in fields:
            result[fields["branch"].removeprefix("refs/heads/")] = Path(fields["worktree"])
    return result


def dirty(directory: Path, include_untracked: bool = True) -> bool:
    untracked = "normal" if include_untracked else "no"
    return bool(git(directory, "status", "--porcelain", f"--untracked-files={untracked}"))


def source_tip(source: str) -> str:
    return commit(ROOT, source if re.fullmatch("[0-9a-f]{40}", source) else f"refs/heads/{source}")


def source_parent(feature: dict) -> str:
    # The initial manifest predates its descendants. Resolve their explicit parents once per run.
    if "parent_branch" in feature:
        if "old_parent" in feature:
            raise ValueError("Specify only one of parent_branch and old_parent")
        return commit(ROOT, "refs/heads/" + feature["parent_branch"])
    boundary = feature["old_parent"]
    if not re.fullmatch("[0-9a-f]{40}", boundary):
        raise ValueError(f"{feature['source']}: old_parent must be a full commit SHA")
    return boundary


def check_common_range(name: str, boundary: str, tip: str, action: str) -> None:
    # Keep firmware commits out of tooling and documentation ranges.
    paths = git(ROOT, "diff", "--no-renames", "--name-only", boundary, tip).splitlines()
    if name == "rebases":
        if paths and all(path.startswith(("rebases/", ".agents/skills/rebase-stack/")) for path in paths):
            return
        allowed = "rebases/ and .agents/skills/rebase-stack/"
    else:
        if set(paths) == {"README.md", "README.upstream.md"}:
            return
        allowed = "README.md and README.upstream.md"
    found = ", ".join(paths) or "no changes"
    message = f"{name} must change only {allowed}; found {found}"
    if action == "start":
        raise ValueError(message)
    print(message, file=sys.stderr)


def plan(args: argparse.Namespace, manifest: TOMLDocument, main_checkout: Path) -> dict:
    catalog = manifest["features"]
    required = manifest["build"]["required_first"]
    names = [*required, *manifest["build"]["features"]]
    if required != COMMON:
        raise ValueError(f"required_first must be {COMMON}")
    if len(names) != len(set(names)) or set(names) != set(catalog) or "profiles" in manifest:
        raise ValueError("The full stack must include every layer exactly once")
    workspace = main_checkout.parent / "worktree" / main_checkout.name / f"stack-{args.release}-{args.revision}"
    run = dict(base_ref=args.base, base=commit(ROOT, args.base), workspace=str(workspace), status="candidate", steps=[])
    print(f"Base: {args.base} at {run['base']}")
    checked_out = worktrees()
    prefix = f"{args.release}/{args.revision}"
    # A branch at either parent blocks every layer. Tags live in a separate namespace.
    if (git(ROOT, "branch", "--list", args.release, prefix)
            or git(ROOT, "branch", "--remotes", "--list", f"my/{args.release}", f"my/{prefix}")):
        raise ValueError(f"Existing branch blocks {prefix}/")
    for name in names:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            raise ValueError(f"Invalid layer name: {name}")
        feature = catalog[name]
        source = feature["source"]
        tip = source_tip(source)
        boundary = source_parent(feature)
        require_ancestor(boundary, tip)
        if git(ROOT, "rev-list", "--merges", f"{boundary}..{tip}"):
            raise ValueError(f"{name}: review the merge history and choose a linear feature range")
        branch = f"{prefix}/{name}"
        git(ROOT, "check-ref-format", "--branch", branch)
        if git(ROOT, "branch", "--list", branch, branch + "/*"):
            raise ValueError(f"Existing local ref blocks {branch}")
        step = dict(name=name, branch=branch, source=source, source_tip=tip, old_parent=boundary)
        run["steps"].append(step)
        print(f"{branch}: {source} {boundary[:10]}..{tip[:10]}")
        if name in ("rebases", "fork-readme"):
            check_common_range(name, boundary, tip, args.action)
        if source in checked_out and dirty(checked_out[source]):
            message = f"Uncommitted files in {checked_out[source]} ({source}); only commits can be replayed"
            if args.action == "start" and (not args.allow_untracked or dirty(checked_out[source], False)):
                raise ValueError(message)
            print(message, file=sys.stderr)
    return run


def replay(path: Path, run: TOMLDocument | dict) -> None:
    if run["status"] != "candidate":
        raise ValueError(f"Run is already {run['status']}")
    workspace = Path(run["workspace"])
    if not workspace.exists():
        if any("parent" in step for step in run["steps"]):
            raise ValueError(f"Candidate worktree missing: {workspace}; restore it before resuming")
        git(ROOT, "worktree", "add", "--detach", str(workspace), run["base"])
    if git(workspace, "rev-parse", "--path-format=absolute", "--git-common-dir") != git(
        ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"
    ):
        raise ValueError(f"Wrong repository at {workspace}")
    parent = run["base"]
    for step in tqdm(run["steps"], desc="Rebase features", dynamic_ncols=True, disable=None):
        branch = step["branch"]
        if "tip" in step:
            if commit(ROOT, f"refs/heads/{branch}") != step["tip"]:
                raise ValueError(f"Completed branch {branch} moved during composition")
            parent = step["tip"]
            continue
        if dirty(workspace):
            raise ValueError(f"Resolve pending changes in {workspace}, then resume")
        for marker in ("rebase-merge", "rebase-apply"):
            if Path(git(workspace, "rev-parse", "--path-format=absolute", "--git-path", marker)).exists():
                raise ValueError(f"Finish git rebase --continue in {workspace}, then resume")
        current = git(workspace, "branch", "--show-current")
        if "parent" not in step:
            if git(ROOT, "branch", "--list", branch):
                raise ValueError(f"Destination already exists: {branch}")
            step["parent"] = parent
            save(path, run)
        if not git(ROOT, "branch", "--list", branch):
            git(workspace, "switch", "-c", branch, step["source_tip"])
        elif current != branch:
            raise ValueError(f"Expected {branch} to be checked out in {workspace}")
        if commit(workspace, "HEAD") == step["source_tip"]:
            # User Git config may otherwise move unrelated branches pointing into this stack.
            git(workspace, "-c", "rebase.updateRefs=false", "rebase", "--no-autostash", "--no-fork-point",
                "--force-rebase", "--reapply-cherry-picks", "--empty=keep", "--onto", parent, step["old_parent"])
        tip = commit(workspace, "HEAD")
        require_ancestor(parent, tip)
        step["tip"] = tip
        save(path, run)
        parent = tip
    run["status"] = "assembled"
    save(path, run)
    print(f"Final branch: {run['steps'][-1]['branch']} at {parent}\nFirmware worktree: {workspace}")


def saved_promotion(directory: Path, expected: str | None) -> bool:
    # A crash after writing the tracked manifest can leave just this unstaged change.
    return (
        expected is not None
        and directory == ROOT
        and git(directory, "status", "--porcelain") == "M rebases/manifest.toml"
        and not git(directory, "diff", "--cached", "--name-only")
        and MANIFEST.read_text() == expected
    )


def snapshot(run: TOMLDocument, promotion: str | None = None) -> list[str]:
    parent = run["base"]
    tips = []
    checked_out = worktrees()
    for step in run["steps"]:
        branch = step["branch"]
        if branch in checked_out and dirty(checked_out[branch]) and not saved_promotion(checked_out[branch], promotion):
            raise ValueError(f"Uncommitted changes on {branch}")
        tip = commit(ROOT, f"refs/heads/{branch}")
        require_ancestor(parent, tip)
        tips.append(tip)
        parent = tip
    return tips


def tested(args: argparse.Namespace, run: TOMLDocument) -> None:
    if run["status"] not in ("assembled", "tested"):
        raise ValueError("Finish assembling the candidate first")
    tips = snapshot(run)
    if commit(ROOT, args.tested_commit) != tips[-1]:
        raise ValueError("Tested commit does not match the final branch")
    with args.binary.open("rb") as binary:
        digest = hashlib.file_digest(binary, "sha256").hexdigest()
    run["test"] = dict(tips=tips, board=args.board, binary_sha256=digest, serial_result=args.result)
    run["status"] = "tested"


def accept(run: TOMLDocument) -> None:
    if run["status"] != "tested":
        raise ValueError("Record passing device checks against the current candidate before accepting")
    # The manifest belongs to the tooling layer.
    tooling = run["steps"][0]["branch"]
    if git(ROOT, "branch", "--show-current") != tooling:
        raise ValueError(f"Run accept from a checkout of {tooling}")
    # Derive the exact promotion from the tested tree, never from uncommitted local edits.
    manifest = tomlkit.parse(git(ROOT, "show", "HEAD:rebases/manifest.toml") + "\n")
    parent = run["base"]
    for step, tip in zip(run["steps"], run["test"]["tips"], strict=True):
        feature = manifest["features"][step["name"]]
        previous = feature["source"], source_parent(feature)
        target = step["branch"], parent
        if previous != (step["source"], step["old_parent"]) or source_tip(step["source"]) != step["source_tip"]:
            raise ValueError(f"Source changed since planning: {step['name']}; review before promotion")
        feature.pop("parent_branch", None)
        feature["source"], feature["old_parent"] = target
        step["parent"], step["tip"] = parent, tip
        parent = tip
    if snapshot(run, tomlkit.dumps(manifest)) != run["test"]["tips"]:
        raise ValueError("Record passing device checks against the current candidate before accepting")
    save(MANIFEST, manifest)
    run["status"] = "accepted"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("plan", "start", "resume", "note", "tested", "accept"):
        command = commands.add_parser(name)
        command.add_argument("release", type=upstream_version, help="upstream version, e.g. 2.1.0")
        creating = name in ("plan", "start")
        command.add_argument("--revision", type=revision_number, required=not creating,
                             help="pin the next revision (default: next available, starting at 0)" if creating
                             else "exact revision of the existing run")
        if creating:
            command.add_argument("--base", help="upstream commit or ref (default: tag matching release)")
            command.add_argument("--allow-untracked", action="store_true",
                                 help="allow untracked source files after inspecting them (default: block start)")
        if name == "note":
            command.add_argument("feature", help="affected feature in this run")
            for field in ("trigger", "decision", "verification"):
                command.add_argument("--" + field, required=True)
        if name == "tested":
            command.add_argument("--tested-commit", required=True, help="commit used to build the tested firmware")
            command.add_argument("--board", required=True)
            command.add_argument("--binary", required=True, type=Path)
            command.add_argument("--result", required=True, help="passing serial checks on this exact binary")
    args = parser.parse_args()
    # Every linked checkout must see the same run and lock, including the newly replayed tool.
    common = Path(git(ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    lock = os.open(common, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.action in ("plan", "start"):
            revision = next_revision(common, args.release)
            if args.revision is not None and args.revision != revision:
                raise ValueError(f"Expected next revision {revision}; review the plan again")
            args.revision = revision
            print(f"Revision: {revision}")
        path = common / "rebase-stack" / args.release / f"{args.revision}.toml"
        if args.action in ("plan", "start"):
            args.base = args.base or f"refs/tags/{args.release}"
            run = plan(args, load(MANIFEST), common.parent)
            if args.action == "plan":
                return
            if path.exists() or Path(run["workspace"]).exists():
                raise ValueError("Run or worktree already exists; resume the run or choose another name")
            save(path, run)
            replay(path, run)
        else:
            run = load(path)
            if args.action == "resume":
                replay(path, run)
            elif args.action == "note":
                if args.feature not in {step["name"] for step in run["steps"]}:
                    raise ValueError(f"{args.feature} is not in this run")
                notes = list(run.get("decisions", []))
                notes.append(dict(feature=args.feature, trigger=args.trigger, decision=args.decision,
                                  verification=args.verification))
                run["decisions"] = notes
                save(path, run)
            elif args.action == "tested":
                tested(args, run)
                save(path, run)
            else:
                accept(run)
                save(path, run)
    finally:
        os.close(lock)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as error:
        sys.exit(str(error))
