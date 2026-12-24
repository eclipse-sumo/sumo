#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/ or later under the terms of the
# GNU General Public License, version 2 or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools/devel"))
import approveWorkflowRuns as approval  # noqa: E402


def check(label, errors, dry_run):
    options = SimpleNamespace(repo="example/sumo", max_jobs=7, max_macos_jobs=5,
                              threshold=1, verbose=True, no_rebase=True,
                              dry_run=dry_run, allowed={"maintainer"})
    pulls = [{"number": number, "user": {"login": "maintainer"}, "head": {"sha": str(number)},
              "created_at": "2026-11-01"} for number in (1, 2)]
    runs = [{"id": number, "name": "linux", "html_url": "https://example.invalid/runs/%s" % number}
            for number in (101, 102, 201, 202)]
    requested_runs = []

    def request(_options, path, method):
        assert method == "POST" and path.endswith("/approve")
        run_id = int(path.split("/")[-2])
        requested_runs.append(run_id)
        if run_id in errors:
            raise HTTPError(path, 503, "simulated approval failure", None, None)

    jobs = {(pool, status): 0 for pool in ("macos", "other") for status in ("in_progress", "queued")}
    output = StringIO()
    with patch.object(approval, "parse_args", return_value=options), \
            patch.object(approval, "count_active_jobs", return_value=jobs), \
            patch.object(approval, "paginate", return_value=pulls), \
            patch.object(approval, "all_waiting_runs", return_value={"1": runs[:2], "2": runs[2:]}), \
            patch.object(approval, "request", side_effect=request), \
            redirect_stdout(output), redirect_stderr(StringIO()):
        approval.main()
    print(label)
    print("Requested runs %s" % requested_runs)
    print("\n".join(output.getvalue().splitlines()[-2:]))


check("Both approvals succeeded", set(), False)
check("Both approvals failed", {101, 102}, False)
check("One approval failed", {102}, False)
check("Dry run", set(), True)
