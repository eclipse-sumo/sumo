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
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
if sys.platform == "darwin":
    from delocate.delocating import _get_macos_min_version, filter_system_libs
    from delocate.libsana import get_dependencies
    from packaging.version import Version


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


def is_macho(path):
    # 64 bit little endian or universal binary
    with open(path, "rb") as f:
        return f.read(4) in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe")


def macos_dependencies(binary):
    # returns (real path of the library, install name) for all non-system dependencies;
    # delocate resolves @rpath entries and symlinks to the real library files for us
    result = []
    for lib, install_name in get_dependencies(binary):
        if lib is None:
            sys.exit("Cannot find %s needed by %s." % (install_name, binary))
        if filter_system_libs(lib):
            result.append((os.path.realpath(lib), install_name))
    return result


def relink_macos(binary, changes, lib_id=None):
    # a single install_name_tool and codesign call per file, signing after every change is very slow
    args = [] if lib_id is None else ["-id", lib_id]
    for old, new in changes:
        if old != new:
            args += ["-change", old, new]
    if args:
        subprocess.check_call(["install_name_tool"] + args + [binary])
    subprocess.check_call(["strip", "-S", "-x", binary])
    subprocess.check_call(["codesign", "--force", "--sign", "-", binary])


def bundle_macos(binaries, wheel_dir, pool):
    # Replaces "delocate-wheel": copies all non-system dependencies of the binaries to sumo_data/.libs
    # (relative to the wheel root, which is the layout after installation) and relinks everything.
    wheel_dir = os.path.realpath(wheel_dir)
    lib_dir = os.path.join(wheel_dir, "sumo_data", ".libs")
    os.makedirs(lib_dir)
    # maps the original location of every file to its location in the wheel
    targets = {os.path.realpath(b): os.path.realpath(b) for b in binaries}
    dependencies = {}
    pending = list(targets)
    while pending:
        found = list(pool.map(macos_dependencies, pending))
        dependencies.update(zip(pending, found))
        pending = []
        for lib, _ in (dep for deps in found for dep in deps):
            if lib not in targets:
                inside = lib.startswith(wheel_dir + os.sep)
                targets[lib] = lib if inside else os.path.join(lib_dir, os.path.basename(lib))
                pending.append(lib)
    if len(set(targets.values())) != len(targets):
        sys.exit("Different libs with the same name in %s." % sorted(targets))
    for source, target in targets.items():
        if source != target:
            shutil.copy(source, target)
            os.chmod(target, os.stat(target).st_mode | 0o200)  # homebrew libs are read-only

    def relink(source):
        target = targets[source]
        changes = []
        for lib, install_name in dependencies[source]:
            # relative references between files of the wheel stay valid
            if not (install_name.startswith("@") and targets[lib] == lib):
                new_name = "@loader_path/" + os.path.relpath(targets[lib], os.path.dirname(target))
                changes.append((install_name, new_name))
        relink_macos(target, changes, None if source == target else "@loader_path/" + os.path.basename(target))

    list(pool.map(relink, targets))
    print("Bundled %s libs for %s binaries." % (len(os.listdir(lib_dir)), len(binaries)))
    return lib_dir, list(targets.values())


def macos_platform_tag(files, wheel_name):
    # like delocate, ensure that all files fit the architecture and the deployment target of the wheel
    arch = wheel_name[:-len(".whl")].split("macosx_")[1].split("_", 2)[2]
    versions = []
    for f in files:
        found = [v for a, v in _get_macos_min_version(f) if a.lower() == arch]
        if not found:
            sys.exit("No %s code in %s." % (arch, f))
        versions.append((max(found), f))
    required, newest = max(versions)
    target = Version(os.environ.get("MACOSX_DEPLOYMENT_TARGET", str(required)))
    if required > target:
        sys.exit("%s needs macOS %s but the deployment target is %s." % (newest, required, target))
    return "macosx_%s_%s_%s" % (target.major, target.minor, arch)


def fix_links_and_strip(binaries, lib_dir_prefix, up_levels=1):
    # up_levels is the number of directories between the binary and the site-packages
    # root (where the sumo_data package lives as a sibling), e.g. 1 for libsumo/_libsumo.so
    # but 2 for sumo/bin/<binary> and sumo/lib/<lib>.so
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
    platform_tag = None
    if sys.platform == "darwin":
        # there are also jar files and scripts which must not be touched
        binaries = [b for b in binaries if is_macho(b)]
        with ThreadPoolExecutor() as pool:
            sumo_libs, bundled = bundle_macos(binaries, sumo_dir, pool)
        platform_tag = macos_platform_tag(bundled, os.path.basename(sumo))
    else:
        sumo_libs = fix_links_and_strip(binaries, os.path.join(sumo_dir, "eclipse_sumo"), up_levels=2)
    os.rename(sumo_libs, data_libs)
    if sys.platform == "darwin":
        os.rmdir(os.path.dirname(sumo_libs))

    # relocating libsumo wheels
    for f in glob.glob(root + "/libsumo*.whl"):
        subprocess.check_call(["wheel", "unpack", "-d", f[:-4], f])
        libsumo_dir = os.path.join(f[:-4], "-".join(os.path.basename(f).split("-")[:2]))
        pack_dirs.append(libsumo_dir)
        libsumo_so = os.path.join(libsumo_dir, "libsumo", "_libsumo.so")
        if sys.platform == "darwin":
            changes = []
            for lib, install_name in macos_dependencies(libsumo_so):
                name = os.path.basename(lib)
                if not os.path.exists(os.path.join(data_libs, name)):
                    sys.exit("Missing shared lib %s for %s." % (name, libsumo_so))
                changes.append((install_name, "@loader_path/../sumo_data/.libs/" + name))
            relink_macos(libsumo_so, changes)
            continue
        libsumo_libs = fix_links_and_strip([libsumo_so], os.path.join(libsumo_dir, "libsumo"))
        if compare_directories(data_libs, libsumo_libs):
            shutil.rmtree(libsumo_libs)
        else:
            sys.exit("Lib mismatch.")

    # packing resulting wheels
    dest_dir = os.path.join(root, "relocate")
    os.makedirs(dest_dir)
    for pd in pack_dirs:
        subprocess.check_call(["wheel", "pack", "-d", dest_dir, pd])
    if platform_tag:
        # the unrepaired wheel does not yet reflect the requirements of the libs
        packed = glob.glob(dest_dir + "/eclipse_sumo*.whl")[0]
        subprocess.check_call(["wheel", "tags", "--remove", "--platform-tag", platform_tag, packed])
