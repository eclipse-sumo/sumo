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

# @file    runner.py
# @author  Josh
# @date    2026-12-06

import os
import socket
import struct
import subprocess
import sys
import time


def find_sumo():
    exe = ".exe" if os.name == "nt" else ""
    env_bin = os.environ.get("SUMO_BINARY")
    if env_bin:
        return env_bin
    sumo_home = os.environ.get("SUMO_HOME")
    if sumo_home:
        cand = os.path.join(sumo_home, "bin", "sumo" + exe)
        if os.path.exists(cand):
            return cand
    return "sumo" + exe


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


SUMO_BINARY = find_sumo()


def frame(payload):
    return struct.pack("!i", 4 + len(payload)) + payload


def recv_exact(sock, length):
    buf = bytearray()
    while len(buf) < length:
        chunk = sock.recv(length - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


def recv_frame(sock):
    hdr = recv_exact(sock, 4)
    if hdr is None:
        return None
    total_len = struct.unpack("!i", hdr)[0]
    return recv_exact(sock, total_len - 4)


def start_sumo(extra_args=None):
    port = free_port()
    cmd = [SUMO_BINARY, "-c", "sumo.sumocfg", "--remote-port", str(port)]
    if extra_args:
        cmd.extend(extra_args)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return proc, port


def connect_client(port):
    for _ in range(50):
        try:
            sock = socket.create_connection(("127.0.0.1", port), timeout=2.0)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            return sock
        except OSError:
            time.sleep(0.05)
    raise RuntimeError("Could not connect to SUMO")


def finish_proc(proc, label):
    hung = False
    try:
        proc.wait(timeout=1.5)
    except subprocess.TimeoutExpired:
        hung = True
        proc.kill()
    out, err = proc.communicate()
    if out:
        sys.stdout.write(out.decode("utf-8", "replace"))
        sys.stdout.flush()
    if err:
        sys.stderr.write(err.decode("utf-8", "replace"))
        sys.stderr.flush()
    if hung:
        print("%s: server_hung" % label)
    else:
        print("%s: closed_cleanly rc=%s" % (label, proc.returncode))


def test_unread_trailing_bytes():
    proc, port = start_sumo()
    cli = connect_client(port)
    cli.sendall(frame(struct.pack("!BBi", 6, 0x00, 0)))
    cli.settimeout(1.0)
    got_err = False
    try:
        reply = recv_frame(cli)
        if reply is not None and b"Wrong position in requestMessage" in reply:
            got_err = True
        while cli.recv(4096):
            pass
    except socket.timeout:
        pass
    cli.close()
    print("unread_trailing_bytes: got_err=%s" % got_err)
    finish_proc(proc, "unread_trailing_bytes")


def test_truncated_command_followup():
    proc, port = start_sumo()
    cli = connect_client(port)
    cli.sendall(frame(struct.pack("!BB", 10, 0xFE)))
    cli.settimeout(1.0)
    reply = recv_frame(cli)
    got_err = reply is not None and b"Wrong position in requestMessage" in reply
    cli.settimeout(0.5)
    closed_by_server = False
    try:
        closed_by_server = cli.recv(1) == b""
    except socket.timeout:
        cli.sendall(frame(struct.pack("!BB", 2, 0x00)))
    cli.close()
    print("truncated_command_followup: got_err=%s closed_by_server=%s" % (got_err, closed_by_server))
    finish_proc(proc, "truncated_command_followup")


def test_pipelined_load_error_then_close():
    proc, port = start_sumo()
    cli = connect_client(port)
    bad_load = struct.pack("!BBBi", 7, 0x01, 0x09, 0)
    close_cmd = struct.pack("!BB", 2, 0x7F)
    cli.sendall(frame(bad_load + close_cmd))
    cli.settimeout(1.0)
    reply = b""
    try:
        reply = recv_frame(cli) or b""
        while cli.recv(4096):
            pass
    except (socket.timeout, OSError):
        pass
    cli.close()
    got_load_err = b"A load command needs a list of string arguments." in reply
    print("pipelined_load_error_then_close: got_load_err=%s" % got_load_err)
    finish_proc(proc, "pipelined_load_error_then_close")


def test_multiclient_malformed_close():
    proc, port = start_sumo(["--num-clients", "2"])
    cli1 = connect_client(port)
    cli2 = connect_client(port)
    cli1.sendall(frame(struct.pack("!BBi", 6, 0x03, 1)))
    cli2.sendall(frame(struct.pack("!BBi", 6, 0x03, 2)))
    recv_frame(cli1)
    recv_frame(cli2)
    cli1.sendall(frame(struct.pack("!BBi", 6, 0x00, 0)))
    cli1.settimeout(1.0)
    got_err = False
    try:
        reply = recv_frame(cli1)
        if reply is not None and b"Wrong position in requestMessage" in reply:
            got_err = True
        while cli1.recv(4096):
            pass
    except socket.timeout:
        pass
    cli1.close()
    cli2.close()
    print("multiclient_malformed_close: got_err=%s" % got_err)
    finish_proc(proc, "multiclient_malformed_close")


if __name__ == "__main__":
    test_unread_trailing_bytes()
    test_truncated_command_followup()
    test_pipelined_load_error_then_close()
    test_multiclient_malformed_close()
