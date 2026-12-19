#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

"""Give the SQLite DLL in the Windows wheels a name distinct from CPython's."""

import subprocess
import sys
from pathlib import Path


def isolate_sqlite(bin_dir):
    sqlite = bin_dir / "sqlite3.dll"
    if not sqlite.is_file():
        return

    private_sqlite = bin_dir / "sumo-sqlite3.dll"
    delvewheel = [sys.executable, "-m", "delvewheel"]
    for binary in sorted(bin_dir.iterdir()):
        if binary == sqlite or not binary.is_file() or binary.suffix.lower() not in (".dll", ".exe", ".pyd"):
            continue
        # Only ask delvewheel to inspect binaries containing a possible import name.
        if b"sqlite3.dll\0" not in binary.read_bytes().lower():
            continue
        imports = subprocess.check_output([*delvewheel, "needed", binary], text=True).lower().splitlines()
        if sqlite.name in imports:
            subprocess.run(
                [*delvewheel, "replace-needed", binary, "-change", sqlite.name, private_sqlite.name], check=True
            )

    sqlite.replace(private_sqlite)


if __name__ == "__main__":
    isolate_sqlite(Path(sys.argv[1]))
