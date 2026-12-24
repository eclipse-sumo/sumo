#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2014-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    osmWebWizard.py
# @author  Jakob Stigloher
# @author  Jakob Erdmann
# @author  Michael Behrisch
# @author  Mirko Barthauer
# @date    2014-14-10

from __future__ import absolute_import
from __future__ import print_function

import os
import sys
import stat
import traceback
import webbrowser
import datetime
import csv
import json
import threading
import subprocess
import tempfile
import shutil
from zipfile import ZipFile
import base64
import ssl
import collections
import gettext
from http.server import HTTPServer, SimpleHTTPRequestHandler
from io import TextIOWrapper
from urllib.parse import urlsplit, parse_qs
from urllib.request import build_opener, HTTPRedirectHandler, urlopen
import time

import osmGet
import osmBuild
import randomTrips
import ptlines2flows
import tileGet
import sumolib
from webWizard.SimpleWebSocketServer import SimpleWebSocketServer, WebSocket

SUMO_HOME = os.environ.get("SUMO_HOME", os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
DEFAULT_PORT = 8010
GTFS_CATALOG_BASE = "https://files.mobilitydatabase.org/"
GTFS_CATALOG_FIELDS = ("minimum_longitude", "minimum_latitude", "maximum_longitude", "maximum_latitude")
DEFAULT_PT_MODES = "bus,tram,train,subway,light_rail,monorail,trolleybus,minibus,share_taxi,aerialway,ferry"

try:
    basestring
    # Allows isinstance(foo, basestring) to work in Python 3
except NameError:
    basestring = str

typemapdir = os.path.join("${SUMO_HOME}" if "SUMO_HOME" in os.environ else SUMO_HOME, "data", "typemap")
typemaps = {
    "net": os.path.join(typemapdir, "osmNetconvert.typ.xml"),
    "poly": os.path.join(typemapdir, "osmPolyconvert.typ.xml"),
    "urban": os.path.join(typemapdir, "osmNetconvertUrbanDe.typ.xml"),
    "pedestrians": os.path.join(typemapdir, "osmNetconvertPedestrians.typ.xml"),
    "ships": os.path.join(typemapdir, "osmNetconvertShips.typ.xml"),
    "bicycles": os.path.join(typemapdir, "osmNetconvertBicycle.typ.xml"),
    "aerialway": os.path.join(typemapdir, "osmNetconvertAerialway.typ.xml"),
}

# common parameters
CP = ["--trip-attributes", 'departLane="best"',
      "--fringe-start-attributes", 'departSpeed="max"',
      "--validate", "--remove-loops",
      "--via-edge-types", ','.join(["highway.motorway",
                                    "highway.motorway_link",
                                    "highway.trunk_link",
                                    "highway.primary_link",
                                    "highway.secondary_link",
                                    "highway.tertiary_link"])
      ]

# pedestrian parameters
PP = ["--vehicle-class", "pedestrian", "--prefix", "ped", ]


def getParams(vClass, prefix=None):
    if prefix is None:
        prefix = vClass
    return ["--vehicle-class", vClass,  "--vclass", vClass,  "--prefix", prefix]


vehicleParameters = {
    "passenger":   CP + getParams("passenger", "veh") + ["--min-distance", "300", "--min-distance.fringe", "10",
                                                         "--allow-fringe.min-length", "1000", "--lanes"],
    "truck":       CP + getParams("truck") + ["--min-distance", "600", "--min-distance.fringe", "10"],   # noqa
    "bus":         CP + getParams("bus") + ["--min-distance", "600", "--min-distance.fringe", "10"],   # noqa
    "motorcycle":  CP + getParams("motorcycle") + ["--max-distance", "1200"],                                 # noqa
    "bicycle":     CP + getParams("bicycle", "bike") + ["--max-distance", "8000"],                                 # noqa
    "tram":        CP + getParams("tram") + ["--min-distance", "1200", "--min-distance.fringe", "10"],  # noqa
    "rail_urban":  CP + getParams("rail_urban") + ["--min-distance", "1800", "--min-distance.fringe", "10"],  # noqa
    "rail":        CP + getParams("rail") + ["--min-distance", "2400", "--min-distance.fringe", "10"],  # noqa
    "ship":             getParams("ship") + ["--fringe-start-attributes", 'departSpeed="max"', "--validate"],
    "pedestrian":  PP + ["--pedestrians", "--max-distance", "2000"],
    "persontrips": PP + ["--persontrips", "--trip-attributes", 'modes="public"'],
}


def N_(message):
    """Marks a string for translation (into the language of the web interface) without translating it."""
    return message


vehicleNames = {
    "passenger": N_("Cars"),
    "truck": N_("Trucks"),
    "bus": N_("Bus"),
    "motorcycle": N_("Motorcycles"),
    "bicycle": N_("Bicycles"),
    "pedestrian": N_("Pedestrians"),
    "tram": N_("Trams"),
    "rail_urban": N_("Urban Trains"),
    "rail": N_("Trains"),
    "ship": N_("Ships")
}


# all can read and execute, only user can read batch files
BATCH_MODE = stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH
BATCH_MODE |= stat.S_IWUSR
BATCH_MODE |= stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH


def quoted_str(s):
    if isinstance(s, float):
        return "%.6f" % s
    elif not isinstance(s, str):
        return str(s)
    elif '"' in s or ' ' in s:
        return '"' + s.replace('"', '\\"') + '"'
    else:
        return s


class Builder(object):
    prefix = "osm"

    def __init__(self, data, local):
        self.files = {}
        self.files_relative = {}
        self.data = data
        self.local = local

        self.tmp = None
        if local:
            now = data.get("outputDir", datetime.datetime.now().strftime("%Y-%m-%d-%H-%M-%S"))
            for base in ['', os.path.expanduser('~/Sumo')]:
                try:
                    self.tmp = os.path.abspath(os.path.join(base, now))
                    os.makedirs(self.tmp, exist_ok=data.get("outputDirExistOk", False))
                    break
                except Exception:
                    print("Cannot create directory '%s'." % self.tmp, file=sys.stderr)
                    self.tmp = None
        if self.tmp is None:
            self.tmp = tempfile.mkdtemp()

        self.decalError = False
        self.origDir = os.getcwd()
        print("Building scenario in '%s'." % self.tmp)
        # progress messages are shown in the language of the web interface
        self.translations = getTranslation(data.get("language") or "en")[1]

    def TL(self, message):
        return self.translations.get(message, message)

    def report(self, message):
        pass

    def filename(self, use, name, usePrefix=True):
        prefix = self.prefix if usePrefix else ''
        self.files_relative[use] = prefix + name
        self.files[use] = os.path.join(self.tmp, prefix + name)

    def getRelative(self, options):
        result = []
        dirname = self.tmp
        ld = len(dirname)
        for o in options:
            if isinstance(o, basestring) and o[:ld] == dirname:
                remove = o[:ld+1]
                result.append(o.replace(remove, ''))
            else:
                result.append(o)
        return result

    def build(self):
        gtfs_url = None
        if self.data.get("gtfsFeed") is not None or self.data.get("gtfsDate") is not None:
            gtfs_url = resolve_gtfs_feed(self.data)

        # output name for the osm file, will be used by osmBuild, can be
        # deleted after the process (but should generally be kept for rebuilding)
        self.filename("osm", "_bbox.osm.xml.gz")
        # configuration for re-downloading the same area from OSM
        self.filename("ogc", ".ogcfg")
        # output name for the net file, will be used by osmBuild, randomTrips and sumo-gui
        self.filename("net", ".net.xml.gz")

        if self.data.get("coords") is None:
            # fixed input testing mode
            self.files["osm"] = self.data['osm']
        else:
            self.report(self.TL("Downloading map data"))
            osmArgs = ["-b=" + (",".join(map(str, self.data["coords"]))), "-p", self.prefix, "-d", self.tmp, "-z"]
            if self.data.get("poly"):
                osmArgs.append("--shapes")
            if self.data.get("osmMirror"):
                osmArgs += ["-u", self.data["osmMirror"]]
            if self.data.get("roadTypes"):
                osmArgs += ["-r", json.dumps(self.data["roadTypes"])]
            if self.data.get("verbose"):
                osmArgs.append("--verbose")
            # cannot write config by calling osmGet.get because saving config triggers sys.exit()
            subprocess.call([sys.executable, osmGet.__file__] + osmArgs + ['-C', self.files['ogc']])
            osmGet.get(osmArgs)

        if not os.path.exists(self.files["osm"]):
            raise RuntimeError("Download failed")

        options = ["-f", self.files["osm"], "-p", self.prefix, "-d", self.tmp, "-z"]

        self.additionalFiles = []
        self.routenames = []

        if self.data.get("poly"):
            # output name for the poly file, will be used by osmBuild and sumo-gui
            self.filename("poly", ".poly.xml.gz")

            options += ["-m", typemaps["poly"]]
            self.additionalFiles.append(self.files["poly"])
        if self.data.get("verbose"):
            options.append("--verbose")

        typefiles = [typemaps["net"]]
        # leading space ensures that arguments starting with -- are not
        # misinterpreted as options
        netconvertOptions = " " + osmBuild.DEFAULT_NETCONVERT_OPTS
        if self.data.get("options"):
            netconvertOptions += "," + self.data["options"]
        netconvertOptions += ",--tls.default-type,actuated"
        # netconvertOptions += ",--default.spreadtype,roadCenter"
        if "pedestrian" in self.data["vehicles"]:
            # sidewalks are already included via typefile
            netconvertOptions += ",--crossings.guess"
            netconvertOptions += ",--osm.sidewalks"
            typefiles.append(typemaps["urban"])
            typefiles.append(typemaps["pedestrians"])
            if self.data.get("carOnlyNetwork"):
                netconvertOptions += ",--sidewalks.guess"
        # if ferry PT mode is requested, aslo include ships typemap for netconvert
        if ("ship" in self.data["vehicles"] or
            (self.data.get("publicTransport")
             and self.data.get("ptModes")
             and self.data.get("ptModes").get("ferry"))):
            typefiles.append(typemaps["ships"])
        if "bicycle" in self.data["vehicles"]:
            typefiles.append(typemaps["bicycles"])
            netconvertOptions += ",--osm.bike-access"
        # special treatment for public transport
        if self.data.get("publicTransport"):
            self.filename("stops", "_stops.add.xml")
            if gtfs_url:
                self.filename("osmStops", "_osm_stops.add.xml")
            netconvertOptions += ",--ptstop-output,%s" % self.files.get("osmStops", self.files["stops"])
            netconvertOptions += ",--ptline-clean-up"
            self.filename("ptlines", "_ptlines.xml")
            self.filename("ptroutes", "_pt.rou.xml")
            netconvertOptions += ",--ptline-output,%s" % self.files["ptlines"]
            if not gtfs_url:
                self.additionalFiles.append(self.files["stops"])
            netconvertOptions += ",--railway.topology.repair"
            typefiles.append(typemaps["aerialway"])
        if self.data.get("leftHand"):
            netconvertOptions += ",--lefthand"
        if self.data.get("verbose"):
            netconvertOptions += ",--verbose"
        if self.data.get("decal") and not tileGet.HAVE_GDAL:
            print("GDAL tools are not available, background image will be distorted.", file=sys.stderr)
            # we used to change projection to web-mercator to match the background image projection
            # the line below is kept for reference (or to be re-enabled via an option)
            # netconvertOptions += ",--proj,+proj=merc +a=6378137 +b=6378137 +lat_ts=0.0 +lon_0=0.0 +x_0=0.0 +y_0=0 +k=1.0 +units=m +nadgrids=@null +wktext +no_defs"  # noqa

        if self.data.get("carOnlyNetwork"):
            if self.data.get("publicTransport"):
                options += ["--vehicle-classes", "publicTransport"]
            else:
                options += ["--vehicle-classes", "passenger"]

        options += ["--netconvert-typemap", ','.join(typefiles)]
        options += ["--netconvert-options", netconvertOptions]
        options += ["--polyconvert-options", " -v,--osm.keep-full-type,--osm.merge-relations,1"]

        self.report(self.TL("Converting map data"))
        osmBuild.build(options)
        ptOptions = None
        gtfsOptions = None
        hasPTFlows = False
        begin = self.data.get("begin", 0)
        if gtfs_url:
            gtfsOptions = self.importGTFS(gtfs_url, begin)
            hasPTFlows = True
        elif self.data.get("publicTransport"):
            self.report(self.TL("Generating public transport schedule"))
            self.filename("pt_stopinfos", "stopinfos.xml", False)
            self.filename("pt_vehroutes", "vehroutes.xml", False)
            self.filename("pt_trips", "trips.trips.xml", False)
            ptOptions = [
                "-n", self.files["net"],
                "-b", sumolib.miscutils.intIfPossible(begin),
                "-e", sumolib.miscutils.intIfPossible(begin + self.data["duration"]),
                "-p", "600",
                "--random-begin",
                "--seed", "42",
                "--ptstops", self.files["stops"],
                "--ptlines", self.files["ptlines"],
                "-o", self.files["ptroutes"],
                "--ignore-errors",
                # "--no-vtypes",
                "--vtype-prefix", "pt_",
                "--stopinfos-file", self.files["pt_stopinfos"],
                "--routes-file", self.files["pt_vehroutes"],
                "--trips-file", self.files["pt_trips"],
                "--min-stops", "0",
                "--extend-to-fringe",
                "--verbose",
            ]
            # If ptModes is present and none are selected, do NOT call ptlines2flows
            if self.data.get("ptModes") is not None:
                types = [t for t, v in self.data.get("ptModes").items() if v]
                if types:
                    ptOptions += ["--types", ','.join(types)]
                    ptlines2flows.main(ptlines2flows.get_options(ptOptions))
                    hasPTFlows = True

        if self.data.get("decal"):
            self.report(self.TL("Downloading background images"))
            tileOptions = [
                "-n", self.files["net"],
                "--zoom", str(self.data["tileZoom"]),
                "-d", "background_images",
                "-l", "-300",
                "-a", "Mozilla/5.0 (X11; Linux x86_64) osmWebWizard.py/1.0 (+https://github.com/eclipse-sumo/sumo)",
            ]
            if tileGet.HAVE_GDAL:
                tileOptions += ["--reproject", "--background-factor", "0.8"]
            try:
                os.chdir(self.tmp)
                os.mkdir("background_images")
                tileGet.get(tileOptions)
                self.report(self.TL("Success."))
                self.decalError = False
            except Exception as e:
                os.chdir(self.tmp)
                shutil.rmtree("background_images", ignore_errors=True)
                self.report(self.TL("Error while downloading background images: %s") % e)
                self.decalError = True
            finally:
                os.chdir(self.origDir)

        if self.data["vehicles"] or hasPTFlows:
            # routenames stores all routefiles and will join the items later, will
            # be used by sumo-gui
            randomTripsCalls = []

            self.edges = sumolib.net.readNet(os.path.join(self.tmp, self.files["net"])).getEdges()

            seed = 42
            for vehicle in sorted(self.data["vehicles"].keys()):
                options = self.data["vehicles"][vehicle]
                self.report(self.TL("Processing %s") % self.TL(vehicleNames[vehicle]))

                self.filename("route", ".%s.rou.xml" % vehicle)
                self.filename("trips", ".%s.trips.xml" % vehicle)

                try:
                    options = self.parseTripOpts(vehicle, options, self.data.get("publicTransport", False))
                except ZeroDivisionError:
                    continue

                if vehicle == "pedestrian" and self.data.get("publicTransport"):
                    addFiles = [self.files["stops"]]
                    if gtfsOptions is not None:
                        addFiles.append(self.files["gtfsTypes"])
                    if hasPTFlows:
                        addFiles.append(self.files["ptroutes"])
                    options += ["--additional-files", ",".join(addFiles)]
                    options += ["--persontrip.walk-opposite-factor", "0.8"]
                    options += ["--duarouter-weights.tls-penalty", "20"]

                options += ["--seed", str(seed)]
                seed += 1

                try:
                    randomTrips.main(randomTrips.get_options(options))
                except ValueError:
                    print("Could not generate %s traffic" % vehicle, file=sys.stderr)
                    continue

                randomTripsCalls.append(options)

                # --validate is not called for pedestrians
                if vehicle == "pedestrian":
                    self.routenames.append(self.files["route"])
                else:
                    self.routenames.append(self.files["trips"])
                    # clean up unused route file (was only used for validation)
                    os.remove(self.files["route"])

            # add generated PT flows to route list only if at least one pt mode was selected
            if hasPTFlows:
                self.routenames.append(self.files["ptroutes"])

            # create a batch file for reproducing calls to randomTrips.py
            if os.name == "posix":
                SUMO_HOME_VAR = "$SUMO_HOME"
            else:
                SUMO_HOME_VAR = "%SUMO_HOME%"

            randomTripsPath = os.path.join(SUMO_HOME_VAR, "tools", "randomTrips.py")
            ptlines2flowsPath = os.path.join(SUMO_HOME_VAR, "tools", "ptlines2flows.py")

            self.filename("build.bat", "build.bat", False)
            batchFile = self.files["build.bat"]
            with open(batchFile, 'w') as f:
                if os.name == "posix":
                    f.write("#!/bin/bash\n")
                if ptOptions is not None:
                    f.write('python "%s" %s\n' %
                            (ptlines2flowsPath, " ".join(map(quoted_str, self.getRelative(ptOptions)))))
                if gtfsOptions is not None and self.local:
                    gtfsPath = os.path.join(SUMO_HOME_VAR, "tools", "import", "gtfs", "gtfs2pt.py")
                    f.write('python "%s" %s\n' %
                            (gtfsPath, " ".join(map(quoted_str, self.getRelative(gtfsOptions)))))
                for opts in randomTripsCalls:
                    f.write('python "%s" %s\n' %
                            (randomTripsPath, " ".join(map(quoted_str, self.getRelative(opts)))))
            os.chmod(batchFile, BATCH_MODE)

    def importGTFS(self, url, begin):
        self.report(self.TL("Importing GTFS schedules"))
        self.filename("gtfs", "_gtfs.zip")
        self.filename("gtfsTypes", "_gtfs_types.add.xml")

        opener = build_opener(GTFSCatalogRedirectHandler)
        with opener.open(url, timeout=60) as response:
            with open(self.files["gtfs"], "wb") as archive:
                shutil.copyfileobj(response, archive)

        modes = ",".join(mode for mode, enabled in self.data["ptModes"].items() if enabled)
        options = [
            "--gtfs", self.files["gtfs"],
            "--date", self.data["gtfsDate"].replace("-", ""),
            "--network", self.files["net"],
            "--bbox=" + ",".join(map(str, self.data["coords"])),
            "--modes", modes,
            "--begin", str(sumolib.miscutils.intIfPossible(begin)),
            "--end", str(sumolib.miscutils.intIfPossible(begin + self.data["duration"])),
            "--stops", self.files["osmStops"],
            "--route-output", self.files["ptroutes"],
            "--additional-output", self.files["stops"],
            "--vtype-output", self.files["gtfsTypes"],
            "--sort",
            "--bulk-prefix=",
        ]
        tool = os.path.join(SUMO_HOME, "tools", "import", "gtfs", "gtfs2pt.py")
        subprocess.check_call([sys.executable, tool] + options, cwd=self.tmp, env=dict(os.environ, SUMO_HOME=SUMO_HOME))
        if not os.path.isfile(self.files["ptroutes"]) or next(
                sumolib.xml.parse_fast(self.files["ptroutes"], "vehicle", ["id"]), None) is None:
            raise ValueError(self.TL("No GTFS vehicles could be mapped for the selected area and service time."))
        self.additionalFiles.extend([self.files["gtfsTypes"], self.files["stops"]])
        return options

    def parseTripOpts(self, vehicle, options, publicTransport):
        "Return an option list for randomTrips.py for a given vehicle"

        begin = self.data.get("begin", 0)
        opts = ["-n", self.files["net"], "--fringe-factor", options.get("fringeFactor", "1"),
                "--insertion-density", options["count"],
                "-o", self.files["trips"],
                "-r", self.files["route"],
                "-b", sumolib.miscutils.intIfPossible(begin),
                "-e", sumolib.miscutils.intIfPossible(begin + self.data["duration"])]
        if vehicle == "pedestrian" and publicTransport:
            opts += vehicleParameters["persontrips"]
        else:
            opts += vehicleParameters[vehicle]

        return opts

    def makeConfigFile(self):
        "Save the configuration for SUMO in a file"

        self.report(self.TL("Generating configuration file"))

        self.filename("guisettings", ".view.xml")
        with open(self.files["guisettings"], 'w') as f:
            if self.data.get("decal") and not self.decalError:
                f.write("""
<viewsettings>
    <scheme name="real world"/>
    <delay value="20"/>
    <include href="background_images/settings.xml"/>
</viewsettings>
""")
            else:
                f.write("""
<viewsettings>
    <scheme name="real world"/>
    <delay value="20"/>
</viewsettings>
""")
        sumo = sumolib.checkBinary("sumo")

        self.filename("config", ".sumocfg")
        opts = [sumo, "-n", self.files_relative["net"], "--gui-settings-file", self.files_relative["guisettings"],
                "--duration-log.statistics",
                "--device.rerouting.adaptation-interval", "10",
                "--device.rerouting.adaptation-steps", "18",
                "--tls.actuated.jam-threshold", "30",
                "-v", "--no-step-log", "--save-configuration", self.files_relative["config"], "--ignore-route-errors"]

        if self.routenames:
            opts += ["-r", ",".join(self.getRelative(self.routenames))]

            # extra output if the scenario contains traffic
            opts += ["--tripinfo-output", "tripinfos.xml"]
            opts += ["--statistic-output", "stats.xml"]

            self.filename("outadd", "output.add.xml", False)
            with open(self.files["outadd"], 'w') as fadd:
                sumolib.writeXMLHeader(fadd, "$Id$", "additional")
                fadd.write('   <edgeData id="wizard_example" period="3600" file="edgeData.xml"/>\n')
                fadd.write("</additional>\n")
            self.additionalFiles.append(self.files["outadd"])

        if self.data.get("publicTransport"):
            opts += ["--stop-output", "stopinfos.xml"]
        if self.data.get("gtfsFeed"):
            begin = self.data.get("begin", 0)
            opts += ["--begin", str(begin), "--end", str(begin + self.data["duration"])]

        if len(self.additionalFiles) > 0:
            opts += ["-a", ",".join(self.getRelative(self.additionalFiles))]

        subprocess.call(opts, cwd=self.tmp)
        self.saveWizardConfig()

    def saveWizardConfig(self):
        "Save the osmWebWizard configuration for reproducing the scenario"

        self.filename("wizardcfg", ".wizardcfg")
        args = data_to_args(self.data, self.tmp)
        wizardOpts = get_parser().parse_args(args)
        with sumolib.miscutils.openz(self.files["wizardcfg"], "w") as f:
            f.write(wizardOpts.config_as_string)

    def createBatch(self):
        "Create a batch / bash file "

        # use bat as extension, as only Windows needs the extension .bat
        self.filename("run.bat", "run.bat", False)

        with open(self.files["run.bat"], "w") as batchfile:
            batchfile.write("sumo-gui -c " + self.files_relative["config"])

        os.chmod(self.files["run.bat"], BATCH_MODE)

    def openSUMO(self):
        self.report(self.TL("Calling SUMO"))

        sumogui = sumolib.checkBinary("sumo-gui")

        subprocess.Popen([sumogui, "-c", self.files["config"]], cwd=self.tmp)

    def createZip(self):
        "Create a zip file with everything inside which SUMO GUI needs, returns it base64 encoded"

        self.report(self.TL("Building zip file"))

        self.filename("zip", ".zip")

        with ZipFile(self.files["zip"], "w") as zipfile:
            files = ["net", "guisettings", "config", "run.bat", "wizardcfg"]

            if "build.bat" in self.files:
                files += ["build.bat"]

            if self.data.get("poly"):
                files += ["poly"]

            # translate the pseudo file names to real file names
            files = list(map(lambda name: self.files[name], files))

            if self.routenames:
                files += self.routenames
            if self.data.get("gtfsFeed"):
                files += self.additionalFiles

            # add the files to the zip
            for name in dict.fromkeys(files):
                zipfile.write(name)

        # now open the zip file as raw
        with open(self.files["zip"], "rb") as zipfile:
            content = zipfile.read()

        return base64.b64encode(content)

    def finalize(self):
        try:
            shutil.rmtree(self.tmp)
        except Exception:
            pass


class OSMImporterWebSocket(WebSocket):

    local = False
    outputDir = None

    def report(self, message):
        print(message)
        self.sendMessage(u"report " + message)
        # number of remaining steps
        self.steps -= 1

    def handleMessage(self):
        data = json.loads(self.data)

        thread = threading.Thread(target=self.build, args=(data,))
        thread.start()

    def build(self, data):
        if self.outputDir is not None:
            data['outputDir'] = self.outputDir
        builder = Builder(data, self.local)
        builder.report = self.report

        self.steps = len(data["vehicles"]) + 4
        self.sendMessage(u"steps %s" % self.steps)

        try:
            builder.build()
            builder.makeConfigFile()
            builder.createBatch()

            if self.local:
                builder.openSUMO()
            else:
                data = builder.createZip()
                builder.finalize()

                self.sendMessage(b"zip " + data)
        except ssl.CertificateError:
            self.report(builder.TL("Error with SSL certificate, try 'pip install -U certifi'."))
        except Exception as e:
            print(traceback.format_exc())
            # reset 'Generate Scenario' button
            while self.steps > 0:
                self.report(builder.TL("%s, recovering.") % e)
            if os.path.isdir(builder.tmp) and not os.listdir(builder.tmp):
                os.rmdir(builder.tmp)
        os.chdir(builder.origDir)


class OSMImporterHTTPHandler(SimpleHTTPRequestHandler):

    web_root = os.path.join(os.path.dirname(os.path.realpath(__file__)), "webWizard")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=self.web_root, **kwargs)

    def report(self, message):
        print(message)
        self.server.messages.append(u"report " + message)
        self.server.last_seen = time.time()
        self.steps -= 1

    def build(self, data):
        if self.server.output is not None:
            data['outputDir'] = self.server.output
        builder = Builder(data, self.server.local)
        builder.report = self.report

        self.steps = len(data["vehicles"]) + 4
        if data.get("gtfsFeed"):
            self.steps += 1 + bool(data.get("decal"))
        self.server.messages.append(u"steps %s" % self.steps)

        try:
            builder.build()
            builder.makeConfigFile()
            builder.createBatch()

            if self.server.local:
                builder.openSUMO()
            else:
                self.server.messages.append("zip " + builder.createZip().decode("ascii"))
                builder.finalize()
        except ssl.CertificateError:
            self.report(builder.TL("Error with SSL certificate, try 'pip install -U certifi'."))
        except Exception as e:
            print(traceback.format_exc())
            # reset 'Generate Scenario' button
            while self.steps > 0:
                self.report(builder.TL("%s, recovering.") % e)
            if os.path.isdir(builder.tmp) and not os.listdir(builder.tmp):
                os.rmdir(builder.tmp)
        finally:
            if data.get("gtfsFeed") and not self.server.local and os.path.isdir(builder.tmp):
                builder.finalize()
            os.chdir(builder.origDir)

    def log_message(self, format, *args):
        pass  # disable default logging

    def do_POST(self):
        if self.path == "/build":
            length = int(self.headers.get("Content-Length", 0))
            data = self.rfile.read(length)
            threading.Thread(target=self.build, args=(json.loads(data),)).start()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "started"}).encode())
        else:
            self.send_error(404)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/translation":
            lang, messages = getTranslation(parse_qs(url.query).get("lang", [""])[0])
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"language": lang, "messages": messages}).encode())
        elif url.path == "/gtfs-feeds":
            try:
                bbox = parse_gtfs_bounds(parse_qs(url.query).get("bbox", [""])[0].split(","))
            except ValueError:
                self.send_error(400, "Invalid bounding box")
                return
            try:
                feeds = get_gtfs_feeds(bbox)
            except (OSError, ValueError, csv.Error):
                self.send_error(502, "GTFS catalog unavailable")
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(feeds).encode())
        elif self.path == "/progress":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"data": self.server.messages[0] if self.server.messages else ""}).encode())
            del self.server.messages[:1]
        else:
            super().do_GET()


def getTranslation(languages):
    """Returns the code of the first available language from the comma separated list
    (as sent by the browser) and the translated strings of the web wizard as a dictionary."""
    # use the same SUMO tree the web interface is served from
    localeDir = os.path.join(os.path.dirname(OSMImporterHTTPHandler.web_root), "..", "data", "locale")
    available = {}
    if os.path.isdir(localeDir):
        available = {d.lower(): d for d in os.listdir(localeDir)
                     if os.path.exists(os.path.join(localeDir, d, "LC_MESSAGES", "osmWebWizard.mo"))}
    for lang in languages.split(","):
        parts = lang.split(";")[0].strip().replace("_", "-").lower().split("-")
        if parts[0] == "en":
            break
        if parts[0] == "zh" and len(parts) > 1 and parts[1] in ("tw", "hk", "mo"):
            parts = ["zh", "hant"]
        for i in range(len(parts), 0, -1):
            code = available.get("-".join(parts[:i]))
            if code is not None:
                with open(os.path.join(localeDir, code, "LC_MESSAGES", "osmWebWizard.mo"), "rb") as mo:
                    catalog = gettext.GNUTranslations(mo)._catalog
                return code, {k: v for k, v in catalog.items() if isinstance(k, str) and k and v}
    return "en", {}


def watchdog(server, timeout=3600):
    while True:
        time.sleep(60)
        if time.time() - server.last_seen > timeout:
            print("No request, shutting down server.")
            server.shutdown()
            break


def get_parser():
    parser = sumolib.options.ArgumentParser(description="OSM Web Wizard for SUMO")
    parser.add_argument("--web-socket", action="store_true", default=False,
                        help="Create a (legacy) websocket instead of running a http server.")
    parser.add_argument("--remote", action="store_true", default=False,
                        help="In remote mode, SUMO GUI will not be automatically opened instead a zip file " +
                        "will be generated.")
    parser.add_argument("--osm-file", dest="osmFile", fix_path=True, type=parser.file,
                        help="use input file from path.")
    parser.add_argument("--test-output", dest="testOutputDir",
                        help="Run non-interactively on '--osm-file' or '--bbox' and " +
                        "write output to the given directory.")
    parser.add_argument("--bbox", help="bounding box to retrieve in geo coordinates west,south,east,north.")
    parser.add_argument("--list-gtfs-feeds", action="store_true",
                        help="List public GTFS schedules for the selected bounding box as JSON.")
    parser.add_argument("--gtfs-catalog", type=parser.data_file, fix_path=True,
                        help="Read GTFS feed metadata from a local Mobility Database CSV.")
    parser.add_argument("--gtfs-feed", help="Mobility Database catalog ID to import into the scenario.")
    parser.add_argument("--gtfs-date", help="GTFS service date in YYYY-MM-DD format.")
    parser.add_argument("-o", "--output", dest="outputDir",
                        help="Write output to the given folder rather than creating a name based on the timestamp")
    parser.add_argument("--address", default="", help="Address for the web socket or server.")
    parser.add_argument("--port", type=int,
                        help="Port for the web socket or server. By default a random port is chosen.")
    parser.add_argument("-v", "--verbose", action="store_true", default=False, help="tell me what you are doing")
    parser.add_argument("--language",
                        help="Language of the web interface (by default the language of the browser is used).")
    parser.add_argument("-b", "--begin", default=0, type=sumolib.miscutils.parseTime,
                        help="Defines the begin time for the scenario.")
    parser.add_argument("-e", "--end", default=900, type=sumolib.miscutils.parseTime,
                        help="Defines the end time for the scenario.")
    parser.add_argument("-n", "--netconvert-options", help="additional comma-separated options for netconvert")
    parser.add_argument("--demand", default="passenger:6f5,bicycle:2f2,pedestrian:4,ship:1f40",
                        help="Traffic demand definition for non-interactive mode.")
    parser.add_argument("--poly", "--polygons", dest="poly", action="store_true", default=False,
                        help="Add polygons (buildings, waterways, etc.) to the scenario.")
    parser.add_argument("--public-transport", dest="publicTransport", action="store_true", default=False,
                        help="Import public transport stops and schedules.")
    parser.add_argument("--pt-modes", dest="ptModes", default=DEFAULT_PT_MODES,
                        help="Comma-separated list of public transport modes to import.")
    parser.add_argument("--car-only", "--car-only-network", dest="carOnlyNetwork",
                        action="store_true", default=False,
                        help="Only import roads accessible to passenger cars (plus public transport if enabled).")
    parser.add_argument("--decal", "--satellite-background", dest="decal", action="store_true", default=False,
                        help="Download satellite background images.")
    parser.add_argument("--tile-zoom", dest="tileZoom", type=int, default=17,
                        help="Zoom level for downloaded satellite background images (12-19).")
    parser.add_argument("--left-hand", "--lefthand", dest="leftHand", action="store_true", default=False,
                        help="Assume left-hand traffic.")
    parser.add_argument("--road-types", dest="roadTypes",
                        help="JSON dictionary mapping OSM categories to lists of allowed road types.")
    parser.add_argument("--osm-mirror", dest="osmMirror",
                        help="Overpass API mirror URL or shortcut to download OSM data from.")
    return parser


def get_options(args=None):
    return get_parser().parse_args(args)


def options_to_data(options):
    demand = collections.defaultdict(dict)
    if options.demand:
        for mode in options.demand.split(","):
            k, v = mode.split(":")
            if "f" in v:
                demand[k]["count"], demand[k]["fringeFactor"] = v.split("f")
            else:
                demand[k]["count"] = v
    ptModes = {}
    if options.ptModes:
        for mode in options.ptModes.split(","):
            mode = mode.strip()
            if mode:
                ptModes[mode] = True
    osmFile = options.osmFile
    if osmFile is None and options.bbox is None:
        osmFile = "osm_bbox.osm.xml"
    data = {
        "begin": options.begin,
        "duration": options.end - options.begin,
        "vehicles": demand,
        "poly": options.poly,
        "publicTransport": options.publicTransport or options.gtfs_feed is not None,
        "ptModes": ptModes,
        "leftHand": options.leftHand,
        "decal": options.decal,
        "tileZoom": options.tileZoom,
        "verbose": options.verbose,
        "carOnlyNetwork": options.carOnlyNetwork,
        "coords": options.bbox.split(",") if options.bbox else None,
        "options": options.netconvert_options,
    }
    if osmFile is not None:
        data["osm"] = os.path.abspath(osmFile)
    if options.gtfs_feed is not None:
        data["gtfsFeed"] = options.gtfs_feed
    if options.gtfs_date is not None:
        data["gtfsDate"] = options.gtfs_date
    if options.language:
        data["language"] = options.language
    outputDir = options.testOutputDir if options.testOutputDir is not None else options.outputDir
    if outputDir is not None:
        data["outputDir"] = outputDir
    if options.osmMirror:
        data["osmMirror"] = options.osmMirror
    if options.roadTypes:
        try:
            data["roadTypes"] = json.loads(options.roadTypes)
        except ValueError:
            data["roadTypes"] = json.loads(options.roadTypes.replace("'", '"'))
    return data


def data_to_args(data, baseDir=None):
    args = []
    if data.get("coords"):
        args.append("--bbox=" + ",".join(map(str, data["coords"])))
    elif data.get("osm"):
        osmPath = data["osm"]
        if baseDir is not None:
            try:
                osmPath = os.path.relpath(osmPath, baseDir).replace(os.sep, "/")
            except ValueError:
                pass
        args.append("--osm-file=" + osmPath)
    if data.get("language"):
        args.append("--language=" + data["language"])
    begin = data.get("begin", 0)
    if begin:
        args.append("--begin=" + str(sumolib.miscutils.intIfPossible(begin)))
    if "duration" in data:
        end = begin + data["duration"]
        args.append("--end=" + str(sumolib.miscutils.intIfPossible(end)))
    if data.get("options"):
        args.append("--netconvert-options=" + data["options"])
    vehicles = data.get("vehicles", {})
    demandParts = []
    for k in sorted(vehicles.keys()):
        v = vehicles[k]
        if "fringeFactor" in v:
            demandParts.append("%s:%sf%s" % (k, sumolib.miscutils.intIfPossible(float(v["count"])),
                                             sumolib.miscutils.intIfPossible(float(v["fringeFactor"]))))
        else:
            demandParts.append("%s:%s" % (k, sumolib.miscutils.intIfPossible(float(v["count"]))))
    args.append("--demand=" + ",".join(demandParts))
    if data.get("poly"):
        args.append("--poly")
    if data.get("publicTransport"):
        args.append("--public-transport")
    if data.get("gtfsFeed"):
        args.append("--gtfs-feed=" + data["gtfsFeed"])
        args.append("--gtfs-date=" + data["gtfsDate"])
    if data.get("ptModes") is not None:
        defaultModes = DEFAULT_PT_MODES.split(",")
        enabled = [m for m in defaultModes if data["ptModes"].get(m)]
        for m, val in data["ptModes"].items():
            if val and m not in defaultModes:
                enabled.append(m)
        args.append("--pt-modes=" + ",".join(enabled))
    if data.get("carOnlyNetwork"):
        args.append("--car-only")
    if data.get("decal"):
        args.append("--decal")
        if data.get("tileZoom") is not None:
            args.append("--tile-zoom=" + str(data["tileZoom"]))
    if data.get("leftHand"):
        args.append("--left-hand")
    if data.get("verbose"):
        args.append("--verbose")
    if data.get("roadTypes") is not None:
        args.append("--road-types=" + json.dumps(data["roadTypes"]))
    if data.get("osmMirror"):
        args.append("--osm-mirror=" + data["osmMirror"])
    return args


def parse_gtfs_bounds(values):
    west, south, east, north = map(float, values)
    if not (-180 <= west <= east <= 180 and -90 <= south <= north <= 90):
        raise ValueError("invalid geographic bounds")
    return west, south, east, north


def find_gtfs_feeds(catalog, bounds):
    reader = csv.DictReader(catalog)
    bounds_fields = ["location.bounding_box." + field for field in GTFS_CATALOG_FIELDS]
    required = {"id", "data_type", "provider", "status", "urls.latest", "urls.authentication_type", *bounds_fields}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("expected the Mobility Database v2 CSV columns")

    west, south, east, north = bounds
    feeds = []
    for row in reader:
        feed_id = row["id"]
        url = (row["urls.latest"] or "").strip()
        if (not feed_id or row["data_type"] != "gtfs" or row["status"] not in ("", "active")
                or row["urls.authentication_type"] not in ("", "0") or not url.startswith(GTFS_CATALOG_BASE)):
            continue
        try:
            feed_west, feed_south, feed_east, feed_north = parse_gtfs_bounds([row[field] for field in bounds_fields])
        except (TypeError, ValueError):
            continue
        if feed_west <= east and west <= feed_east and feed_south <= north and south <= feed_north:
            feeds.append({"id": feed_id, "provider": row["provider"], "url": url})
    return sorted(feeds, key=lambda feed: feed["id"])


class GTFSCatalogRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        if not newurl.startswith(GTFS_CATALOG_BASE):
            raise ValueError("GTFS archive redirect left the Mobility Database")
        return super().redirect_request(request, fp, code, message, headers, newurl)


def get_gtfs_feeds(bounds, catalog_path=None):
    if catalog_path:
        with open(catalog_path, encoding="utf-8-sig", newline="") as catalog:
            return find_gtfs_feeds(catalog, bounds)
    with urlopen(GTFS_CATALOG_BASE + "feeds_v2.csv", timeout=20) as response:
        with TextIOWrapper(response, encoding="utf-8-sig", newline="") as catalog:
            return find_gtfs_feeds(catalog, bounds)


def resolve_gtfs_feed(data):
    if not data.get("publicTransport") or not data.get("gtfsFeed") or not data.get("gtfsDate"):
        raise ValueError("GTFS import requires a feed and service date.")
    try:
        date = datetime.date.fromisoformat(data["gtfsDate"])
        if date.isoformat() != data["gtfsDate"]:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("GTFS service date must be in YYYY-MM-DD format.") from None
    try:
        bounds = parse_gtfs_bounds(data.get("coords") or [])
    except (TypeError, ValueError):
        raise ValueError("GTFS import requires a valid bounding box.") from None
    if not any(data.get("ptModes", {}).values()):
        raise ValueError("Select a public transport mode for the GTFS import.")
    if not data.get("duration") or data["duration"] <= 0:
        raise ValueError("GTFS import requires a positive duration.")
    for feed in get_gtfs_feeds(bounds):
        if data["gtfsFeed"] == feed["id"]:
            return feed["url"]
    raise ValueError("The selected GTFS feed is unavailable for this area.")


def list_gtfs_feeds(options):
    if options.bbox is None:
        sys.exit("Error: --list-gtfs-feeds requires --bbox.")
    try:
        bounds = parse_gtfs_bounds(options.bbox.split(","))
    except ValueError:
        sys.exit("Error: --bbox must contain valid coordinates in west,south,east,north order.")
    try:
        feeds = get_gtfs_feeds(bounds, options.gtfs_catalog)
    except (OSError, ValueError, csv.Error) as exc:
        sys.exit("Error reading GTFS catalog: %s" % exc)
    print(json.dumps(feeds, indent=2))


def main(options):
    if options.list_gtfs_feeds:
        list_gtfs_feeds(options)
        return
    if (options.gtfs_feed is not None or options.gtfs_date is not None) and (
            not options.gtfs_feed or not options.gtfs_date or not options.bbox):
        sys.exit("Error: GTFS scenario generation requires --gtfs-feed, --gtfs-date, and --bbox.")
    if options.port is None:
        options.port = DEFAULT_PORT if options.remote else 0
    if options.testOutputDir is not None or options.bbox is not None or options.osmFile is not None:
        data = options_to_data(options)
        builder = Builder(data, True)
        builder.build()
        builder.makeConfigFile()
        builder.createBatch()
        if not options.remote:
            if options.testOutputDir is not None:
                subprocess.call([sumolib.checkBinary("sumo"), "-c", builder.files["config"]])
            else:
                builder.openSUMO()
    elif options.web_socket:
        # everything concerning web sockets is considered legacy
        OSMImporterWebSocket.local = options.testOutputDir is not None or not options.remote
        OSMImporterWebSocket.outputDir = options.outputDir
        port = DEFAULT_PORT
        if os.name != "nt":
            port = options.port if options.port else sumolib.miscutils.getFreeSocketPort()
        server = SimpleWebSocketServer(options.address, port, OSMImporterWebSocket)
        if not options.remote:
            path = os.path.dirname(os.path.realpath(__file__))
            # on Linux Firefox refuses to open files in /usr/ #16086
            if os.name != "nt" and not path.startswith(os.path.expanduser('~')):
                new_path = os.path.expanduser('~/Sumo')
                wizard_path = os.path.join(new_path, 'webWizard')
                if not os.path.exists(wizard_path):
                    os.makedirs(new_path, exist_ok=True)
                shutil.copytree(os.path.join(path, "webWizard"), wizard_path, dirs_exist_ok=True)
                path = new_path
                os.chdir(path)
            url = "file://" + os.path.join(path, "webWizard", "index.html")
            if os.name != "nt":
                # on Windows the webbrowser module uses os.startfile which cannot handle parameters
                url += "?port=%s" % port
            webbrowser.open(url)
        server.serveforever()
    else:
        port = options.port if options.port else sumolib.miscutils.getFreeSocketPort()
        httpd = HTTPServer((options.address, port), OSMImporterHTTPHandler)
        httpd.local = options.testOutputDir is not None or not options.remote
        httpd.output = options.outputDir
        httpd.messages = []
        httpd.last_seen = time.time()
        if options.remote:
            print("Web server listening on http://%s:%s/ in remote mode." % (httpd.server_name, port))
        else:
            url = "http://127.0.0.1:%s/" % port
            if options.language:
                url += "?lang=%s" % options.language
            webbrowser.open(url)
            threading.Thread(target=watchdog, args=(httpd,), daemon=True).start()
        httpd.serve_forever()


if __name__ == "__main__":
    main(get_options())
