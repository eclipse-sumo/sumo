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

"""Install a published SUMOLibraries dependency bundle."""

import argparse
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile


RELEASES = "https://api.github.com/repos/DLR-TS/SUMOLibraries/releases/"


def release_archive(tag):
    selector = "latest" if tag is None else "tags/" + quote(tag, safe="")
    request = Request(RELEASES + selector, headers={"Accept": "application/vnd.github+json"})
    with urlopen(request, timeout=60) as response:
        release = json.load(response)
    archives = [asset for asset in release["assets"]
                if re.fullmatch(r"SUMOLibraries-[A-Za-z0-9_.+-]+\.zip", asset["name"])]
    if len(archives) != 1:
        raise ValueError("Expected one SUMOLibraries ZIP for release '%s'" % release["tag_name"])
    return archives[0]


def download(archive, path):
    digest = hashlib.sha256()
    with urlopen(archive["browser_download_url"], timeout=60) as response, path.open("wb") as output:
        for block in iter(lambda: response.read(1024 * 1024), b""):
            output.write(block)
            digest.update(block)
    if path.stat().st_size != archive["size"]:
        raise ValueError("Downloaded size differs from the published archive size")
    if archive.get("digest") and archive["digest"] != "sha256:" + digest.hexdigest():
        raise ValueError("Downloaded archive does not match the published checksum")


def install(parent, tag):
    asset = release_archive(tag)
    package = Path(asset["name"]).stem
    installed = parent / package
    if installed.exists() or installed.is_symlink():
        raise FileExistsError("Library directory already exists: %s" % installed)
    parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(parent).free < asset["size"]:
        raise OSError("Not enough disk space to download %s" % asset["name"])
    print("Downloading %s" % asset["name"])
    with tempfile.TemporaryDirectory(dir=parent, prefix=".sumo-libraries-") as work:
        work = Path(work)
        zipped = work / asset["name"]
        download(asset, zipped)
        with ZipFile(zipped) as archive:
            files = archive.namelist()
            if (not files or not all(name.startswith(package + "/") for name in files)
                    or not any(not name.endswith("/") for name in files)):
                raise ValueError("Expected a '%s' directory inside the archive" % package)
            if shutil.disk_usage(parent).free < sum(member.file_size for member in archive.infolist()):
                raise OSError("Not enough disk space to unpack %s" % asset["name"])
            archive.extractall(work)
        (work / package).rename(installed)
    return installed


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=Path(__file__).resolve().parents[3],
                        help="parent directory for the libraries (default: next to the SUMO checkout)")
    parser.add_argument("--tag", help="release tag (default: latest published release)")
    options = parser.parse_args(args)
    try:
        installed = install(options.directory.resolve(), options.tag)
    except (OSError, HTTPException, ValueError, KeyError, BadZipFile) as error:
        parser.exit(1, "Error: %s\n" % error)
    print("SUMO_LIBRARIES=%s" % installed)


if __name__ == "__main__":
    main()
