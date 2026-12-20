#!/usr/bin/env python3
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2017-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file   download_sumolibraries.py
# @author Michael Behrisch
# @date   2026-12-13

"""Download the assets of the latest DLR-TS/SUMOLibraries release via the GitHub REST API."""
import argparse
import json
import os
import sys
import urllib.request
import zipfile

API = "https://api.github.com/repos/DLR-TS/SUMOLibraries/releases"


def get(url, accept="application/vnd.github+json"):
    # only talk to the releases API of SUMOLibraries, never to URLs from elsewhere
    if url != API and not url.startswith(API + "/"):
        sys.exit("Unexpected URL %r" % url)
    return urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": accept}))


def default_dest():
    """Parent of the SUMO tree, unless the current directory is already outside of it."""
    root = os.path.abspath(os.environ.get("SUMO_HOME") or os.path.join(os.path.dirname(__file__), "..", ".."))
    cwd = os.getcwd()
    try:
        inside = os.path.commonpath([root, cwd]) == root
    except ValueError:  # different drives on Windows
        inside = False
    return os.path.dirname(root) if inside else cwd


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--prerelease", action="store_true", help="also consider prereleases")
parser.add_argument("--no-unzip", action="store_true", help="keep the downloaded zip files instead of extracting them")
parser.add_argument("-f", "--force", action="store_true", help="overwrite existing files and directories")
parser.add_argument("-d", "--dest", help="destination directory (default: parent of the SUMO tree "
                    "or the current directory if it is outside of it)")
parser.add_argument("tag", nargs="?", help="download this release tag instead of the latest one")
args = parser.parse_args()

dest = os.path.abspath(args.dest) if args.dest else default_dest()
os.makedirs(dest, exist_ok=True)

if args.tag:
    release = json.load(get(API + "/tags/" + args.tag))
elif args.prerelease:
    release = next(r for r in json.load(get(API)) if not r["draft"])
else:
    release = json.load(get(API + "/latest"))

print("Release", release["tag_name"], "->", dest)
for asset in release["assets"]:
    # only allow plain file names, so nothing gets written outside the destination directory
    name = os.path.basename(asset["name"])
    if name != asset["name"] or not name.endswith(".zip"):
        print("  expected zip but found", name)
        continue
    target = os.path.join(dest, name)
    if os.path.exists(target) and not args.force:  # NOSONAR: S6549 local check, no data is leaking
        print("  warning: %s exists, skipping (use --force to overwrite)" % target)
        continue
    size = asset["size"]
    done = 0
    with get(asset["url"], "application/octet-stream") as resp, open(target, "wb") as out:
        while chunk := resp.read(1 << 20):
            out.write(chunk)
            done += len(chunk)
            print("\r  downloading %s: %.1f / %.1f MB (%d%%)" % (name, done / 1e6, size / 1e6,
                                                                 100 * done // max(size, 1)), end="", flush=True)
    print()
    if args.no_unzip:
        continue
    with zipfile.ZipFile(target) as zf:
        root = zf.namelist()[0].split("/")[0]
        if os.path.lexists(os.path.join(dest, root)) and not args.force:
            zf.close()
            os.remove(target)
            sys.exit("Error: %s already exists in %s, aborting (use --force to overwrite)." % (root, dest))
        zf.extractall(dest)
    os.remove(target)
