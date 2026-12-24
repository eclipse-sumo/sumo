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
import struct
import subprocess
import sys


def file_hash(path, chunk_size=8192):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def check_elf_layout(path):
    if os.path.isdir(path):
        return []
    with open(path, "rb") as f:
        header = f.read(64)
        if len(header) < 52 or header[:4] != b"\x7fELF":
            return []
        ei_class, ei_data = header[4], header[5]
        if ei_data not in (1, 2):
            return []
        endian = "<" if ei_data == 1 else ">"
        if ei_class == 1:
            e_type, e_machine = struct.unpack(endian + "HH", header[16:20])
            e_phoff = struct.unpack(endian + "I", header[28:32])[0]
            e_phentsize, e_phnum = struct.unpack(endian + "HH", header[42:46])
            ph_fmt, ph_min = endian + "IIIIIIII", 32
        elif ei_class == 2:
            if len(header) < 64:
                return []
            e_type, e_machine = struct.unpack(endian + "HH", header[16:20])
            e_phoff = struct.unpack(endian + "Q", header[32:40])[0]
            e_phentsize, e_phnum = struct.unpack(endian + "HH", header[54:58])
            ph_fmt, ph_min = endian + "IIQQQQQQ", 56
        else:
            return []
        if e_phnum == 0 or e_phentsize < ph_min:
            return []
        f.seek(e_phoff)
        ph_table = f.read(e_phentsize * e_phnum)
    errors = []
    if e_type == 2:  # ET_EXEC
        errors.append("%s: non-PIE executable (ET_EXEC)" % path)
    loads = []
    for i in range(e_phnum):
        entry = ph_table[i * e_phentsize:i * e_phentsize + ph_min]
        if len(entry) < ph_min:
            break
        if ei_class == 1:
            p_type, _, p_vaddr, _, _, p_memsz, _, p_align = struct.unpack(ph_fmt, entry)
        else:
            p_type, _, _, p_vaddr, _, _, p_memsz, p_align = struct.unpack(ph_fmt, entry)
        if p_type == 1 and p_memsz > 0:  # PT_LOAD
            loads.append((p_vaddr, p_vaddr + p_memsz, p_align))
    if loads:
        aligns = [a for _, _, a in loads if a > 0]
        min_align = min(aligns) if aligns else 0x1000
        # aarch64 kernels may use 64 KiB pages; x86_64 always uses 4 KiB pages
        page_size = 0x10000 if (e_machine == 183 and min_align >= 0x10000) else 0x1000
        for i in range(len(loads)):
            s1 = loads[i][0] & ~(page_size - 1)
            e1 = (loads[i][1] + page_size - 1) & ~(page_size - 1)
            for j in range(i + 1, len(loads)):
                s2 = loads[j][0] & ~(page_size - 1)
                e2 = (loads[j][1] + page_size - 1) & ~(page_size - 1)
                if s1 < e2 and s2 < e1:
                    errors.append(
                        "%s: overlapping PT_LOAD segments [%#x, %#x) and [%#x, %#x) at page size %#x"
                        % (path, loads[i][0], loads[i][1], loads[j][0], loads[j][1], page_size)
                    )
    return errors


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


def relink_macos(binary, data_libs):
    from delocate.delocating import filter_system_libs
    from delocate.libsana import tree_libs_from_directory
    from delocate.tools import set_install_name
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
        from delocate.tools import get_install_names, set_install_name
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
        all_bins = binaries + glob.glob(lib_dir + "/*")
        subprocess.check_call(["strip", "--strip-unneeded"] + all_bins)
        errors = []
        for path in all_bins:
            errors.extend(check_elf_layout(path))
        if errors:
            sys.exit("\n".join(errors))
    return lib_dir


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--check-elf":
        errors = []
        for path in sys.argv[2:]:
            errors.extend(check_elf_layout(path))
        if errors:
            sys.exit("\n".join(errors))
        sys.exit(0)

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

    # packing resulting wheels
    dest_dir = os.path.join(root, "relocate")
    os.makedirs(dest_dir)
    for pd in pack_dirs:
        subprocess.check_call(["wheel", "pack", "-d", dest_dir, pd])
