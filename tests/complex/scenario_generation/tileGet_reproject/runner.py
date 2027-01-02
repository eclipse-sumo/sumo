#!/usr/bin/env python
# -*- coding: utf-8 -*-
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

from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

import tileGet  # noqa


tile_dir = Path("tiles with spaces")
tile_dir.mkdir()
tile_list = []
for i in range(600):
    source = tile_dir / ("%d.png" % i)
    source.touch()
    tile_list.append((i, 0, str(source)))


def run_gdal(args, stdout, env, cwd=None):
    if args[0] == "gdalbuildvrt":
        # Check the Windows process limit on every platform.
        assert len(subprocess.list2cmdline(args)) < 32767
        stage = Path(cwd)
        files = (stage / args[args.index("-input_file_list") + 1]).read_text().splitlines()
        assert len(files) == len(tile_list)
        assert all((stage / filename).is_file() for filename in files)
    (Path(cwd or ".") / args[-1]).touch()
    return 0


options = SimpleNamespace(output_dir=str(tile_dir), prefix="mosaic_" + "x" * 22, crop_margin=None,
                          background_factor=1.0, layer=0)
net = SimpleNamespace(_location={"projParameter": "EPSG:32633"}, getLocationOffset=lambda: (0, 0))
decals = StringIO()
with patch.object(tileGet.subprocess, "check_call", side_effect=run_gdal), \
        patch.object(tileGet, "_srcExtentInNetCRS", return_value=(0, 0, 2, 1)), \
        patch.object(tileGet, "getGeoTransform", return_value=((0, 1, 0, 1, 0, -1), 2, 1)):
    tileGet.reprojectTiles(options, tile_list, 10, net, decals)

assert list(tile_dir.iterdir()) == [tile_dir / (options.prefix + ".jpg")]
assert 'width="2" height="1"' in decals.getvalue()
print("Reprojected 600 tiles with a bounded command line.")
