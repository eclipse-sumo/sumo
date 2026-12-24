#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2009-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

from collections import defaultdict
import os
from pathlib import Path
import subprocess
import sys
import warnings

import win32gui

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", category=SyntaxWarning, message="invalid escape sequence")
    from pywinauto import Application, timings

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools", "build_config"))
from templates import PATH_MAPPING, TOOLS  # noqa


def optionColumns(dialog):
    children = defaultdict(list)
    for window in dialog.descendants():
        if window.is_visible():
            children[win32gui.GetParent(window.handle)].append(window.handle)
    for columns in list(children.values()):
        if len(columns) in (2, 3):
            sizes = [len(children.get(column, ())) for column in columns]
            if min(sizes) >= 5 and max(sizes) - min(sizes) <= 1:
                return len(columns)
    raise AssertionError("Could not find the tool's option columns")


# Root-level tools follow the submenus in the generated Tools menu.
rootTools = [Path(tool).stem for tool in TOOLS if not PATH_MAPPING.get(os.path.dirname(tool), os.path.dirname(tool))]
for name in ("generateLandmarks", "randomTrips"):
    with subprocess.Popen([os.environ["NETEDIT_BINARY"], "--language", "en"]) as process:
        try:
            application = Application().connect(process=process.pid)
            main = application.window(title_re="(?i).*netedit.*")
            main.wait("ready", timeout=25)
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Key combinations may or may not work")
                menu = application.window(class_name="FXPopup", visible_only=True)
                for _ in range(3):
                    main.send_keystrokes("%t")
                    try:
                        menu.wait("ready", timeout=1)
                        break
                    except timings.TimeoutError:
                        pass
                menu.wait("ready")
                menu.send_keystrokes("{UP %s}{ENTER}" % (len(rootTools) - rootTools.index(name)))
            dialog = application.window(title=name)
            dialog.wait("ready")
            print("%s columns: %s" % (name, optionColumns(dialog)))
        finally:
            process.terminate()
