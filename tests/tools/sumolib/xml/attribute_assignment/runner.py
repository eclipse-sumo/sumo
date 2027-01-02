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


from io import StringIO
import os
import sys
from xml.etree import ElementTree

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))

from sumolib import xml  # noqa

data = """<routes>
    <vehicle id="a" depart="0">
        <route edges="a b"/>
        <param key="source" value="input"/>
    </vehicle>
    <vehicle id="b" depart="1"/>
</routes>"""
a, b = xml.parse(StringIO(data), "vehicle", heterogeneous=False)
a.depart = "2"
a.color = "red"
a._temporary = True
first = next(xml.parse(StringIO('<stop lane="a_0" duration="5"/>'), "stop"))
second = next(xml.parse(StringIO('<stop lane="b_0" until="20"/>'), "stop"))
a.stop = first
assert a.stop == a["stop"] == [first]
a.stop = [first, second]
assert a.stop == a["stop"] == [first, second]
a.route = next(xml.parse(StringIO('<route edges="b a"/>'), "route"))
assert a.route[0].edges == "b a"
assert b.getAttributes() == [("id", "b"), ("depart", "1")]
assert not b.hasAttribute("color")
result = ElementTree.fromstring(a.toXML())
assert result.attrib == {"id": "a", "depart": "2", "color": "red"}
assert [child.tag for child in result] == ["param", "stop", "stop", "route"]
assert [stop.attrib["lane"] for stop in result.findall("stop")] == ["a_0", "b_0"]
try:
    a.stop = a.route
except ValueError:
    pass
else:
    raise AssertionError("child with a mismatched tag was accepted")
assert a.stop == [first, second]
a.stop = []
assert a.stop == a["stop"] == []
assert ElementTree.fromstring(a.toXML()).find("stop") is None
del a.color
del a.depart
del a._temporary
assert ElementTree.fromstring(a.toXML()).attrib == {"id": "a"}
assert b.getAttributes() == [("id", "b"), ("depart", "1")]
assert ElementTree.fromstring(b.toXML()).attrib == {"id": "b", "depart": "1"}
c, d = xml.parse(StringIO(data), "vehicle", heterogeneous=False)
del c.depart
assert ElementTree.fromstring(c.toXML()).attrib == {"id": "a"}
assert ElementTree.fromstring(d.toXML()).attrib == {"id": "b", "depart": "1"}
print("Compound object attributes and children serialize independently")
