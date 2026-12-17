#!/usr/bin/env python
"""Run the notebooks that `nbdev-test` skips by default.

Notebooks with `skip_exec: true` in their frontmatter download large or flaky
external data (Geofabrik, HDX, Ookla), so `nbdev-test` never runs them,
and its `--flags` option can't override that. This script copies each one next
to the original with the `skip_exec` line removed, runs `nbdev-test` on the
copies with the `no_test` and `slow` cells enabled, then deletes the copies.

Usage, from the repo root:

    python scripts/test_skipped_notebooks.py                 # all skipped notebooks
    python scripts/test_skipped_notebooks.py tutorial.datasets overview.usecase_ookla
    python scripts/test_skipped_notebooks.py --list          # show what would run

Downloads go wherever each notebook puts them, mostly under `notebooks/data`
and `~/.cache/geowrangler`; they are left in place.
"""

import argparse
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

NBS = Path(__file__).resolve().parent.parent / "notebooks"
# nbdev skips files starting with `_` or `.`, so the copies use a suffix instead.
COPY_SUFFIX = ".skipexec-copy.ipynb"
SKIP_RE = re.compile(r"^skip_exec:\s*true\s*$", re.MULTILINE)


def frontmatter(nb):
    "Source of the notebook's first cell if it is a frontmatter cell, else None."
    cells = nb.get("cells", [])
    if not cells:
        return None
    src = "".join(cells[0]["source"])
    return src if src.lstrip().startswith("---") else None


def skipped_notebooks():
    for path in sorted(NBS.glob("*.ipynb")):
        if path.name.endswith(COPY_SUFFIX):
            continue
        fm = frontmatter(json.loads(path.read_text()))
        if fm and SKIP_RE.search(fm):
            yield path


def copy_path(path):
    return path.with_name(path.stem + COPY_SUFFIX)


def make_copy(path):
    nb = json.loads(path.read_text())
    src = SKIP_RE.sub("", frontmatter(nb), count=1)
    nb["cells"][0]["source"] = src.splitlines(keepends=True)
    copy_path(path).write_text(json.dumps(nb, indent=1, ensure_ascii=False))


def exit_on_signal(signum, frame):
    "Turn SIGTERM/SIGHUP into SystemExit so the copies still get deleted."
    sys.exit(128 + signum)


def stop_group(proc):
    "Stop `proc` and the processes it started (SIGTERM, then SIGKILL after 10 s)."
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
            proc.wait(timeout=10)
            return
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            pass


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("names", nargs="*", help="notebook names (without .ipynb) to run; default: all skipped ones")
    p.add_argument("--list", action="store_true", help="list the skipped notebooks and exit")
    p.add_argument("--n-workers", type=int, default=1,
                   help="notebooks run in parallel (default 1: several share the same OSM downloads)")
    p.add_argument("--cell-timeout", type=int, default=5400,
                   help="seconds before a cell times out, so a stalled download can't hang the run (0: no limit)")
    args = p.parse_args()

    nbs = list(skipped_notebooks())
    if args.names:
        by_name = {nb.stem: nb for nb in nbs}
        unknown = [n for n in args.names if n not in by_name]
        if unknown:
            sys.exit(f"Not a skip_exec notebook: {', '.join(unknown)}. Skipped ones: {', '.join(by_name)}")
        nbs = [by_name[n] for n in args.names]
    if args.list or not nbs:
        print("\n".join(nb.stem for nb in nbs) or "No notebooks have skip_exec: true")
        return

    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, exit_on_signal)
    copies = [copy_path(nb) for nb in nbs]
    try:
        for nb in nbs:
            make_copy(nb)
        file_re = "^(" + "|".join(re.escape(c.name) for c in copies) + ")$"
        cmd = ["nbdev-test", "--use-ipython", "--cell-timeout", str(args.cell_timeout),
               "--cell-timing-min", "60", "--flags", "no_test slow",
               "--n-workers", str(args.n_workers), "--do-print", "--timing", "--file-re", file_re]
        print("Running:", " ".join(nb.stem for nb in nbs), flush=True)
        # Own process group, so the nbdev worker running a notebook can be
        # stopped along with nbdev-test if this script is interrupted.
        proc = subprocess.Popen(cmd, cwd=NBS, start_new_session=True)
        try:
            sys.exit(proc.wait())
        finally:
            if proc.poll() is None:
                stop_group(proc)
    finally:
        for c in copies:
            c.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
