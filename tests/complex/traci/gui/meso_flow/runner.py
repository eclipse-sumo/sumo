#!/usr/bin/env python
# -*- coding: utf-8 -*-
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

# @file    runner.py
# @author  Josh
# @date    2026-12-14

from __future__ import print_function
import os
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

REL_HOME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..")
SUMO_HOME = os.environ.get("SUMO_HOME", REL_HOME)
sys.path.append(os.path.join(SUMO_HOME, "tools"))
import sumolib  # noqa
import traci  # noqa


BAND_COLORS = {
    (19, 73, 151): "low",
    (46, 160, 67): "consistent",
    (173, 41, 83): "inflated",
}


def paeth(a, b, c):
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_center_bands(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    width = height = bit_depth = color_type = 0
    idat = bytearray()
    while pos < len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type = struct.unpack(">IIBB", chunk[:10])
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    assert bit_depth == 8 and color_type in (2, 6), (bit_depth, color_type)
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(bytes(idat))
    prev = bytearray(stride)
    colors = set()
    cx, cy = width // 2, height // 2
    idx = 0
    for y in range(height):
        ftype = raw[idx]
        idx += 1
        row = bytearray(raw[idx:idx + stride])
        idx += stride
        if ftype == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = prev[i]
                up_left = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + paeth(left, up, up_left)) & 0xFF
        if abs(y - cy) <= 4:
            for x in range(cx - 4, cx + 5):
                off = x * bpp
                rgb = (row[off], row[off + 1], row[off + 2])
                if rgb in BAND_COLORS:
                    colors.add(BAND_COLORS[rgb])
        prev = row
    return sorted(colors)


def classify_flow(flow):
    if flow < 150.0:
        return "low"
    if flow < 650.0:
        return "consistent"
    return "inflated"


TARGETS = [
    ("1si_seg0", 310.0, 491.75),
    ("1si_seg1", 430.0, 491.75),
    ("2o", 750.0, 498.35),
    ("3si", 508.25, 370.0),
]

for mode, settings in [("streetwise", "settings.xml"), ("segmentwise", "settings2.xml")]:
    traci.start([
        sumolib.checkBinary("sumo-gui"),
        "-S", "-Q",
        "-n", "input_net.net.xml",
        "-r", "input_routes.rou.xml",
        "-a", "input_additional.add.xml",
        "-g", settings,
        "--mesosim",
        "--meso-junction-control",
        "--meso-lane-queue",
        "--window-size", "400,400",
        "--delay", "0",
        "--no-step-log",
    ])
    try:
        traci.simulationStep(400)
        for label, x, y in TARGETS:
            filename = "%s_%s.png" % (mode, label)
            traci.gui.setZoom(traci.gui.DEFAULT_VIEW, 3000)
            traci.gui.setOffset(traci.gui.DEFAULT_VIEW, x, y)
            traci.gui.screenshot(traci.gui.DEFAULT_VIEW, filename, 128, 128)
            traci.simulationStep()
            bands = read_center_bands(filename)
            print(mode, label, ",".join(bands))
        traci.simulationStep(450)
    finally:
        traci.close()
    if mode == "streetwise":
        root = ET.parse("edgedata.xml").getroot()
        for edge in root.findall(".//edge"):
            eid = edge.get("id")
            if eid in ("1si", "2o"):
                ed_flow = float(edge.get("density")) * float(edge.get("speed")) * 3.6
                print("edgedata", eid, classify_flow(ed_flow))
