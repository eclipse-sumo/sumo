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

# @file    version.py
# @author  Michael Behrisch
# @author  Daniel Krajzewicz
# @author  Jakob Erdmann
# @date    2007

"""
This script rebuilds "<BUILD_DIR>/src/version.h", the file which
 lets the applications know the version of their build.
It does this by parsing the output of git describe where the function is
 implemented in sumolib.
The generated header is updated only when its version changes.
"""
from __future__ import absolute_import
from __future__ import print_function

import sys
from os.path import dirname, exists, join, abspath

sys.path.append(dirname(dirname(abspath(__file__))))
import sumolib  # noqa


SUMO_ROOT = abspath(join(dirname(__file__), '..', '..'))


def get_version(padZero=True):
    return sumolib.version.gitDescribe(gitDir=join(SUMO_ROOT, ".git"), padZero=padZero)


def get_pep440_version():
    v = get_version(padZero=False).replace("_", ".").replace("+", ".post")
    if v.endswith("-" + (10 * "0")):
        # this is a fake version number since we could only determine the last release number, see #14228
        return v[:-11] + ".post0"
    v = v[1:v.rfind("-")]
    vs = v.split(".")
    if len(vs) >= 4 and vs[-1] == "post0":
        return v[:-6]
    return v


def create_version_file(versionFile, revision):
    contents = '#define VERSION_STRING "%s"\n' % revision
    if exists(versionFile):
        with open(versionFile) as f:
            if f.read() == contents:
                return
    with open(versionFile, 'w') as f:
        f.write(contents)


def filter_pep440(input_name, output_name):
    if input_name == "-":
        sys.stdout.write(get_pep440_version())
        return
    with open(input_name) as inf:
        inp = inf.read()
    with open(output_name, "w") as outf:
        outf.write(inp.replace('0.0.0', get_pep440_version()))


def main():
    if len(sys.argv) > 2:
        if sys.argv[1] == "--pep440":
            filter_pep440(sys.argv[2], sys.argv[3 if len(sys.argv) > 3 else 2])
        return
    # determine output file
    if len(sys.argv) > 1:
        versionDir = sys.argv[1]
        if sys.argv[1] == "-":
            sys.stdout.write(get_version())
            return
    else:
        versionDir = join(SUMO_ROOT, "src")
    versionFile = join(versionDir, 'version.h')

    gitDir = join(SUMO_ROOT, ".git")
    try:
        if exists(gitDir):
            revision = get_version()
            # The fallback may identify only the last release. Preserve a known build revision.
            if "+" in revision or not exists(versionFile):
                create_version_file(versionFile, revision)
        elif not exists(versionFile):
            print('trying to generate version file %s from existing header' % versionFile)
            create_version_file(versionFile, sumolib.version.fromVersionHeader())
    except Exception as e:
        print("Error creating", versionFile, e)
        try:
            # try at least to create something
            create_version_file(versionFile, "UNKNOWN")
        except Exception as ee:
            print("Error creating", versionFile, ee)
            pass


if __name__ == "__main__":
    main()
