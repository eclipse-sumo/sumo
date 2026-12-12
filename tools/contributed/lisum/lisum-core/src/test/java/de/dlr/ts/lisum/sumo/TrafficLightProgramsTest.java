/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2026 German Aerospace Center (DLR) and others.
// This program and the accompanying materials are made available under the
// terms of the Eclipse Public License 2.0 which is available at
// https://www.eclipse.org/legal/epl-2.0/
// This Source Code may also be made available under the following Secondary
// Licenses when the conditions for such availability set forth in the Eclipse
// Public License 2.0 are satisfied: GNU General Public License, version 2
// or later which is available at
// https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
// SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later
/****************************************************************************/
package de.dlr.ts.lisum.sumo;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertSame;

public class TrafficLightProgramsTest {
    @Rule
    public TemporaryFolder directory = new TemporaryFolder();

    @Test
    public void createsOneControlUnitForEachTrafficLight() throws Exception {
        File network = directory.newFile("signals.net.xml");
        String xml = "<net>"
                + "<tlLogic id=\"A\" programID=\"day\"><phase duration=\"20\" state=\"Gr\"/></tlLogic>"
                + "<tlLogic id=\"B\" programID=\"0\"><phase duration=\"10\" state=\"G\"/></tlLogic>"
                + "<tlLogic id=\"A\" programID=\"night\"><phase duration=\"30\" state=\"rG\"/></tlLogic>"
                + "</net>";
        Files.write(network.toPath(), xml.getBytes(StandardCharsets.UTF_8));

        SumoControlUnits units = new SumoControlUnits().load(network);
        assertEquals(2, units.getCount());
        assertSame(units.getControlUnit("A"), units.getControlUnit(0));
        assertSame(units.getControlUnit("B"), units.getControlUnit(1));
        assertEquals(2, units.getControlUnit("A").getSignalGroupsCount());
        assertEquals(1, units.getControlUnit("B").getSignalGroupsCount());
    }
}
