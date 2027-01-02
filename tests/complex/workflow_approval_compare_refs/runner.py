#!/usr/bin/env python3
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026 German Aerospace Center (DLR) and others.
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import io
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.append(str(Path(os.environ["SUMO_HOME"]) / "tools/devel"))
import approveWorkflowRuns  # noqa: E402

options = SimpleNamespace(repo="example/sumo", token="local-fixture")
pending = [{"id": 21}]
branches = (
    ("ordinary", "main", "contributor:topic/fix"),
    ("head fragment", "main", "contributor:topic/fix#42"),
    ("base fragment", "release#43", "contributor:topic/fix"),
    ("literal escape", "main", "contributor:topic/fix%23"),
    ("Unicode", "main", "contributor:topic/café"),
)

for label, base, head in branches:
    pr = {"base": {"ref": base}, "head": {"label": head, "sha": "current"}, "number": 14}
    with patch("urllib.request.urlopen", return_value=io.BytesIO(b'{"behind_by":0}')) as urlopen:
        assert approveWorkflowRuns.rebase(options, pr, pending) == pending
        urlopen.assert_called_once()
        req, = urlopen.call_args[0]
        assert req.method == "GET"
        print(label, ascii(req.selector))
