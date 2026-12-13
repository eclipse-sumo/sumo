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
import io
import json
import re
import urllib.request
import zipfile

API = "https://api.github.com/repos/DLR-TS/SUMOLibraries/releases"


def get(url, accept="application/vnd.github+json"):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": accept}))


def find_bundle_release():
    """Find the newest published release with a full SUMOLibraries bundle."""
    url = API
    while url:
        with get(url) as response:
            releases = json.load(response)
            next_page = re.search(r'<([^>]+)>; rel="next"', response.headers.get("Link", ""))
        for release in releases:
            if not release["draft"] and any(
                    asset["name"].startswith("SUMOLibraries") and asset["name"].endswith(".zip")
                    for asset in release["assets"]):
                return release
        url = next_page.group(1) if next_page else None
    return None


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--prerelease", action="store_true", help="also consider prereleases")
parser.add_argument("tag", nargs="?", help="download this release tag instead of the latest one")
args = parser.parse_args()

if args.tag:
    release = json.load(get(API + "/tags/" + args.tag))
elif args.prerelease:
    release = find_bundle_release()
    if release is None:
        parser.error("no release contains a SUMOLibraries ZIP archive")
else:
    release = json.load(get(API + "/latest"))

print("Release", release["tag_name"])
for asset in release["assets"]:
    if asset["name"].endswith(".zip"):
        size = asset["size"]
        data = bytearray()
        with get(asset["url"], "application/octet-stream") as resp:
            while chunk := resp.read(1 << 20):
                data += chunk
                print("\r  downloading %s: %.1f / %.1f MB (%d%%)" % (asset["name"], len(data) / 1e6, size / 1e6,
                                                                     100 * len(data) // max(size, 1)), end="", flush=True)
        print()
        zipfile.ZipFile(io.BytesIO(data)).extractall()
    else:
        print("  expected zip but found", asset["name"])
