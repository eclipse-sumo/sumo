#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/ or later under the terms of the
# GNU General Public License, version 2 or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    runner.py

from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools/devel"))
import approveWorkflowRuns as approval  # noqa: E402


OPTIONS = SimpleNamespace(repo="example/sumo")
NEW = "2026-11-28T04:05:01Z"
BOUNDARY = "2026-11-28T04:05:00Z"
OLD = "2026-11-28T04:04:59Z"


def run(number, created):
    return {"id": number, "head_sha": "head", "created_at": created}


def listing(windows, limit=22):
    page_requests = []

    def request(options, path, params):
        assert len(page_requests) < limit, "Pagination repeated the same search window."
        assert options == OPTIONS
        assert path == "/repos/example/sumo/actions/runs"
        assert params["event"] == "pull_request" and params["status"] == "action_required"
        assert params["per_page"] == 100
        cutoff = params.get("created")
        page = params["page"]
        page_requests.append((cutoff, page))
        rows = windows[cutoff]
        first = (page - 1) * 100
        return {"workflow_runs": rows[first:first + 100]}

    return page_requests, patch.object(approval, "request", side_effect=request)


recent = [run(i, NEW) for i in range(998)] + [run(998, BOUNDARY), run(999, BOUNDARY)]
older = [run(i, BOUNDARY) for i in range(998, 1001)] + [run(1001, OLD)]
requests, mock_api = listing({None: recent, "<=" + BOUNDARY: older})
with mock_api:
    collected = approval.all_waiting_runs(OPTIONS)["head"]
assert [item["id"] for item in collected] == list(range(1002))
print("Collected %s distinct runs in %s requests." % (len(collected), len(requests)))

same_second = [run(i, BOUNDARY) for i in range(1000)]
requests, mock_api = listing({None: same_second, "<=" + BOUNDARY: same_second})
with mock_api:
    try:
        approval.all_waiting_runs(OPTIONS)
    except RuntimeError as error:
        print(error)
    else:
        raise AssertionError("Expected a failure when the date cursor cannot advance.")
