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
# @date    2026-12-10

"""A person turning around at a dead end must stay inside the walkingarea"""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.join(os.environ['SUMO_HOME'], 'tools'))
import sumolib  # noqa
from sumolib.geomhelper import distancePointToPolygon, isWithin  # noqa

subprocess.check_call([sumolib.checkBinary('netconvert'), '-n', 'input_nodes.nod.xml', '-e', 'input_edges.edg.xml',
                       '--sidewalks.guess', '--walkingareas', '-o', 'walkingarea.net.xml', '--no-warnings'])
subprocess.check_call([sumolib.checkBinary('sumo'), '-n', 'walkingarea.net.xml', '-r', 'input_routes.rou.xml',
                       '--fcd-output', 'persons.xml', '--no-step-log', '--no-duration-log', '--no-warnings'])

net = sumolib.net.readNet('walkingarea.net.xml', withInternal=True)
numPoints = 0
for timestep in ET.parse('persons.xml').getroot():
    for person in timestep.findall('person'):
        edge = person.get('edge')
        if not edge.startswith(':'):
            continue
        shape = net.getEdge(edge).getLanes()[0].getShape()
        point = (float(person.get('x')), float(person.get('y')))
        numPoints += 1
        # points on the border are fine
        if not isWithin(point, shape) and distancePointToPolygon(point, shape) > 0.01:
            print("time=%s person at %s is outside of walkingarea %s" % (timestep.get('time'), point, edge))
print("checked %s person positions on walkingareas" % numPoints)
