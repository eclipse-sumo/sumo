#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    runner.py
# @author  Mark Colley
# @date    2026-11-30

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


root = Path(__file__).resolve().parents[3]
with tempfile.TemporaryDirectory() as directory:
    workspace = Path(directory)
    snapshot = workspace / "snapshot"
    for path in ("tools/build_config/version.py", "tools/sumolib/version.py"):
        target = snapshot / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / path, target)
    (snapshot / "tools/sumolib/__init__.py").write_text("from . import version\n")
    (snapshot / "src").mkdir()
    (snapshot / "src/config.h.cmake").write_text('#define VERSION_STRING "2.3.4"\n')

    installed = workspace / "installed/sumolib"
    installed.mkdir(parents=True)
    (installed / "__init__.py").write_text("from . import version\n")
    (installed / "version.py").write_text(
        'def gitDescribe(**kwargs):\n    return "v9.9.9"\n'
        'def fromVersionHeader():\n    return "v9.9.9"\n')
    env = dict(os.environ, PYTHONPATH=str(installed.parent), PYTHONDONTWRITEBYTECODE="1")
    script = snapshot / "tools/build_config/version.py"

    def query(*args):
        return subprocess.check_output([sys.executable, *args], cwd=snapshot, env=env, text=True).strip()

    snapshot_version = query(str(script), "--pep440", "-")
    assert snapshot_version == "v2.3.4.post0", snapshot_version
    print("Source snapshot version", snapshot_version)

    import_query = ('import runpy, sumolib, sys; '
                    'print(runpy.run_path(sys.argv[1])["get_pep440_version"]())')
    preloaded_version = query("-c", import_query, str(script))
    assert preloaded_version == snapshot_version, preloaded_version
    print("Version with sumolib already loaded", preloaded_version)

    output = workspace / "compiled"
    output.mkdir()
    query(str(script), str(output))
    assert (output / "version.h").read_text() == '#define VERSION_STRING "v2.3.4-0000000000"\n'
    print("Generated C++ header uses the source snapshot")

    release_header = snapshot / "include/version.h"
    release_header.parent.mkdir()
    release_header.write_text('#define VERSION_STRING "v2_3_4"\n')
    release_version = query(str(script), "--pep440", "-")
    assert release_version == "2.3.4", release_version
    print("Release header version", release_version)
