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

from contextlib import redirect_stderr, redirect_stdout
import hashlib
from http.client import IncompleteRead
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools", "devel"))
import updateSUMOLibraries as updater  # noqa: E402


def archive_bytes(name):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr(name, "test dependency")
    return buffer.getvalue()


package = "SUMOLibraries-1.2.3"
data = archive_bytes(package + "/lib/example.dll")
asset = {
    "name": package + ".zip",
    "browser_download_url": "https://example.invalid/bundle.zip",
    "size": len(data),
    "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
}
requested = []


def fake_open(request, timeout):
    if isinstance(request, str):
        assert request == asset["browser_download_url"]
        requested.append(request)
        return BytesIO(data)
    requested.append(request.full_url)
    return BytesIO(json.dumps({"tag_name": "1.2.3", "assets": [asset]}).encode())


def check_failure(args, message):
    errors = StringIO()
    with redirect_stderr(errors):
        try:
            updater.main(args)
        except SystemExit as error:
            assert error.code == 1
        else:
            raise AssertionError("Expected command failure")
    assert message in errors.getvalue(), errors.getvalue()


with TemporaryDirectory() as temp, patch.object(updater, "urlopen", fake_open), redirect_stdout(StringIO()):
    directory = Path(temp) / "with spaces"
    with patch.object(updater.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
        check_failure([str(directory)], "Not enough disk space")
    assert requested == [updater.RELEASES + "latest"]
    requested.clear()
    updater.main([str(directory)])
    assert requested == [updater.RELEASES + "latest", asset["browser_download_url"]]
    installed = directory / package
    assert (installed / "lib/example.dll").read_text() == "test dependency"

    check_failure([str(directory)], "already exists")
    assert requested[-1] == updater.RELEASES + "latest"
    assert sorted(directory.iterdir()) == [installed]

    asset["digest"] = "sha256:" + "0" * 64
    other = directory / "pinned"
    check_failure([str(other), "--tag", "release/1.2.3"], "published checksum")
    assert requested[-2:] == [updater.RELEASES + "tags/release%2F1.2.3", asset["browser_download_url"]]
    assert not list(other.iterdir())

    asset["digest"] = "sha256:" + hashlib.sha256(data).hexdigest()
    with patch.object(updater.shutil, "disk_usage", side_effect=[SimpleNamespace(free=len(data)),
                                                               SimpleNamespace(free=0)]):
        check_failure([str(other)], "Not enough disk space to unpack")
    assert not list(other.iterdir())

    with patch.object(updater, "urlopen", side_effect=[fake_open(updater.Request(updater.RELEASES + "latest"), 60),
                                                    IncompleteRead(b"", len(data))]):
        check_failure([str(other)], "IncompleteRead")
    assert not list(other.iterdir())

    data = archive_bytes("unexpected/lib/example.dll")
    asset.update(size=len(data), digest=None)
    check_failure([str(other)], "directory inside the archive")
    assert not list(other.iterdir())

    asset["size"] += 1
    check_failure([str(other)], "published archive size")
    assert not list(other.iterdir())

print("SUMOLibraries download and installation checks passed.")
