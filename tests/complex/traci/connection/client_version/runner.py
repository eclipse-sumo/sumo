#!/usr/bin/env python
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

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-03

import os
import sys
import warnings

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
from traci import constants, main as client  # noqa

cmd = [sumolib.checkBinary("sumo"), "-n", "input_net.net.xml", "--no-step-log",
       "--no-duration-log"] + sys.argv[1:]

with warnings.catch_warnings(record=True) as matching:
    warnings.simplefilter("always")
    version = client.start(cmd, label="matching")
try:
    assert client.getVersion() == version
    assert not matching, matching
    print("Matching protocol versions have no warning")

    constants.TRACI_VERSION = version[0] - 1
    with warnings.catch_warnings(record=True) as differing:
        warnings.simplefilter("always")
        actual = client.start(cmd, label="differing", doSwitch=False)
    try:
        assert actual == version
        assert client.getLabel() == "matching"
        assert len(differing) == 1, differing
        message = str(differing[0].message)
        assert str(constants.TRACI_VERSION) in message and str(version[0]) in message and version[1] in message
        assert differing[0].filename == __file__, differing[0].filename
        assert client.getClientVersion() == constants.TRACI_VERSION
        print("Differing protocol versions produce a warning at startup")
    finally:
        client.getConnection("differing").close()

    opened = []
    client.setConnectHook(opened.append)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", UserWarning)
            try:
                client.start(cmd, label="rejected")
            except UserWarning:
                pass
            else:
                client.getConnection("rejected").close()
                raise AssertionError("Expected the startup warning to raise")
    finally:
        client.setConnectHook(None)
    assert len(opened) == 1 and opened[0]._process.poll() is not None
    assert not client.connection.has("rejected")
    assert client.getLabel() == "matching"
    print("A raised startup warning cleans up the new connection and process")
finally:
    client.close()
