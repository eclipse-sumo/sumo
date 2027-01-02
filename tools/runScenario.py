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

# @file    runScenario.py


from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote, unquote, urlsplit
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

import sumolib


def githubArchive(url):
    """Return a ZIP endpoint and the subdirectory requested within the repository."""
    parts = [unquote(part) for part in url.path.split("/") if part]
    tree = len(parts) >= 4 and parts[2] == "tree"
    if url.hostname != "github.com" or not (len(parts) == 2 or tree):
        return url.geturl(), PurePosixPath()
    owner, repo = parts[:2]
    archive = "https://api.github.com/repos/%s/%s/zipball" % (quote(owner, safe=""), quote(repo, safe=""))
    if not tree:
        return archive, PurePosixPath()
    return archive + "/" + quote(parts[3], safe=""), relativeArchivePath("/".join(parts[4:]))


def relativeArchivePath(name):
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or PureWindowsPath(name).drive or ".." in path.parts:
        raise ValueError("Invalid archive path '%s'." % name)
    return path


def workspace(parent):
    parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="sumo-scenario-", dir=str(parent.resolve())))


def unpack(archive, output):
    with ZipFile(archive) as source:
        for entry in source.infolist():
            relativeArchivePath(entry.filename)
        target = workspace(output)
        source.extractall(target)
        return target


def firstConfig(directory):
    return min((path for path in directory.rglob("*.sumocfg") if path.is_file()),
               key=lambda path: path.relative_to(directory).as_posix(), default=None)


def findScenario(source, output):
    url = urlsplit(source)
    if url.scheme in ("http", "https"):
        archiveURL, subdirectory = githubArchive(url)
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary) / "scenario.zip"
            with urlopen(archiveURL, timeout=60) as response, archive.open("wb") as target:
                shutil.copyfileobj(response, target)
            directory = unpack(archive, output)
        if subdirectory.parts:
            repository, = directory.iterdir()
            directory = repository.joinpath(*subdirectory.parts)
            if not directory.is_dir():
                raise ValueError("Repository subdirectory '%s' was not found." % subdirectory)
    else:
        path = Path(source).resolve()
        if path.is_file() and path.suffix.lower() == ".sumocfg":
            return path
        if path.is_dir():
            config = firstConfig(path)
            if config is not None:
                return config
            directory = path
            if any(path.glob("*.sumo")):
                directory = workspace(output)
                subprocess.run([sys.executable, str(Path(__file__).with_name("extractTest.py")),
                                "-a", "sumo", "-d", "-o", str(directory), str(path)], check=True)
        else:
            directory = unpack(path, output)

    config = firstConfig(directory)
    if config is None:
        raise ValueError("No .sumocfg file found in '%s'." % directory)
    return config


def main(args=None):
    parser = sumolib.options.ArgumentParser(description="Run the first SUMO configuration in a shared scenario.")
    parser.add_argument("source", help="configuration file, directory, ZIP archive, or URL")
    parser.add_argument("-o", "--output-directory", default=".",
                        help="parent directory for downloaded and extracted scenarios")
    parser.add_argument("--headless", action="store_true", help="run SUMO without the GUI")
    options = parser.parse_args(args)
    try:
        config = findScenario(options.source, Path(options.output_directory))
        binary = sumolib.checkBinary("sumo" if options.headless else "sumo-gui")
        if Path(binary).is_file():
            binary = str(Path(binary).resolve())
        command = [binary, "-c", str(config)]
        if not options.headless:
            command.append("--start")
        print("Scenario directory: %s" % config.parent, flush=True)
        return subprocess.call(command, cwd=str(config.parent))
    except (BadZipFile, OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
