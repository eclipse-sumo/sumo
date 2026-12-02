# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at the following URL:
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


SOURCE = Path(os.environ["SUMO_HOME"])
VERSION_SCRIPT = Path("tools/build_config/version.py")
ENV = dict(os.environ, PYTHONPATH="", PYTHONDONTWRITEBYTECODE="1")


def execute(cwd, *args):
    return subprocess.check_output(args, cwd=cwd, env=ENV, text=True).strip()


def git(cwd, *args):
    return execute(cwd, "git", "-c", "user.name=SUMO Test", "-c", "user.email=test@example.invalid",
                   "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", "-c", "core.autocrlf=false", *args)


def prepare_source(target):
    for path in (VERSION_SCRIPT, Path("tools/sumolib/version.py"), Path("src/config.h.cmake")):
        (target / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE / path, target / path)
    (target / "tools/sumolib/__init__.py").write_text("from . import version\n", encoding="ascii")


def query_version(source, argument):
    return execute(source, sys.executable, "-S", source / VERSION_SCRIPT, argument)


def version(source, destination):
    destination.mkdir(exist_ok=True)
    query_version(source, destination)
    return (destination / "version.h").read_text(encoding="ascii").strip()


def expected(source):
    revision = query_version(source, "-")
    return '#define VERSION_STRING "%s"' % revision


with TemporaryDirectory() as temp:
    root = Path(temp).resolve()
    source = root / "source"
    prepare_source(source)
    git(source, "init", "--quiet")
    git(source, "add", ".")
    git(source, "commit", "--quiet", "-m", "Test release")
    git(source, "tag", "-a", "v1_29_0", "-m", "Test release")
    regular = root / "build"
    first = version(source, regular)
    print("Regular checkout matches revision:", first == expected(source))

    index = source / ".git/index"
    before_tag = index.stat().st_mtime_ns
    git(source, "tag", "--delete", "v1_29_0")
    git(source, "tag", "-a", "v1_29_1", "-m", "New test release tag")
    tagged = version(source, regular)
    print("Regular checkout follows a tag change without an index update:",
          before_tag == index.stat().st_mtime_ns and tagged != first and tagged == expected(source))

    header = regular / "version.h"
    unchanged = header.stat().st_mtime_ns
    version(source, regular)
    print("Unchanged revision keeps header timestamp:", unchanged == header.stat().st_mtime_ns)

    worktree = root / "linked source"
    git(source, "worktree", "add", "--quiet", "--detach", worktree)
    destination = root / "linked build"
    first = version(worktree, destination)
    print("Linked worktree matches revision:", first == expected(worktree))
    (worktree / "added.txt").write_text("new revision\n", encoding="ascii")
    git(worktree, "add", "added.txt")
    git(worktree, "commit", "--quiet", "-m", "Advance linked worktree")
    second = version(worktree, destination)
    print("Linked worktree header follows a new commit:", second != first and second == expected(worktree))

    archive = root / "archive"
    prepare_source(archive)
    (archive / "include").mkdir()
    bundled = '#define VERSION_STRING "v1.29.0"'
    (archive / "include/version.h").write_text(bundled + "\n", encoding="ascii")
    print("Source archive uses bundled version:", version(archive, root / "archive build") == bundled)
