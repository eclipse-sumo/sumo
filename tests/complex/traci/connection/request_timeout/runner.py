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

# @file    runner.py
# @author  Mark Colley
# @date    2026-12-12

from contextlib import contextmanager
import io
import os
import socket
import struct
import sys
import unittest
from unittest.mock import Mock, patch

if 'SUMO_HOME' in os.environ:
    sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
else:
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', '..', 'tools'))

import traci  # noqa
from traci import connection, constants as tc  # noqa


def orderReply(message=b''):
    status = struct.pack('!BBBi', 7 + len(message), tc.CMD_SETORDER, 0xff if message else 0, len(message))
    return struct.pack('!i', 4 + len(status) + len(message)) + status + message


class TimedPeer:
    """Simulate I/O latency and socket timeouts without sleeping."""

    def __init__(self, data=b'', sendTime=0.3, receiveTime=0.3, fragmentSize=2, initialTimeout=None):
        self.data = data
        self.sendTime = sendTime
        self.receiveTime = receiveTime
        self.fragmentSize = fragmentSize
        self.timeout = initialTimeout
        self.now = 0.0
        self.writeAttempts = []
        self.bytesRead = 0
        self.closed = False

    def setsockopt(self, *args):
        pass

    def connect(self, address):
        pass

    def gettimeout(self):
        return self.timeout

    def settimeout(self, timeout):
        self.timeout = timeout

    def _advance(self, delay):
        if self.timeout is not None and self.timeout < delay:
            self.now += self.timeout
            raise socket.timeout('simulated I/O timeout')
        self.now += delay

    def sendall(self, data):
        self.writeAttempts.append(data)
        self._advance(self.sendTime)

    def recv(self, size):
        self._advance(self.receiveTime)
        size = min(size, self.fragmentSize, len(self.data))
        fragment, self.data = self.data[:size], self.data[size:]
        self.bytesRead += size
        return fragment

    def close(self):
        self.closed = True


class RequestTimeoutTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(connection._connections.clear)
        self.addCleanup(traci.setConnectHook, None)

    @contextmanager
    def peer(self, peer):
        with patch.object(socket, 'socket', return_value=peer) as factory, \
                patch('time.monotonic', side_effect=lambda: peer.now):
            yield factory

    def test_default_and_disabled_timeout_allow_fragmented_reply(self):
        for enableFirst in (False, True):
            with self.subTest(enableFirst=enableFirst):
                peer = TimedPeer(orderReply())
                with self.peer(peer):
                    con = traci.connect(numRetries=0)
                    if enableFirst:
                        con.setRequestTimeout(1)
                        con.setRequestTimeout(None)
                    con.setOrder(4)
                self.assertGreater(peer.now, 1)
                self.assertEqual(peer.bytesRead, len(orderReply()))
                self.assertFalse(peer.closed)
                self.assertIsNone(peer.gettimeout())

    def test_one_budget_covers_write_header_and_reply_payload(self):
        peer = TimedPeer(orderReply())
        with self.peer(peer):
            con = traci.connect(numRetries=0, label='timed', requestTimeout=1)
            traci.switch('timed')
            with self.assertRaises(traci.TraCITimeoutError):
                con.setOrder(4)
            with self.assertRaises(traci.FatalTraCIError):
                con.setOrder(5)
        self.assertAlmostEqual(peer.now, 1)
        self.assertEqual(peer.bytesRead, 4)
        self.assertEqual(len(peer.writeAttempts), 1)
        self.assertTrue(peer.closed)
        self.assertFalse(traci.isLoaded())
        with self.assertRaises(traci.TraCIException):
            traci.getConnection('timed')
        with self.peer(TimedPeer()):
            self.assertIsNotNone(traci.connect(numRetries=0, label='timed'))

    def test_write_timeout_discards_socket(self):
        peer = TimedPeer(orderReply(), sendTime=2)
        with self.peer(peer):
            con = traci.connect(numRetries=0)
            con.setRequestTimeout(1)
            with self.assertRaises(traci.TraCITimeoutError):
                con.setOrder(4)
        self.assertAlmostEqual(peer.now, 1)
        self.assertEqual(peer.bytesRead, 0)
        self.assertTrue(peer.closed)

    def test_deadline_expiry_before_write_sends_nothing(self):
        peer = TimedPeer()
        with self.peer(peer):
            con = traci.connect(numRetries=0, requestTimeout=1)
            with patch('time.monotonic', side_effect=[0, 2]), self.assertRaises(traci.TraCITimeoutError):
                con.setOrder(4)
        self.assertEqual(peer.writeAttempts, [])
        self.assertTrue(peer.closed)

    def test_timeout_restored_after_reply_and_recoverable_error(self):
        peer = TimedPeer(orderReply() + orderReply(b'error'), receiveTime=0.01, initialTimeout=8)
        with self.peer(peer):
            con = traci.connect(numRetries=0, requestTimeout=1)
            con.setOrder(4)
            self.assertEqual(peer.gettimeout(), 8)
            with self.assertRaises(traci.TraCIException):
                con.setOrder(5)
        self.assertEqual(peer.gettimeout(), 8)
        self.assertFalse(peer.closed)

    def test_invalid_timeout_at_connect_or_setter(self):
        with self.peer(TimedPeer()) as factory:
            con = traci.connect(numRetries=0)
            for invalid in (0, -1, float('inf'), float('nan'), 2147484, 1e300):
                with self.subTest(invalid=invalid):
                    with self.assertRaises(ValueError):
                        traci.connect(numRetries=0, requestTimeout=invalid)
                    with self.assertRaises(ValueError):
                        con.setRequestTimeout(invalid)
        factory.assert_called_once()
        with patch('subprocess.Popen') as popen, self.assertRaises(ValueError):
            traci.start(['sumo'], requestTimeout=1e300)
        popen.assert_not_called()

    def test_connect_hook_timeout_is_not_retried(self):
        traci.setConnectHook(lambda con: con.setOrder(4))
        peer = TimedPeer(receiveTime=2)
        with self.peer(peer) as factory:
            with self.assertRaises(traci.TraCITimeoutError):
                traci.connect(numRetries=2, waitBetweenRetries=0, requestTimeout=1)
        factory.assert_called_once()
        self.assertTrue(peer.closed)

    def test_init_timeout_keeps_original_active_connection(self):
        with self.peer(TimedPeer()):
            original = traci.connect(numRetries=0, label='original')
            traci.switch('original')
        with self.peer(TimedPeer(receiveTime=2)):
            with self.assertRaises(traci.TraCITimeoutError):
                traci.init(numRetries=0, label='replacement', requestTimeout=1)
        self.assertIs(traci.getConnection(''), original)
        with self.assertRaises(traci.TraCIException):
            traci.getConnection('replacement')

    def test_start_reaps_owned_process_after_handshake_timeout(self):
        process = Mock()
        process.poll.return_value = None
        with self.peer(TimedPeer(receiveTime=2)), patch('subprocess.Popen', return_value=process) as popen:
            with self.assertRaises(traci.TraCITimeoutError):
                traci.start(['sumo'], port=8813, numRetries=0, requestTimeout=1)
        popen.assert_called_once()
        self.assertTrue(process.kill.called or process.terminate.called)
        process.wait.assert_called_once()
        self.assertFalse(traci.isLoaded())


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RequestTimeoutTest)
    output = io.StringIO()
    result = unittest.TextTestRunner(stream=output).run(suite)
    if not result.wasSuccessful():
        sys.stderr.write(output.getvalue())
        sys.exit(1)
    print('TraCI request timeout tests passed (%s tests).' % result.testsRun)
