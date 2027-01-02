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
# or later which is available at https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

import os
import sys
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.join(os.environ["SUMO_HOME"], "tools"))
os.environ.pop("LIBSUMO_AS_TRACI", None)
os.environ.pop("LIBTRACI_AS_TRACI", None)

import traci  # noqa
from traci import connection, main  # noqa
from traci.exceptions import FatalTraCIError, TraCIException  # noqa


def connect(label, start=False, doSwitch=True, process=None):
    options = dict(label=label, numRetries=0, doSwitch=doSwitch)
    if start:
        return traci.start(["sumo"], port=8813, **options)
    return traci.init(proc=process, **options)


def ready(label, start=False, doSwitch=True, process=None):
    with patch.object(connection.socket, "socket"), \
            patch.object(connection.Connection, "getVersion", return_value=(22, "test")):
        return connect(label, start, doSwitch, process)


def active_label():
    return traci.getConnection("").getLabel() if traci.isLoaded() else None


def close_mocked(label):
    with patch.object(connection.Connection, "_sendCmd"):
        traci.getConnection(label).close(wait=False)


def exercise(name, start=False, doSwitch=True):
    label = "retry"
    process = Mock()
    process.poll.return_value = None
    failedSocket = Mock()
    if start:
        failedSocket.sendall.side_effect = BrokenPipeError("version request could not be sent")
    else:
        failedSocket.recv.side_effect = ConnectionResetError("version reply reset")
    ready("default")
    ready("original")
    with patch.object(connection.socket, "socket", return_value=failedSocket), \
            patch.object(main.subprocess, "Popen", side_effect=[process, Mock()]):
        try:
            connect(label, start, doSwitch, process)
        except (FatalTraCIError, BrokenPipeError) as error:
            print(f"{name}: {error}")
        else:
            raise AssertionError("expected a failed version handshake")
        print(f"  active after failure: {active_label()}")
        print(f"  default still registered: {traci.getConnection('default').getLabel()}")
        print(f"  failed socket closed: {failedSocket.close.called}")
        print(f"  version writes: {failedSocket.sendall.call_count}")
        print(f"  terminated process: {process.terminate.called}")
        print(f"  waited for process: {process.wait.called}")
        try:
            ready(label, start, doSwitch, process)
        except TraCIException as error:
            print(f"  retry: {error}")
        else:
            print("  retry: connected")
        print(f"  active after retry: {active_label()}")
    close_mocked(label)
    close_mocked("original")
    close_mocked("default")


exercise("init")
exercise("start", start=True)
exercise("init without switching", doSwitch=False)
