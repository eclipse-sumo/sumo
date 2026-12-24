#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    relocate.py
# @author  Michael Behrisch
# @date    2026-02-07

import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
if sys.platform == "darwin":
    from delocate.delocating import filter_system_libs
    from delocate.libsana import tree_libs_from_directory
    from delocate.tools import get_install_names, set_install_name


def file_hash(path, chunk_size=8192):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def compare_directories(dir1, dir2):
    entries1 = list(sorted(os.listdir(dir1)))
    entries2 = list(sorted(os.listdir(dir2)))
    if entries1 != entries2:
        for t in zip(entries1 + ["-"], entries2 + ["-"]):
            print(t)
        return False
    for name in entries1:
        path1 = os.path.join(dir1, name)
        path2 = os.path.join(dir2, name)
        if (os.path.getsize(path1) != os.path.getsize(path2)
                or (sys.platform != "darwin" and file_hash(path1) != file_hash(path2))):
            print(path1, path2)
            return False
    return True


def auditwheel_sbom(wheel_dir):
    metadata_dir = os.path.basename(wheel_dir) + ".dist-info"
    return os.path.join(wheel_dir, metadata_dir, "sboms", "auditwheel.cdx.json")


def move_auditwheel_sboms(wheel_dirs, data_wheel):
    """Keep the dependency inventory with the shared Linux libraries."""
    from urllib.parse import quote

    sources = [report for report in map(auditwheel_sbom, wheel_dirs[1:]) if os.path.isfile(report)]
    if not sources:
        return

    with open(sources[0], encoding="utf-8") as source:
        sbom = json.load(source)
    component = sbom["metadata"]["component"]
    previous_ref = component["bom-ref"]
    wheel_name = os.path.basename(data_wheel)
    name, version = wheel_name.split("-", 2)[:2]
    name = name.replace("_", "-")
    new_ref = f"pkg:pypi/{name}@{version}?file_name={quote(wheel_name, safe='')}"

    for entry in [component] + sbom["components"]:
        if entry["bom-ref"] == previous_ref:
            entry.update(name=name, version=version, purl=new_ref)
            entry["bom-ref"] = new_ref
    for dependency in sbom["dependencies"]:
        if dependency["ref"] == previous_ref:
            dependency["ref"] = new_ref
        if "dependsOn" in dependency:
            dependency["dependsOn"] = [new_ref if ref == previous_ref else ref for ref in dependency["dependsOn"]]

    target_dir = os.path.dirname(auditwheel_sbom(wheel_dirs[0]))
    os.makedirs(target_dir, exist_ok=True)
    with open(os.path.join(target_dir, "auditwheel-relocated.cdx.json"), "w", encoding="utf-8") as target:
        json.dump(sbom, target, indent=2)
        target.write("\n")
    for source in sources:
        os.remove(source)


def relink_macos(binary, data_libs):
    # the wheel was not delocated, so point every non-system dependency to the shared sumo_data libs;
    # delocate's analysis resolves @rpath entries and symlinks to the real library files for us
    binary = os.path.realpath(binary)
    deps = tree_libs_from_directory(os.path.dirname(binary), lib_filt_func=lambda path: path == binary)
    for lib, dependers in deps.items():
        if binary in dependers and filter_system_libs(lib):
            name = os.path.basename(lib)
            if not os.path.exists(os.path.join(data_libs, name)):
                sys.exit("Missing shared lib %s for %s." % (name, binary))
            set_install_name(binary, dependers[binary], "@loader_path/../sumo_data/.libs/" + name,
                             ad_hoc_sign=False)


def fix_links_and_strip(binaries, lib_dir_prefix, up_levels=1):
    # up_levels is the number of directories between the binary and the site-packages
    # root (where the sumo_data package lives as a sibling), e.g. 1 for libsumo/_libsumo.so
    # but 2 for sumo/bin/<binary> and sumo/lib/<lib>.so
    if sys.platform == "darwin":
        # delocate already encodes the right number of "../" in the existing @loader_path
        # entry (relative to the binary's own location), so we only need to swap out the
        # ".dylibs" suffix, no need to adjust for up_levels here
        for bin in binaries:
            for lib in get_install_names(bin):
                if lib.startswith(("@loader_path/.dylibs", "@loader_path/../.dylibs")):
                    set_install_name(bin, lib, lib.replace(".dylibs", "../sumo_data/.libs"), ad_hoc_sign=False)
        lib_dir = os.path.join(lib_dir_prefix, ".dylibs")
        subprocess.check_call(["strip", "-S", "-x"] + binaries + glob.glob(lib_dir + "/*"))
        subprocess.check_call(["codesign", "--force", "--sign", "-"] + binaries + glob.glob(lib_dir + "/*"))
    else:
        up = "/".join([".."] * up_levels)
        for bin in binaries:
            subprocess.check_call(["patchelf", "--force-rpath", "--add-rpath",
                                   "$ORIGIN/" + up + "/sumo_data/.libs", bin])
        lib_dir = lib_dir_prefix + ".libs"
        subprocess.check_call(["strip", "--strip-unneeded"] + binaries + glob.glob(lib_dir + "/*"))
    return lib_dir


if __name__ == "__main__":
    root = sys.argv[1]
    # preparing sumo_data wheel
    sumo_data = glob.glob(root + "/sumo_data*.whl")[0]
    subprocess.check_call(["wheel", "unpack", "-d", root, sumo_data])
    pack_dirs = [os.path.join(root, "-".join(os.path.basename(sumo_data).split("-")[:2]))]
    data_libs = os.path.join(pack_dirs[0], "sumo_data", ".libs")
    if os.path.exists(data_libs):
        sys.exit("Data lib dir already exists.")

    # relocating eclipse_sumo wheel
    sumo = glob.glob(root + "/eclipse_sumo*.whl")[0]
    subprocess.check_call(["wheel", "unpack", "-d", root, sumo])
    sumo_dir = os.path.join(root, "-".join(os.path.basename(sumo).split("-")[:2]))
    pack_dirs.append(sumo_dir)
    binaries = glob.glob(sumo_dir + "/sumo/bin/*") + glob.glob(sumo_dir + "/sumo/lib/*")
    # binaries live two levels below the site-packages root (sumo/bin, sumo/lib),
    # while sumo_data is installed as a sibling of "sumo" itself
    sumo_libs = fix_links_and_strip(binaries,
                                    os.path.join(sumo_dir, "sumo" if sys.platform == "darwin" else "eclipse_sumo"),
                                    up_levels=2)
    os.rename(sumo_libs, data_libs)

    # relocating libsumo wheels
    for f in glob.glob(root + "/libsumo*.whl"):
        subprocess.check_call(["wheel", "unpack", "-d", f[:-4], f])
        libsumo_dir = os.path.join(f[:-4], "-".join(os.path.basename(f).split("-")[:2]))
        pack_dirs.append(libsumo_dir)
        libsumo_so = os.path.join(libsumo_dir, "libsumo", "_libsumo.so")
        if sys.platform == "darwin":
            relink_macos(libsumo_so, data_libs)
            subprocess.check_call(["strip", "-S", "-x", libsumo_so])
            subprocess.check_call(["codesign", "--force", "--sign", "-", libsumo_so])
            continue
        libsumo_libs = fix_links_and_strip([libsumo_so], os.path.join(libsumo_dir, "libsumo"))
        if compare_directories(data_libs, libsumo_libs):
            shutil.rmtree(libsumo_libs)
        else:
            sys.exit("Lib mismatch.")

    if sys.platform == "linux":
        move_auditwheel_sboms(pack_dirs, sumo_data)

    # packing resulting wheels
    dest_dir = os.path.join(root, "relocate")
    os.makedirs(dest_dir)
    for pd in pack_dirs:
        subprocess.check_call(["wheel", "pack", "-d", dest_dir, pd])
