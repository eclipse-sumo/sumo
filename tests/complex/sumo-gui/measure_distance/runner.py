#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2001-2026 German Aerospace Center (DLR) and others.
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
# @date    2026-12-06

import ctypes
import os
import subprocess
import sys
import time

sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa
import traci  # noqa


class XWindowAttributes(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("width", ctypes.c_int),
        ("height", ctypes.c_int),
        ("border_width", ctypes.c_int),
        ("depth", ctypes.c_int),
        ("visual", ctypes.c_void_p),
        ("root", ctypes.c_ulong),
        ("c_class", ctypes.c_int),
        ("bit_gravity", ctypes.c_int),
        ("win_gravity", ctypes.c_int),
        ("backing_store", ctypes.c_int),
        ("backing_planes", ctypes.c_ulong),
        ("backing_pixel", ctypes.c_ulong),
        ("save_under", ctypes.c_int),
        ("colormap", ctypes.c_ulong),
        ("map_installed", ctypes.c_int),
        ("map_state", ctypes.c_int),
        ("all_event_masks", ctypes.c_long),
        ("your_event_mask", ctypes.c_long),
        ("do_not_propagate_mask", ctypes.c_long),
        ("override_redirect", ctypes.c_int),
        ("screen", ctypes.c_void_p),
    ]


class XButtonEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong),
        ("root", ctypes.c_ulong),
        ("subwindow", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("x_root", ctypes.c_int),
        ("y_root", ctypes.c_int),
        ("state", ctypes.c_uint),
        ("button", ctypes.c_uint),
        ("same_screen", ctypes.c_int),
    ]


class XMotionEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong),
        ("root", ctypes.c_ulong),
        ("subwindow", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("x_root", ctypes.c_int),
        ("y_root", ctypes.c_int),
        ("state", ctypes.c_uint),
        ("is_hint", ctypes.c_char),
        ("same_screen", ctypes.c_int),
    ]


class XKeyEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong),
        ("root", ctypes.c_ulong),
        ("subwindow", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("x_root", ctypes.c_int),
        ("y_root", ctypes.c_int),
        ("state", ctypes.c_uint),
        ("keycode", ctypes.c_uint),
        ("same_screen", ctypes.c_int),
    ]


class XEvent(ctypes.Union):
    _fields_ = [
        ("type", ctypes.c_int),
        ("xbutton", XButtonEvent),
        ("xmotion", XMotionEvent),
        ("xkey", XKeyEvent),
        ("pad", ctypes.c_long * 24),
    ]


ERROR_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
_IGNORE_X_ERROR = ERROR_HANDLER(lambda _dpy, _err: 0)

x11 = ctypes.CDLL("libX11.so.6")
x11.XSetErrorHandler.argtypes = [ERROR_HANDLER]
x11.XSetErrorHandler.restype = ctypes.c_void_p
x11.XSetErrorHandler(_IGNORE_X_ERROR)
x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x11.XDefaultRootWindow.restype = ctypes.c_ulong
x11.XQueryTree.argtypes = [
    ctypes.c_void_p,
    ctypes.c_ulong,
    ctypes.POINTER(ctypes.c_ulong),
    ctypes.POINTER(ctypes.c_ulong),
    ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
    ctypes.POINTER(ctypes.c_uint),
]
x11.XGetWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(XWindowAttributes)]
x11.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_char_p)]
x11.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.POINTER(XEvent)]
x11.XFlush.argtypes = [ctypes.c_void_p]
x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
x11.XKeysymToKeycode.restype = ctypes.c_uint
x11.XFree.argtypes = [ctypes.c_void_p]


def walk_tree(dpy, win, depth=0, out=None):
    if out is None:
        out = []
    attr = XWindowAttributes()
    if not x11.XGetWindowAttributes(dpy, win, ctypes.byref(attr)):
        return out
    name_p = ctypes.c_char_p()
    name = ""
    if x11.XFetchName(dpy, win, ctypes.byref(name_p)) and name_p.value:
        name = name_p.value.decode("utf-8", errors="replace")
        x11.XFree(name_p)
    root_ret = ctypes.c_ulong()
    parent_ret = ctypes.c_ulong()
    children_p = ctypes.POINTER(ctypes.c_ulong)()
    nchildren = ctypes.c_uint()
    children = []
    if x11.XQueryTree(
        dpy, win, ctypes.byref(root_ret), ctypes.byref(parent_ret), ctypes.byref(children_p), ctypes.byref(nchildren)
    ):
        for i in range(nchildren.value):
            children.append(children_p[i])
        if children_p:
            x11.XFree(children_p)
    out.append((depth, win, attr.x, attr.y, attr.width, attr.height, attr.map_state, len(children), name))
    for child in children:
        walk_tree(dpy, child, depth + 1, out)
    return out


def find_gui_widgets(dpy, root, title_token):
    for node in walk_tree(dpy, root):
        if node[6] == 2 and title_token in node[8]:
            sub = walk_tree(dpy, node[1])
            canvases = [n for n in sub if n[6] == 2 and n[4] > 300 and n[5] > 300 and n[7] == 0]
            nav_children = None
            for idx, n in enumerate(sub):
                if n[6] == 2 and n[5] < 50 and n[7] >= 9:
                    direct = []
                    for c in sub[idx + 1:]:
                        if c[0] <= n[0]:
                            break
                        if c[0] == n[0] + 1 and c[6] == 2:
                            direct.append(c)
                    if len(direct) >= 9 and any(c[4] >= 80 for c in direct) and max(c[2] for c in direct) >= 200:
                        nav_children = direct
            if canvases and nav_children:
                return canvases[-1][1], nav_children
    return None, None


def send_click(dpy, root, win, x, y):
    for ev_type, state in ((4, 0), (5, 0x100)):
        ev = XEvent()
        ev.xbutton.type = ev_type
        ev.xbutton.send_event = 1
        ev.xbutton.display = dpy
        ev.xbutton.window = win
        ev.xbutton.root = root
        ev.xbutton.time = int(time.time() * 1000) & 0xFFFFFFFF
        ev.xbutton.x = x
        ev.xbutton.y = y
        ev.xbutton.x_root = x
        ev.xbutton.y_root = y
        ev.xbutton.state = state
        ev.xbutton.button = 1
        ev.xbutton.same_screen = 1
        x11.XSendEvent(dpy, win, 0, 0, ctypes.byref(ev))
    x11.XFlush(dpy)


def send_motion(dpy, root, win, x, y):
    ev = XEvent()
    ev.xmotion.type = 6
    ev.xmotion.send_event = 1
    ev.xmotion.display = dpy
    ev.xmotion.window = win
    ev.xmotion.root = root
    ev.xmotion.time = int(time.time() * 1000) & 0xFFFFFFFF
    ev.xmotion.x = x
    ev.xmotion.y = y
    ev.xmotion.x_root = x
    ev.xmotion.y_root = y
    ev.xmotion.state = 0
    ev.xmotion.is_hint = b"\x00"
    ev.xmotion.same_screen = 1
    x11.XSendEvent(dpy, win, 0, 0, ctypes.byref(ev))
    x11.XFlush(dpy)


def send_escape(dpy, root, win):
    keycode = x11.XKeysymToKeycode(dpy, 0xFF1B)
    for ev_type in (2, 3):
        ev = XEvent()
        ev.xkey.type = ev_type
        ev.xkey.send_event = 1
        ev.xkey.display = dpy
        ev.xkey.window = win
        ev.xkey.root = root
        ev.xkey.time = int(time.time() * 1000) & 0xFFFFFFFF
        ev.xkey.keycode = keycode
        ev.xkey.same_screen = 1
        x11.XSendEvent(dpy, win, 0, 0, ctypes.byref(ev))
    x11.XFlush(dpy)


def capture(connection, filename):
    connection.gui.screenshot(traci.gui.DEFAULT_VIEW, filename)
    connection.simulationStep()
    with open(filename, "rb") as fp:
        return fp.read()[54:]


net = os.path.join(os.environ["SUMO_HOME"], "tests", "complex", "traci", "input_net.net.xml")
cfg_name = f"measure_{os.getpid()}.sumocfg"
with open(cfg_name, "w", encoding="utf-8") as cfg_fp:
    cfg_fp.write(f'<configuration><input><net-file value="{net}"/></input></configuration>\n')
port = sumolib.miscutils.getFreeSocketPort()
proc_env = os.environ.copy()
proc_env["HOME"] = os.getcwd()
cmd = [
    sumolib.checkBinary("sumo-gui"),
    "-c",
    cfg_name,
    "-S",
    "-Q",
    "--language",
    "en",
    "--window-size",
    "800,600",
    "--window-pos",
    "0,0",
    "--no-step-log",
    "--remote-port",
    str(port),
]
with subprocess.Popen(cmd, env=proc_env) as process:
    try:
        connection = traci.connect(port, proc=process)
    except traci.FatalTraCIError:
        process.terminate()
        raise
    dpy = x11.XOpenDisplay(None)
    try:
        connection.simulationStep()
        root = x11.XDefaultRootWindow(dpy)
        canvas_win = None
        nav_children = None
        for _ in range(100):
            canvas_win, nav_children = find_gui_widgets(dpy, root, cfg_name)
            if canvas_win is not None:
                break
            time.sleep(0.05)
            connection.simulationStep()
        if canvas_win is None or not nav_children:
            raise RuntimeError("Could not locate SUMO-GUI view widgets")

        before = capture(connection, "before.bmp")
        rightmost = max(nav_children, key=lambda c: c[2])
        has_measure_button = rightmost[4] > rightmost[5] + 10
        if has_measure_button:
            send_click(dpy, root, rightmost[1], 5, 5)
            connection.simulationStep()

        send_click(dpy, root, canvas_win, 100, 200)
        send_motion(dpy, root, canvas_win, 220, 260)
        connection.simulationStep()
        preview = capture(connection, "preview.bmp")

        send_click(dpy, root, canvas_win, 300, 200)
        connection.simulationStep()
        measured = capture(connection, "measured.bmp")

        send_motion(dpy, root, canvas_win, 150, 320)
        connection.simulationStep()
        moved = capture(connection, "moved.bmp")

        send_escape(dpy, root, canvas_win)
        connection.simulationStep()
        cleared = capture(connection, "cleared.bmp")
    finally:
        if dpy:
            x11.XCloseDisplay(dpy)
        connection.close()

print("Measure button:", has_measure_button)
print("Preview drawn:", preview != before)
print("Line drawn:", measured != before and measured != preview)
print("Line kept on move:", measured != before and measured == moved)
print("Cleared by Escape:", cleared == before)
