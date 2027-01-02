#!/usr/bin/env python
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

# @file    dailyNetedit.py
# @author  Michael Behrisch
# @author  Jakob Erdmann
# @author  Laura Bieker
# @date    2008

"""
Does the nightly git pull on the windows server and the visual
studio build. The script is also used for the meso build.
Some paths especially for the names of the texttest output dirs are
hard coded into this script.
"""
from __future__ import absolute_import
from __future__ import print_function
import datetime
import os
import shutil
import sys

import status

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sumolib  # noqa

BINARIES = ("netedit",)


def runTests(options, env, gitrev, debugSuffix=""):
    prefix = env["FILEPREFIX"] + debugSuffix
    env["SUMO_BATCH_RESULT"] = os.path.join(options.rootDir, prefix + "batch_result")
    env["SUMO_REPORT"] = os.path.join(options.rootDir, prefix + "report")
    env["TEXTTEST_TMP"] = os.path.join(options.rootDir, prefix + "tmp")
    env["TEXTTEST_HOME"] = os.path.join(options.rootDir, options.testsDir)
    if not os.path.exists(env["SUMO_REPORT"]):
        os.makedirs(env["SUMO_REPORT"])
    status.killall((debugSuffix,), BINARIES)
    for name in BINARIES:
        binary = os.path.join(options.rootDir, options.binDir, name + debugSuffix + ".exe")
        if os.path.exists(binary):
            env[name.upper() + "_BINARY"] = binary
    ttBin = "texttest"
    today = datetime.date.today()
    # tasks = sorted(glob.glob(os.path.join(env["TEXTTEST_HOME"], "netedit", "testsuite.netedit.external.daily.*")))
    # taskID = os.path.basename(tasks[today.toordinal() % len(tasks)])[10:]
    taskID = "netedit.internal"
    cmd = [ttBin, "-b", prefix, "-a", taskID, "-name", "%sr%s" % (today.strftime("%d%b%y"), gitrev)]
    try:
        # Test failures can still produce a report for TextTest to collect.
        status.log_subprocess(cmd, env)
        result = status.log_subprocess([ttBin, "-b", env["FILEPREFIX"], "-coll"], env)
        if result != 0:
            status.printLog("Error: TextTest report collection failed with exit code %s." % result)
            return result
        shutil.copytree(env["SUMO_REPORT"], os.path.join(options.remoteDir, prefix + "report"), dirs_exist_ok=True)
        return 0
    finally:
        status.killall((debugSuffix,), BINARIES)


if __name__ == "__main__":
    optParser = sumolib.options.ArgumentParser()
    optParser.add_option("-r", "--root-dir", dest="rootDir",
                         default=r"D:\Sumo", help="root for git and log output")
    optParser.add_option("-s", "--suffix", default="", help="suffix to the fileprefix")
    optParser.add_option("-b", "--bin-dir", dest="binDir", default=r"git\bin",
                         help="directory containing the binaries, relative to the root dir")
    optParser.add_option("-t", "--tests-dir", dest="testsDir", default=r"git\tests",
                         help="directory containing the tests, relative to the root dir")
    optParser.add_option("-m", "--remote-dir", dest="remoteDir", default="S:\\daily",
                         help="directory to move the results to")
    options = optParser.parse_args()

    env = os.environ
    if "SUMO_HOME" not in env:
        env["SUMO_HOME"] = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    env["PYTHON"] = "python"
    env["SMTP_SERVER"] = "smtprelay.dlr.de"

    env["FILEPREFIX"] = "msvc" + options.suffix
    prefix = os.path.join(options.rootDir, env["FILEPREFIX"])
    gitrev = sumolib.version.gitDescribe()
    status.set_rotating_log(prefix + "NeteditTest.log")
    status.printLog("Running tests.")
    sys.exit(runTests(options, env, gitrev))
