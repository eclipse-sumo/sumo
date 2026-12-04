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
package de.dlr.ts.lisum.simulation;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;

public class RouteFilesTest {
    @Rule
    public TemporaryFolder directory = new TemporaryFolder();

    private File write(String name, String xml) throws Exception {
        File file = directory.newFile(name);
        Files.write(file.toPath(), xml.getBytes(StandardCharsets.UTF_8));
        return file;
    }

    @Test
    public void loadsProjectWithMultipleRouteFiles() throws Exception {
        directory.newFolder("lisa");
        File project = write("project.xml", "<configuration><input><lisa>lisa</lisa></input></configuration>");
        File config = write("test.sumocfg", "<configuration><input><net-file value=\"net.xml\"/>"
                            + "<additional-files value=\"extra.xml\"/><route-files value=\"a.rou.xml,b.rou.xml\"/>"
                            + "</input></configuration>");
        write("net.xml", "<net/>");
        write("extra.xml", "<additional/>");
        write("a.rou.xml", "<routes><vType id=\"short\" length=\"3\"/></routes>");
        write("b.rou.xml", "<routes><vType id=\"long\" length=\"12\"/></routes>");

        LisumSimulation simulation = new LisumSimulation("sumo", 0, "localhost", 0);
        simulation.setSumoConfig(config.getAbsolutePath());
        PrintStream original = System.out;
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (PrintStream captured = new PrintStream(output, true, "UTF-8")) {
            System.setOut(captured);
            try {
                simulation.load(project);
            } finally {
                System.setOut(original);
            }
        }
        assertNotNull(simulation.getSumo());
        String messages = output.toString("UTF-8");
        assertFalse(messages, messages.contains("FileNotFoundException"));
    }
}
