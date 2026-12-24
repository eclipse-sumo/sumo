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
# @author  Mark Colley
# @date    2026-12-14

import contextlib
import os
import socket
import struct
import subprocess
import sys
import threading
import time

if "SUMO_HOME" in os.environ:
    TOOLS = os.path.join(os.environ["SUMO_HOME"], "tools")
else:
    TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..", "tools")
sys.path.append(TOOLS)

import sumolib  # noqa


def connect_with_retry(port, proc, timeout=10.0):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("SUMO exited prematurely with code %s" % proc.returncode)
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=1.0)
        except OSError as exc:
            last_error = exc
            time.sleep(0.05)
    raise RuntimeError("Timed out connecting to SUMO on port %d: %s" % (port, last_error))


def check_server_single_client(sumo_binary, sumo_options, declared_len):
    port = sumolib.miscutils.getFreeSocketPort()
    cmd = [sumo_binary, "-c", "sumo.sumocfg", "--remote-port", str(port)] + sumo_options
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        sock = None
        try:
            sock = connect_with_retry(port, proc)
            sock.sendall(struct.pack("!i", declared_len) + b"A" * 64)
            _, stderr_bytes = proc.communicate(timeout=15)
        except BaseException:
            proc.kill()
            proc.communicate()
            raise
        finally:
            if sock is not None:
                sock.close()
    stderr = stderr_bytes.decode("utf-8", errors="replace")
    expected = "tcpip::Socket::receiveExact: invalid message length %d" % declared_len
    if proc.returncode == 0 or expected not in stderr:
        raise AssertionError(
            "Expected non-zero exit with %r for totalLen=%d, got rc=%s, stderr=%r"
            % (expected, declared_len, proc.returncode, stderr)
        )
    print("server single-client length %d: rejected" % declared_len)


def check_server_multi_client(sumo_binary, sumo_options, declared_len):
    port = sumolib.miscutils.getFreeSocketPort()
    cmd = [
        sumo_binary, "-c", "sumo.sumocfg", "--remote-port", str(port), "--num-clients", "2",
    ] + sumo_options
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        sockets = []
        try:
            for _ in range(2):
                sockets.append(connect_with_retry(port, proc))
            sockets[0].sendall(struct.pack("!i", declared_len) + b"A" * 64)
            _, stderr_bytes = proc.communicate(timeout=15)
        except BaseException:
            proc.kill()
            proc.communicate()
            raise
        finally:
            for sock in sockets:
                sock.close()
    stderr = stderr_bytes.decode("utf-8", errors="replace")
    expected = "tcpip::Socket::receiveExact: invalid message length %d" % declared_len
    if proc.returncode == 0 or expected not in stderr:
        raise AssertionError(
            "Expected non-zero exit with %r in multi-client handshake for totalLen=%d, got rc=%s, stderr=%r"
            % (expected, declared_len, proc.returncode, stderr)
        )
    print("server multi-client length %d: rejected" % declared_len)


def find_client_binary(sumo_binary):
    binary_dir, server_name = os.path.split(sumo_binary)
    client_name = "TraCITestClient"
    if server_name.endswith("D") or server_name.endswith("D.exe"):
        client_name += "D"
    return sumolib.checkBinary(client_name, bindir=binary_dir if binary_dir else None)


@contextlib.contextmanager
def mock_server(declared_len):
    """Accept one client, read its first message and answer with the given length."""
    done = threading.Event()
    server_errors = []

    def serve(listener):
        try:
            listener.settimeout(10.0)
            conn, _ = listener.accept()
            with conn:
                conn.settimeout(5.0)
                header = b""
                while len(header) < 4:
                    chunk = conn.recv(4 - len(header))
                    if not chunk:
                        break
                    header += chunk
                if len(header) == 4:
                    req_len = struct.unpack("!i", header)[0]
                    remaining = max(0, req_len - 4)
                    while remaining > 0:
                        chunk = conn.recv(remaining)
                        if not chunk:
                            break
                        remaining -= len(chunk)
                conn.sendall(struct.pack("!i", declared_len) + b"A" * 64)
                done.wait(timeout=15.0)
        except OSError as exc:
            server_errors.append(exc)

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        thread = threading.Thread(target=serve, args=(listener,), daemon=True)
        thread.start()
        try:
            yield listener.getsockname()[1]
        finally:
            done.set()
            thread.join(timeout=5.0)
    if server_errors:
        raise RuntimeError("Mock TraCI server failed: %s" % server_errors[0])


def check_client_invalid_length(client_binary, def_file, declared_len):
    with mock_server(declared_len) as port:
        cmd = [
            client_binary, "-def", def_file, "-p", str(port), "-h", "127.0.0.1", "-o", "testclient_out.txt",
        ]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            try:
                _, stderr_bytes = proc.communicate(timeout=15)
            except BaseException:
                proc.kill()
                proc.communicate()
                raise
    stderr = stderr_bytes.decode("utf-8", errors="replace")
    expected = "tcpip::Socket::receiveExact: invalid message length %d" % declared_len
    if proc.returncode == 0 or expected not in stderr:
        raise AssertionError(
            "Expected non-zero exit with %r from TraCITestClient for totalLen=%d, got rc=%s, stderr=%r"
            % (expected, declared_len, proc.returncode, stderr)
        )
    print("client TraCITestClient length %d: rejected" % declared_len)


# traci is the Python client and libtraci in the complex.libtraci variant. The client
# runs in its own process because libtraci holds the GIL while it waits for an answer.
TRACI_CLIENT = """
import sys
sys.path.append(sys.argv[2])
import traci
try:
    traci.init(port=int(sys.argv[1]), numRetries=0, host="127.0.0.1")
    print("accepted")
except traci.FatalTraCIError as exc:
    print("rejected" if "invalid message length" in str(exc).lower() else "FatalTraCIError: %s" % exc)
except Exception as exc:
    print("%s: %s" % (type(exc).__name__, exc))
"""


def check_traci_client_invalid_length(declared_len):
    with mock_server(declared_len) as port:
        cmd = [sys.executable, "-c", TRACI_CLIENT, str(port), TOOLS]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            try:
                stdout_bytes, stderr_bytes = proc.communicate(timeout=15)
            except BaseException:
                proc.kill()
                proc.communicate()
                raise
    sys.stderr.write(stderr_bytes.decode("utf-8", errors="replace"))
    lines = stdout_bytes.decode("utf-8", errors="replace").splitlines()
    print("client traci length %d: %s" % (declared_len, lines[-1] if lines else "no result"))


def main():
    sumo_options = [arg for arg in sys.argv[1:] if arg.startswith("--")]
    sumo_binary = sumolib.checkBinary("sumo")
    client_binary = find_client_binary(sumo_binary)

    for declared_len in (-1, 0, 1, 3, 4):
        check_server_single_client(sumo_binary, sumo_options, declared_len)

    check_server_multi_client(sumo_binary, sumo_options, 0)

    def_file = "empty.prog"
    with open(def_file, "wb"):
        pass
    for declared_len in (-1, 0, 3, 4):
        check_client_invalid_length(client_binary, def_file, declared_len)

    for declared_len in (-1, 0, 1, 3, 4):
        check_traci_client_invalid_length(declared_len)


if __name__ == "__main__":
    main()
