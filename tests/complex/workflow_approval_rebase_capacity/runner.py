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


def make_runs(start, names):
    return [{"id": start + index, "name": name, "html_url": "https://example.invalid/" + str(start + index)}
            for index, name in enumerate(names)]


def exercise(label, groups, changed_groups, active=36, dry_run=False, no_rebase=False):
    options = SimpleNamespace(repo="example/sumo", max_jobs=500, max_macos_jobs=50, threshold=0.8,
                              verbose=True, no_rebase=no_rebase, dry_run=dry_run, allowed={"contributor"})
    jobs = {("macos", "in_progress"): active, ("macos", "queued"): 0,
            ("other", "in_progress"): 0, ("other", "queued"): 0}
    pulls = [{"number": number, "user": {"login": "contributor"}, "created_at": "2026-12-01",
              "head": {"sha": str(number)}} for number in range(1, len(groups) + 1)]
    waiting = {str(number): make_runs(number * 100, group) for number, group in enumerate(groups, 1)}
    replacements = {number: make_runs(number * 100 + 50, group) for number, group in changed_groups.items()}

    def rebased_runs(_options, pull, original):
        return replacements.get(pull["number"], original)

    output = StringIO()
    with patch.object(approval, "parse_args", return_value=options), \
            patch.object(approval, "count_active_jobs", return_value=jobs), \
            patch.object(approval, "paginate", return_value=pulls), \
            patch.object(approval, "all_waiting_runs", return_value=waiting), \
            patch.object(approval, "rebase", side_effect=rebased_runs) as rebase, \
            patch.object(approval, "request", return_value={}) as fake_api, redirect_stdout(output):
        assert approval.main() == 0
    print(label)
    print("Rebase checks:", [call.args[1]["number"] for call in rebase.call_args_list])
    print("Approved runs:", [int(call.args[1].split("/")[-2]) for call in fake_api.call_args_list])
    for line in output.getvalue().splitlines():
        if "would rebase" in line or "would approve run" in line:
            print(line.strip())


oversized = [("macos",), ("macos-wheels",)]
fitting = [("macos",), ("macos",)]
exercise("Group exceeds budget before rebasing", oversized, {2: ("macos-wheels",)})
exercise("Group fits before and after rebasing", fitting, {2: ("macos",)})
exercise("Replacement group exceeds budget", fitting, {2: ("macos-wheels",)})
exercise("Oversized oldest group", [("macos-wheels",)], {1: ("macos-wheels",)}, active=37)
exercise("Dry run", oversized, {2: ("macos-wheels",)}, dry_run=True)
exercise("Rebasing disabled", fitting, {2: ("macos",)}, no_rebase=True)
