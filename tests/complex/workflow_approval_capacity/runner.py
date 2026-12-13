#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools/devel"))
import approveWorkflowRuns as approval  # noqa: E402


def planned_approvals(workflows, capacity, macos_capacity=10):
    options = SimpleNamespace(repo="example/sumo", max_jobs=capacity, max_macos_jobs=macos_capacity,
                              threshold=1, verbose=False, no_rebase=True, dry_run=True, allowed={"maintainer"})
    pulls = []
    waiting = {}
    for number, names in enumerate(workflows, 1):
        sha = str(number)
        pulls.append({"number": number, "user": {"login": "maintainer"}, "head": {"sha": sha}})
        waiting[sha] = [{"name": name, "html_url": "https://example.invalid/" + name} for name in names]
    counts = {(pool, status): 0 for pool in ("macos", "other") for status in ("queued", "in_progress")}
    output = StringIO()
    with patch.object(approval, "parse_args", return_value=options), \
            patch.object(approval, "count_active_jobs", return_value=counts), \
            patch.object(approval, "paginate", return_value=pulls), \
            patch.object(approval, "all_waiting_runs", return_value=waiting), \
            patch.object(approval, "request", side_effect=AssertionError("unexpected network request")), \
            redirect_stdout(output):
        assert approval.main() == 0
    return [line.split()[3] for line in output.getvalue().splitlines()]


linux = [("custom",), ("linux",)]
windows = [("custom",), ("windows",)]
print("Linux with three slots left:", planned_approvals(linux, 5))
print("Linux with four slots left:", planned_approvals(linux, 6))
print("Windows with five slots left:", planned_approvals(windows, 7))
print("Windows with six slots left:", planned_approvals(windows, 8))
print("Separate macOS budget:", planned_approvals([("macos-wheels", "linux"), ("windows",)], 10, 5))
print("Oversized oldest pull request:", planned_approvals([("windows",), ("linux",)], 3))

linux_wheels = [("custom",), ("linux-wheels",)]
windows_wheels = [("custom",), ("windows-wheels",)]
both_wheels = [("custom",), ("linux-wheels", "windows-wheels")]
print("Linux wheels with three slots left:", planned_approvals(linux_wheels, 5))
print("Linux wheels with four slots left:", planned_approvals(linux_wheels, 6))
print("Windows wheels with three slots left:", planned_approvals(windows_wheels, 5))
print("Windows wheels with four slots left:", planned_approvals(windows_wheels, 6))
print("Both wheel workflows with seven slots left:", planned_approvals(both_wheels, 9))
print("Both wheel workflows with eight slots left:", planned_approvals(both_wheels, 10))
