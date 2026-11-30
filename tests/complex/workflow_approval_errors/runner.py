#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/ or later under the terms of the
# GNU General Public License, version 2 or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from urllib.error import HTTPError, URLError

script = Path(__file__).resolve().parents[3] / "tools/devel/approveWorkflowRuns.py"
argv = [str(script), "--repo", "example/sumo", "--token", "fake-token", "--whitelist", "example"]


def probe(label, error):
    with patch.object(sys, "argv", argv), patch("urllib.request.urlopen", side_effect=error):
        try:
            runpy.run_path(str(script), run_name="__main__")
        except URLError:
            print(label + " propagated")
        else:
            print(label + " deferred")


with HTTPError("https://example.invalid", 503, "unavailable", None, None) as unavailable:
    probe("HTTP 503", unavailable)
probe("URL 503", URLError("service returned HTTP 503"))
with HTTPError("https://example.invalid", 401, "unauthorized", None, None) as unauthorized:
    probe("HTTP 401", unauthorized)
probe("DNS failure", URLError("name resolution failed"))
