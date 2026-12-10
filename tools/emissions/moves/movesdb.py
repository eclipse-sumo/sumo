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

# @file    movesdb.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Streaming reader for EPA MOVES default-database dumps (mysqldump .sql files,
optionally inside a single-file .zip). Handles both the row-per-INSERT layout
and extended multi-row INSERT statements. Dump contents are treated purely as
data; nothing in them is ever executed.

    d = open_dump("movesdb20260729.zip")
    d.columns("emissionrate"), d.rows("emissionrate")
"""
import os
import re
import shutil
import tempfile
import warnings
import zipfile

_CREATE = re.compile(rb'CREATE TABLE `([^`]+)` \(')
_INSERT = re.compile(rb'INSERT INTO `([^`]+)` VALUES')
_TRAILER = re.compile(rb'-- Dump completed')
_COLUMN = re.compile(rb'\s+`([^`]+)`')
_TOKEN = re.compile(r"'((?:[^'\\]|\\.|'')*)'|(NULL)|([^,()';\s]+)|([(),;])", re.S)
_ESCAPE = re.compile(r"\\(.)|''", re.S)
_ESCAPES = {'0': '\0', 'n': '\n', 'r': '\r', 't': '\t', 'b': '\b', 'Z': '\x1a'}


def _unescape(s):
    if '\\' not in s and "''" not in s:
        return s
    return _ESCAPE.sub(lambda m: "'" if m.group(0) == "''" else _ESCAPES.get(m.group(1), m.group(1)), s)


def _number(t):
    try:
        return int(t)
    except ValueError:
        return float(t)


def _parse_values(text, cols):
    """Yield one dict per (...) tuple in the text following VALUES."""
    row = None
    for m in _TOKEN.finditer(text):
        q, null, num, punct = m.groups()
        if punct is not None:
            if punct == '(':
                row = []
            elif punct == ')':
                if len(row) != len(cols):
                    raise ValueError("row has %d values, table has %d columns" % (len(row), len(cols)))
                yield dict(zip(cols, row))
                row = None
            continue
        if row is None:
            continue
        if q is not None:
            row.append(_unescape(q))
        elif null is not None:
            row.append(None)
        else:
            row.append(_number(num))


class Dump:
    def __init__(self, sql_path, name, tmpdir=None):
        self.name = name
        self._path = sql_path
        self._tmpdir = tmpdir
        self._columns = {}
        self._regions = {}  # table -> [(start, end)] byte ranges of INSERT statements
        self.complete = False   # whether mysqldump's closing "-- Dump completed" line was seen
        self._index()

    def _index(self):
        cols, inside, start, table = None, None, None, None
        with open(self._path, 'rb') as f:
            pos = 0
            for line in f:
                nxt = pos + len(line)
                if inside is not None:
                    m = _COLUMN.match(line)
                    if m:
                        cols.append(m.group(1).decode('utf-8', 'replace'))
                    else:
                        self._columns[inside] = cols
                        inside = None
                elif start is not None:
                    if line.rstrip().endswith(b';'):
                        self._regions[table].append((start, nxt))
                        start = None
                elif _TRAILER.match(line):
                    self.complete = True
                elif line.startswith(b'CREATE TABLE'):
                    m = _CREATE.match(line)
                    if m:
                        inside, cols = m.group(1).decode('utf-8', 'replace'), []
                elif line.startswith(b'INSERT INTO'):
                    m = _INSERT.match(line)
                    if m:
                        table = m.group(1).decode('utf-8', 'replace')
                        self._regions.setdefault(table, [])
                        if line.rstrip().endswith(b';'):
                            self._regions[table].append((pos, nxt))
                        else:
                            start = pos
                pos = nxt
        # a dump cut off inside a statement would silently lose that statement's rows
        if start is not None:
            raise ValueError("%s: truncated dump, the INSERT INTO `%s` that starts at byte %d never ends"
                             % (self._path, table, start))
        if inside is not None:
            raise ValueError("%s: truncated dump, the CREATE TABLE `%s` never ends" % (self._path, inside))
        if not self.complete:
            warnings.warn("%s has no mysqldump '-- Dump completed' trailer: the dump may be truncated or edited"
                          % self.name, stacklevel=3)

    def columns(self, table):
        return list(self._columns[table])

    def rows(self, table):
        cols = self._columns[table]
        with open(self._path, 'rb') as f:
            for start, end in self._regions.get(table, ()):
                f.seek(start)
                text = f.read(end - start).decode('utf-8', 'replace')
                yield from _parse_values(text[text.index(' VALUES') + 7:], cols)

    def close(self):
        if self._tmpdir:
            shutil.rmtree(self._tmpdir, ignore_errors=True)
            self._tmpdir = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def __del__(self):
        self.close()


def open_dump(path):
    """Open a bare .sql dump or a .zip holding exactly one .sql file."""
    if path.lower().endswith('.zip'):
        with zipfile.ZipFile(path) as zf:
            sqls = [n for n in zf.namelist() if n.lower().endswith('.sql')]
            if len(sqls) != 1:
                raise ValueError("%s: expected exactly one .sql member, found %d" % (path, len(sqls)))
            tmp = tempfile.mkdtemp(prefix='movesdb')
            try:
                out = os.path.join(tmp, 'dump.sql')
                with zf.open(sqls[0]) as src, open(out, 'wb') as dst:
                    shutil.copyfileobj(src, dst)
                return Dump(out, os.path.splitext(os.path.basename(sqls[0]))[0], tmp)
            except BaseException:
                shutil.rmtree(tmp, ignore_errors=True)
                raise
    return Dump(path, os.path.splitext(os.path.basename(path))[0])
