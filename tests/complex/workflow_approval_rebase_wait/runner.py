#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools", "devel"))
import approveWorkflowRuns as approval  # noqa


def exercise(label, wait, head_at, runs_at):
    options = SimpleNamespace(repo="example/sumo", rebase_wait=wait, verbose=False)
    pr = {"number": 17, "head": {"sha": "old", "label": "author:branch"}, "base": {"ref": "main"}}
    clock = SimpleNamespace(elapsed=0)

    def request(options, path, method="GET", body=None):
        if path.endswith("/compare/main...author:branch") and method == "GET":
            return {"behind_by": 1}
        if path.endswith("/pulls/17/update-branch") and method == "PUT":
            assert body == {"expected_head_sha": "old", "update_method": "rebase"}
            return {}
        assert path.endswith("/pulls/17") and method == "GET"
        return {"head": {"sha": "new" if clock.elapsed >= head_at else "old"}}

    def waiting_runs(options, sha):
        assert sha == "new"
        return [{"id": 20 + i} for i, available in enumerate(runs_at) if clock.elapsed >= available]

    def sleep(seconds):
        clock.elapsed += seconds

    clock_api = SimpleNamespace(sleep=sleep, monotonic=lambda: clock.elapsed)
    with patch.multiple(approval, request=request, waiting_runs=waiting_runs, time=clock_api):
        runs = approval.rebase(options, pr, [{"id": 10}, {"id": 11}])
    print("%s: %ss, runs %s" % (label, clock.elapsed, [run["id"] for run in runs]))


exercise("immediate", 0, 0, (0, 0))
exercise("short wait", 3, 1, (1, 3))
exercise("shared deadline", 12, 10, (10, 14))
