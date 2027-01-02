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

"""Verify the Java bindings packaged by the native build before Maven deployment."""

import argparse
from pathlib import Path
import re
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


MAVEN_NS = {"m": "http://maven.apache.org/POM/4.0.0"}
GROUP_ID = "org.eclipse.sumo"


def check_artifact(build_dir, name):
    pom_path = build_dir / "src" / name / "pom.xml"
    pom = ElementTree.parse(pom_path)
    version = pom.findtext("m:version", namespaces=MAVEN_NS)
    if not re.fullmatch(r"\d+\.\d+\.\d+(-SNAPSHOT)?", version or ""):
        raise ValueError("%s: unexpected Maven version %r" % (pom_path, version))

    jar_plugin = pom.find("m:build/m:plugins/m:plugin[m:artifactId='maven-jar-plugin']", MAVEN_NS)
    if jar_plugin is None:
        raise ValueError("%s: missing Maven JAR plugin" % pom_path)
    output_dir = jar_plugin.findtext("m:configuration/m:outputDirectory", namespaces=MAVEN_NS)
    if not output_dir:
        raise ValueError("%s: missing Maven JAR output directory" % pom_path)
    jar_path = pom_path.parent / output_dir / ("%s-%s.jar" % (name, version))
    with ZipFile(jar_path) as jar:
        broken_entry = jar.testzip()
        if broken_entry is not None:
            raise ValueError("%s: corrupt archive entry %s" % (jar_path, broken_entry))

        metadata = "META-INF/maven/%s/%s/pom.properties" % (GROUP_ID, name)
        properties = dict(line.split("=", 1) for line in jar.read(metadata).decode().splitlines()
                          if "=" in line and not line.startswith("#"))
        for key, expected in (("groupId", GROUP_ID), ("artifactId", name), ("version", version)):
            if properties.get(key) != expected:
                raise ValueError("%s: expected %s=%s, got %r" % (jar_path, key, expected, properties.get(key)))
        for class_name in ("Constants", "Simulation"):
            jar.getinfo("org/eclipse/sumo/%s/%s.class" % (name, class_name))
    print("Verified %s:%s:%s" % (GROUP_ID, name, version))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_dir", type=Path)
    args = parser.parse_args()
    try:
        for artifact in ("libsumo", "libtraci"):
            check_artifact(args.build_dir, artifact)
    except (BadZipFile, ElementTree.ParseError, KeyError, OSError, ValueError) as error:
        parser.error(str(error))
