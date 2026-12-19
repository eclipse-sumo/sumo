#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    buildWindowsSUMOWheel.py
# @author  Michael Behrisch
# @date    2024-03-07

import logging
import os
import sys
from glob import glob
from os.path import join, dirname

import status
import version


def main(wheelDir=None):
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    SUMO_HOME = os.environ.get("SUMO_HOME", dirname(dirname(dirname(os.path.abspath(__file__)))))
    command = [sys.executable, "-m", "build", "--wheel"]
    if wheelDir is not None:
        wheelDir = os.path.abspath(wheelDir)
        command += ["--outdir", wheelDir]
    wheels = []
    for package in ("eclipse-sumo", "sumo-data", "libsumo"):
        version.filter_pep440(join(SUMO_HOME, "build_config", "pyproject", package + ".toml"),
                              join(SUMO_HOME, "pyproject.toml"))
        result = status.log_subprocess(command, cwd=SUMO_HOME)
        if result != 0:
            raise RuntimeError("Could not build the %s wheel (exit status %s)" % (package, result))
        if wheelDir is not None:
            matches = glob(join(wheelDir, package.replace("-", "_") + "-*.whl"))
            if len(matches) != 1 or not os.path.isfile(matches[0]):
                raise RuntimeError("Expected one newly built %s wheel" % package)
            wheels.append(matches[0])
    return wheels


if __name__ == "__main__":
    main()
