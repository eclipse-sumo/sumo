#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2015-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    templates.py
# @author  Pablo Alvarez Lopez
# @date    Dec 2022

"""
This script rebuilds "src/netedit/templates.h" the files
representing the templates.
It does this by parsing the data from the sumo data dir.
"""

from __future__ import print_function
from __future__ import absolute_import

import sys
import os
import re
import subprocess
import io
from os.path import abspath, dirname, join, relpath
from xml.etree import ElementTree

# list of folders and tools
TOOLS = [

    # detector
    "detector/edgeDataFromFlow.py",
    "detector/flowFromEdgeData.py",
    "detector/mapDetectors.py",

    # district
    "district/filterDistricts.py",
    "district/gridDistricts.py",
    "district/stationDistricts.py",
    "district/tazRel2POI.py",

    # drt
    # "drt/darpSolvers.py",   NO CONFIG
    "drt/drtOrtools.py",
    # "drt/ortools_pdp.py",   NO CONFIG

    # emissions
    # "emissions/findMinDiffModel.py",    NO CONFIG
    # "emissions/nefz.py",                NO CONFIG

    # import
    "import/citybrain/citybrain_flow.py",
    "import/citybrain/citybrain_infostep.py",
    "import/citybrain/citybrain_road.py",
    "import/dxf/dxf2jupedsim.py",
    "import/gtfs/gtfs2fcd.py",
    # "import/gtfs/gtfs2osm.py",                                NO CONFIG
    "import/gtfs/gtfs2pt.py",
    "import/vissim/vissim_parseRoutes.py",
    "import/visum/visum_convertEdgeTypes.py",
    "import/visum/visum_convertXMLRoutes.py",

    # net
    "net/abstractRail.py",
    "net/createRoundaboutConnections.py",
    "net/net2geojson.py",
    "net/net2jpsgeometry.py",
    "net/net2kml.py",
    "net/net2poly.py",
    "net/netcheck.py",
    "net/netdiff.py",
    "net/netmatch.py",
    "net/network_statistics.py",
    # "net/odConnectionsCheck.py",            NO CONFIG
    # "net/prepareVISUM.py",                  NO CONFIG
    "net/reduceLanes.py",
    # "net/reprojectpolys.py",                NO CONFIG
    "net/split_at_stops.py",
    # "net/visum_mapDistricts.py",            NO CONFIG
    # "net/xmlconnections_mapEdges.py",       NO CONFIG
    # "net/xmledges_applyOffset.py",          NO CONFIG
    # "net/xmlnodes_applyOffset.py",          NO CONFIG
    "net/net2sel.py",
    "net/remap_renamed.py",
    "net/remap_attributes.py",
    "net/remap_network.py",
    "net/remap_additionals.py",
    "net/cut_net.py",
    "net/patchRailConflicts.py",
    "net/patchRailPriorities.py",

    # route
    "route/addStopDelay.py",
    "route/addStops2Routes.py",
    "route/addTAZ.py",
    "route/checkStopOrder.py",
    "route/implausibleRoutes.py",
    "route/route2OD.py",
    "route/route2poly.py",
    "route/route2sel.py",
    "route/routecheck.py",
    "route/routecompare.py",
    "route/routeStats.py",
    "route/scaleTimeLine.py",
    "route/sort_routes.py",
    "route/splitRandom.py",
    "route/splitRouteFiles.py",
    "route/tracegenerator.py",
    "route/tracemapper.py",
    # "route/vehicle2flow.py",                NO CONFIG
    "route/checkReversals.py",

    # output
    "output/aggregateBatteryOutput.py",
    "output/analyze_pedestrian_jam.py",
    "output/analyze_teleports.py",
    "output/attributeStats.py",
    "output/attributeDiff.py",
    "output/attributeCompare.py",
    "output/computeCoordination.py",
    "output/computePassengerCounts.py",
    "output/computeStoppingPlaceUsage.py",
    "output/countLaneChanges.py",
    "output/edgeDataDiff.py",
    # "output/edgeDataStatistics.py",                 NO CONFIG
    "output/fcdDiff.py",
    # "output/generateITetrisIntersectionMetrics.py", NO CONFIG
    # "output/generateITetrisNetworkMetrics.py",      NO CONFIG
    # "output/generateTLSE1Detectors.py",             NO CONFIG
    "output/generateTLSE2Detectors.py",
    # "output/generateTLSE3Detectors.py",             NO CONFIG
    # "output/netdumpdiff.py",                        NO CONFIG
    # "output/netdumpmean.py",                        NO CONFIG
    "output/parkingSearchTraffic.py",
    "output/scheduleStats.py",
    # "output/statisticsElements.py",                 NO CONFIG
    "output/stopOrder.py",
    # "output/tables.py",                             NO CONFIG
    # "output/timingStats.py",                        NO CONFIG
    "output/tripinfoByType.py",
    # "output/tripStatistics.py",                     NO CONFIG
    "output/vehLanes.py",
    "output/vehrouteCountValidation.py",
    "output/vehrouteDiff.py",
    "output/walkFactor.py",
    "output/instantOutDiff.py",
    "output/instantOutToEdgeCounts.py",
    "output/generateDetectors.py",

    # shapes
    "shapes/circlePolygon.py",
    # "shapes/CSV2polyconvertXML.py", NO CONFIG
    # "shapes/poi_alongRoads.py",     NO CONFIG
    # "shapes/poi_at_stops.py",       NO CONFIG
    # "shapes/poi_atTLS.py",          NO CONFIG

    # tls
    # "tls/buildTransitions.py",      NO CONFIG
    "tls/createTlsCsv.py",
    # "tls/tls_check.py",             NO CONFIG
    "tls/tls_csvSignalGroups.py",

    # trigger
    "trigger/sidings2poly.py",
    "trigger/calibrator2edgedata.py",
    "trigger/createOvertakingReroutes.py",

    # turn-defs
    # "turn-defs/collectinghandler.py",       NO CONFIG
    # "turn-defs/connections.py",             NO CONFIG
    # "turn-defs/generateTurnDefs.py",        NO CONFIG
    "turn-defs/generateTurnRatios.py",
    "turn-defs/turnCount2EdgeCount.py",
    # "turn-defs/turndefinitions.py",         NO CONFIG
    "turn-defs/turnFile2EdgeRelations.py",

    # visualization
    # "visualization/mpl_dump_onNet.py",              NO CONFIG
    # "visualization/mpl_dump_timeline.py",           NO CONFIG
    # "visualization/mpl_dump_twoAgainst.py",         NO CONFIG
    # "visualization/mpl_tripinfos_twoAgainst.py",    NO CONFIG
    "visualization/plot_csv_bars.py",
    "visualization/plot_csv_pie.py",
    "visualization/plot_csv_timeline.py",
    "visualization/plot_net_dump.py",
    "visualization/plot_net_selection.py",
    "visualization/plot_net_speeds.py",
    "visualization/plot_net_trafficLights.py",
    "visualization/plot_summary.py",
    "visualization/plotXMLAttributes.py",
    "visualization/plotStops.py",

    # xml
    # "xml/addSchema.py",         IGNORE
    # "xml/binary2plain.py",      NO CONFIG
    "xml/csv2xml.py",
    "xml/xml2csv.py",
    "xml/changeAttribute.py",
    "xml/filterElements.py",

    # other
    "countEdgeUsage.py",
    "createVehTypeDistribution.py",
    "edgesInDistricts.py",
    # "extractTest.py",                 NOT_SUITABLE
    "fcdReplay.py",
    "findAllRoutes.py",
    "generateBidiDistricts.py",
    "generateContinuousRerouters.py",
    "generateParkingAreaRerouters.py",
    "generateParkingAreas.py",
    "generateRailSignalConstraints.py",
    "generateRerouters.py",
    # "osmBuild.py",                    NOT_SUITABLE
    "osmGet.py",
    "plot_trajectories.py",
    "ptlines2flows.py",
    "randomTrips.py",
    "routeSampler.py",
    "runSeeds.py",
    "stateReplay.py",
    "tileGet.py",
    "tlsCoordinator.py",
    "tlsCycleAdaptation.py",


    "jtcrouter.py",
    "distributeChargingStations.py",
    "traceExporter.py",
    "createScreenshotSequence.py",
    "averageTripStatistics.py",
    "generateLandmarks.py",
    # "osmWebWizard.py",         NOT_WORKING
    "assign/duaIterateMix.py",
    "assign/duaIterate_analysis.py",
    "assign/duaIterate_reroutingAnalysis.py",
    "assign/one-shot.py",
    # "assign/cadytsIterate.py", NOT_WORKING (on windows to due classpath default)
    "assign/costFunctionChecker.py",
    "assign/duaIterate.py",
    "detector/aggregateFlows.py",
    "detector/filterFlows.py",
    "detector/flowFromRoutes.py",
    "detector/flowrouter.py",
    "detector/routeUsage.py",
    "detector/validate.py",
    "detector/plotFlows.py",
    "drt/drtOnline.py",
    "import/matsim/matsim_importPlans.py",
    "import/osm/osmTaxiStop.py",
    "import/vissim/convert_detectors2SUMO.py",
    "import/vissim/convert_vissimXML_flows_statRoutes.py",
    "import/vissim/tls_vissimXML2SUMOnet_update.py",
    "import/vissim/vissim2poly.py",
    "import/vissim/vissim_parseBusStops.py",
    "import/visum/visum_convertRoutes.py",
    "import/visum/visum_convertTurnPercentages.py",
    "import/visum/visum_parseZaehlstelle.py",
    "import/opendrive/signal_POIs_from_xodr.py",
    "output/generateMeanDataDefinitions.py",
    "output/edgeDepartDelay.py",
    "output/vehroute2amitranOD.py",
    "output/tripinfoByTAZ.py",
    "output/tripinfoDiff.py",
    "route/route_departOffset.py",
    "route/cutTrips.py",
    "route/driveways2poly.py",
    "route/addParkingAreaStops2Trips.py",
    "route/analyzePersonPlans.py",
    "route/addParkingAreaStops2Routes.py",
    "route/cutRoutes.py",
    "route/route2alts.py",
    "route/route_1htoDay.py",
    "route/geoTrip2POI.py",
    "visualization/macrOutput.py",
    "visualization/plotWKT.py",
    "xml/protobuf2xml.py",
    "xml/xml2protobuf.py",
    "district/aggregateAndSplitMatrices.py",
    "district/countConnectionsInDistricts.py",
    "district/districtMapper.py",
    "emissions/hbefa2sumo.py",
    "net/buildFullGraph.py",
    "net/generateStationEdges.py",
    "net/patchVClasses.py",
    "shapes/poly2edgedata.py",
    "tls/buildTransitions.py",
    "tls/tls_csv2SUMO.py",
    "trigger/csv2vss.py",
    "trigger/meandata2vss.py",
]


# Internal packages and tools that cannot run in the Netedit tools dialog.
EXCLUDED_DIRECTORIES = {
    "build_config", "contributed", "devel", "game", "jupedsim_grpc", "lib",
    "neteditTestFunctions", "purgatory", "simpla", "sumolib", "traci", "webWizard",
}
# Paths are embedded in C++ strings and launched through Netedit's shell command.
PORTABLE_TOOL_PATH = re.compile(r"[A-Za-z0-9_./ -]+\Z")
EXCLUDED_TOOLS = {
    "assign/cadytsIterate.py",
    "extractTest.py",
    "net/netduplicate.py",  # Template generation invokes netconvert.
    "osmBuild.py",
    "osmWebWizard.py",
    "xml/addSchema.py",
}


def discoverAdditionalTools(toolDir):
    toolDir = abspath(toolDir)
    candidates = []
    excluded = EXCLUDED_TOOLS.union(TOOLS)
    for directory, subdirs, filenames in os.walk(toolDir):
        if directory == toolDir:
            subdirs[:] = [name for name in subdirs if name not in EXCLUDED_DIRECTORIES]
        for filename in filenames:
            if not filename.endswith(".py") or filename.startswith("_"):
                continue
            path = join(directory, filename)
            tool = relpath(path, toolDir).replace(os.sep, "/")
            if tool in excluded or not PORTABLE_TOOL_PATH.match(tool) or os.path.islink(path):
                continue
            with open(path, "rb") as stream:
                source = stream.read()
            if b"ArgumentParser" in source or b"--save-template" in source:
                candidates.append(tool)
    return sorted(candidates)


PATH_MAPPING = {
    "import/dxf": "import",
    "import/osm": "import",
    "import/matsim": "import",
    "import/opendrive": "import",
}


def buildTemplateToolHeader(templateHeaderFile):
    print(u"""#pragma once
#include <string>
#include <vector>

struct TemplateTool {

    TemplateTool(const std::string name_, const std::string pythonPath_,
        const std::string subfolder_, const std::string templateStr_) :
        name(name_),
        pythonPath(pythonPath_),
        subfolder(subfolder_),
        templateStr(templateStr_) {
    }

    const std::string name;
    const std::string pythonPath;
    const std::string subfolder;
    const std::string templateStr;
};
""",
          file=templateHeaderFile)


def generateTemplate(app, appBin):
    """
    @brief generate template for the given app
    """
    print("Obtaining " + app + " template")
    env = dict(os.environ)
    # reproducible english output independent of the (possibly invalid) build environment
    env["LC_ALL"] = env["LANG"] = "C"
    # the *SAN_OPTIONS are only relevant for the clang build but should not hurt others
    env["LSAN_OPTIONS"] = "suppressions=%s/../../build_config/clang_memleak_suppressions.txt" % dirname(__file__)
    env["UBSAN_OPTIONS"] = "suppressions=%s/../../build_config/clang_ubsan_suppressions.txt" % dirname(__file__)
    # obtain template piping stdout using check_output
    try:
        template = subprocess.check_output([appBin, "--save-template", "stdout"], env=env, universal_newlines=True)
        # drop the timestamp so the output is reproducible and templates.h is only rewritten on real changes
        template = re.sub(r"generated on \S+ by", "generated by", template)
        template = template.replace('\n\n', ')xml~") +\nstd::string(R"xml~(\n')
    except subprocess.CalledProcessError as e:
        sys.exit("Error when generating template for " + app + ": '%s'" % e)
    # join variable and formatted template
    return u'\n\nconst std::string %sTemplate = std::string(R"xml~(%s)xml~");' % (app, template)


def _normalizeDiscoveredTemplate(template):
    root = ElementTree.fromstring(template)
    if root.tag != "configuration":
        return None
    cwd = os.getcwd()
    prefixes = (cwd + os.sep, cwd.replace(os.sep, "/") + "/")
    changed = False
    for option in root.iter():
        value = option.get("value")
        if value is not None:
            for prefix in prefixes:
                if value.startswith(prefix):
                    option.set("value", value[len(prefix):])
                    changed = True
                    break
    return ElementTree.tostring(root, encoding="utf-8").decode("utf-8") if changed else template


def _collectOutput(procs, toolPaths, failed, verbose, testFailure, skipFailed):
    result = u""
    for p, toolPath in zip(procs, toolPaths):
        toolName = os.path.basename(toolPath)[:-3]
        try:
            if skipFailed and hasattr(subprocess, "TimeoutExpired"):
                stdout, stderr = p.communicate(timeout=20)
            else:
                stdout, stderr = p.communicate()
        except subprocess.TimeoutExpired:
            p.kill()
            stdout, stderr = p.communicate()
        valid = not p.returncode and stdout.startswith("<")
        template = ""
        if valid and skipFailed:
            try:
                template = _normalizeDiscoveredTemplate(stdout)
                valid = template is not None
            except ElementTree.ParseError:
                valid = False
        elif valid:
            # replace all current directory values (src/netedit)
            template = re.sub("(?<=value)(.*)(?=netedit)", "", stdout).replace('netedit', '="')
        if not valid:
            failed.append(toolPath if testFailure else toolName)
            if verbose:
                print("Cannot generate tool template for %s: '%s'." % (toolName, stderr), file=sys.stderr)
            if skipFailed:
                continue
        d = os.path.dirname(toolPath)
        delimiter = "xml~"
        suffix = 0
        while ')%s"' % delimiter in template:
            delimiter = "xml~%s" % suffix
            suffix += 1
        result += '\nTemplateTool("%s", "tools/%s", "%s", R"%s(%s)%s"),\n' % (
            toolName, toolPath, PATH_MAPPING.get(d, d), delimiter, template, delimiter)
    return result


def generateToolTemplates(toolDir, toolPaths, verbose, testFailure=False, skipFailed=False):
    """
    @brief generate tool template
    """
    print("Obtaining tool templates.")
    procs = []
    result = u""
    failed = []
    paths = []
    env = dict(os.environ)
    env["LC_ALL"] = env["LANG"] = "C"
    if "SUMO_HOME" not in env:
        env["SUMO_HOME"] = join(dirname(__file__), '..', '..')
    for toolPath in toolPaths:
        toolName = os.path.basename(toolPath)[:-3]
        if verbose:
            print("Obtaining '" + toolName + "' tool template.")
        procs.append(subprocess.Popen([sys.executable, join(toolDir, toolPath), "--save-template", "stdout"], env=env,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True))
        paths.append(toolPath)
        if len(procs) == 32:
            result += _collectOutput(procs, paths, failed, verbose, testFailure, skipFailed)
            procs = []
            paths = []
    result += _collectOutput(procs, paths, failed, verbose, testFailure, skipFailed)
    if testFailure:
        return failed
    if failed and not skipFailed:
        print("Could not generate tool templates for %s." % (", ".join(failed)), file=sys.stderr)
    return result


def main():
    if len(sys.argv) != 5:
        sys.exit("Arguments: <outputFile> <pathToSumo> <pathToNetconvert> <pathToNetgenerate>")
    # get tool dir path (SUMO/tools)
    toolDir = join(dirname(__file__), '..')
    with io.open(sys.argv[1], 'w', encoding='utf8') as templateHeaderFile:
        buildTemplateToolHeader(templateHeaderFile)
        is_debug = sys.argv[2].endswith("D") or sys.argv[2].endswith("D.exe")
        print(u"const std::vector<TemplateTool> templateTools {", file=templateHeaderFile)
        print(generateToolTemplates(toolDir, TOOLS, is_debug), file=templateHeaderFile)
        print(generateToolTemplates(toolDir, discoverAdditionalTools(toolDir), is_debug, skipFailed=True),
              file=templateHeaderFile)
        print(u"};\n", file=templateHeaderFile)
        print(generateTemplate("sumo", sys.argv[2]), file=templateHeaderFile)
        print(generateTemplate("netconvert", sys.argv[3]), file=templateHeaderFile)
        print(generateTemplate("netgenerate", sys.argv[4]), file=templateHeaderFile)


if __name__ == "__main__":
    main()
