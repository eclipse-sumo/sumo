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

# @file    test_movesdb.py
# @author  Justin Stewart
# @date    2026-11-20

import os
import sys
import tempfile
import unittest
import warnings
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'tools'))
from emissions.moves import movesdb  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
ROWPERLINE = os.path.join(DATA, 'mini_rowperline.sql')
EXTENDED = os.path.join(DATA, 'mini_extended.sql')


class TestMovesDb(unittest.TestCase):

    def test_both_layouts_give_same_rows(self):
        # EPA changed the dump layout between releases; importers must not care.
        a, b = movesdb.open_dump(ROWPERLINE), movesdb.open_dump(EXTENDED)
        for table in ('emissionrate', 'fueltype'):
            ra, rb = list(a.rows(table)), list(b.rows(table))
            self.assertEqual(ra, rb)
            self.assertEqual(len(ra), 3)
            self.assertEqual(a.columns(table), b.columns(table))
        self.assertEqual(a.columns('emissionrate'), ['sourceBinID', 'polProcessID', 'opModeID', 'meanBaseRate'])
        first = next(a.rows('emissionrate'))
        # bigint source bin ids must stay exact ints (they are bit-packed keys)
        self.assertEqual(first['sourceBinID'], 1010100000000000001)
        self.assertIsInstance(first['opModeID'], int)
        self.assertIsInstance(first['meanBaseRate'], float)

    def test_quoted_strings_and_null(self):
        # Fuel names carry parentheses/escapes; NULL must be None, not 'NULL' or 0.
        rows = list(movesdb.open_dump(EXTENDED).rows('fueltype'))
        self.assertEqual(rows[1]['fuelTypeDesc'], 'Ethanol (E-85)')
        self.assertIsNone(rows[1]['fuelSulfurBase'])
        self.assertEqual(rows[2]['fuelTypeDesc'], "O'Brien\\fuel")
        self.assertAlmostEqual(rows[2]['fuelSulfurBase'], -0.0015)

    def test_zip_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = os.path.join(tmp, 'movesdb20990101.zip')
            with zipfile.ZipFile(z, 'w') as zf:
                zf.write(EXTENDED, 'movesdb20990101.sql')
            d = movesdb.open_dump(z)
            self.assertEqual(d.name, 'movesdb20990101')
            self.assertEqual(list(d.rows('fueltype')), list(movesdb.open_dump(EXTENDED).rows('fueltype')))
            d.close()

    def test_name_from_sql_path(self):
        self.assertEqual(movesdb.open_dump(EXTENDED).name, 'mini_extended')

    def test_unknown_table_raises_keyerror(self):
        d = movesdb.open_dump(EXTENDED)
        with self.assertRaises(KeyError):
            d.columns('nosuchtable')
        with self.assertRaises(KeyError):
            list(d.rows('nosuchtable'))

    def cut(self, text):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        path = os.path.join(d.name, 'cut.sql')
        with open(path, 'w') as f:
            f.write(text)
        return path

    def test_truncated_insert_is_an_error_not_lost_rows(self):
        # A download cut off inside an extended INSERT would otherwise silently drop all of that statement's rows,
        # and the importer would write rates from a partial table.
        with open(EXTENDED) as f:
            lines = f.read().splitlines(keepends=True)
        at = max(i for i, line in enumerate(lines) if line.startswith('INSERT INTO `emissionrate`'))
        path = self.cut(''.join(lines[:at + 1]))   # the first line of the two-line INSERT, no ';'
        with self.assertRaisesRegex(ValueError, 'truncated dump.*emissionrate'):
            movesdb.open_dump(path)
        # the same file inside a zip: the error comes through and leaves nothing behind
        z = os.path.join(os.path.dirname(path), 'movesdb20990101.zip')
        with zipfile.ZipFile(z, 'w') as zf:
            zf.write(path, 'movesdb20990101.sql')
        with self.assertRaisesRegex(ValueError, 'truncated dump'):
            movesdb.open_dump(z)

    def test_truncated_create_table_is_an_error(self):
        with self.assertRaisesRegex(ValueError, 'CREATE TABLE `emissionrate`'):
            movesdb.open_dump(self.cut('CREATE TABLE `emissionrate` (\n  `sourceBinID` bigint(20),\n'))

    def test_missing_trailer_warns_and_complete_dump_does_not(self):
        with open(EXTENDED) as f:
            text = f.read()
        self.assertTrue(movesdb.open_dump(EXTENDED).complete)
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            movesdb.open_dump(EXTENDED)
            self.assertEqual(w, [])
            d = movesdb.open_dump(self.cut(text.replace('-- Dump completed', '-- something else')))
        self.assertFalse(d.complete)
        self.assertEqual(len(w), 1)
        self.assertIn('Dump completed', str(w[0].message))
        self.assertEqual(len(list(d.rows('fueltype'))), 3)   # the rows are still readable: it is a warning


if __name__ == '__main__':
    unittest.main()
