#!/usr/bin/env python
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2009-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    tileGet.py
# @author  Michael Behrisch
# @author  Robert Hilbrich
# @date    2019-12-11

from __future__ import absolute_import
from __future__ import print_function
from __future__ import division
import math
import os
import sys
import json
import shutil
import subprocess
from multiprocessing.pool import Pool
import signal

from tempfile import TemporaryDirectory
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

try:
    # python3
    import urllib.request as urllib
    from urllib.error import HTTPError as urlerror
except ImportError:
    import urllib
    from urllib2 import HTTPError as urlerror
try:
    from PIL import Image, ImageEnhance
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

HAVE_GDAL = shutil.which("gdalwarp") is not None and shutil.which("gdal_translate") is not None

import sumolib  # noqa

MERCATOR_RANGE = 256
WEB_MERCATOR_HALF_WORLD = math.pi * 6378137.0
MAX_TILE_SIZE = 640
MAPQUEST_TYPES = {"roadmap": "map", "satellite": "sat", "hybrid": "hyb", "terrain": "sat"}


def fromLatLonToPoint(lat, lon):
    # inspired by https://stackoverflow.com/questions/12507274/how-to-get-bounds-of-a-google-static-map
    x = lon * MERCATOR_RANGE / 360
    siny = math.sin(math.radians(lat))
    y = 0.5 * math.log((1 + siny) / (1 - siny)) * -MERCATOR_RANGE / (2 * math.pi)
    return x, y


def fromLatLonToTile(lat, lon, zoom):
    # inspired by https://wiki.openstreetmap.org/wiki/Slippy_map_tilenames#Python
    n = 2.0 ** zoom
    xtile = int((lon + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return xtile, ytile


def fromTileToLatLon(xtile, ytile, zoom):
    n = 2.0 ** zoom
    lon = xtile / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * ytile / n))))
    return lat, lon


def getZoomWidthHeight(south, west, north, east, maxTileSize):
    center = ((north + south) / 2, (east + west) / 2)
    centerPx = fromLatLonToPoint(*center)
    nePx = fromLatLonToPoint(north, east)
    zoom = 20
    width = (nePx[0] - centerPx[0]) * 2**zoom * 2
    height = (centerPx[1] - nePx[1]) * 2**zoom * 2
    while width > maxTileSize or height > maxTileSize:
        zoom -= 1
        width /= 2
        height /= 2
    return center, zoom, width, height


def gdalCmd(*args):
    """Run a GDAL command line tool, raising on failure."""
    env = dict(os.environ)
    if os.name == "nt" and "SUMO_HOME" in env:
        env["PROJ_DATA"] = os.path.join(env["SUMO_HOME"], "data", "proj")
    subprocess.check_call([str(a) for a in args], stdout=subprocess.DEVNULL, env=env)


def getGeoTransform(filename):
    """Return (geotransform, xsize, ysize) of a raster using gdalinfo."""
    env = dict(os.environ)
    if os.name == "nt" and "SUMO_HOME" in env:
        env["PROJ_DATA"] = os.path.join(env["SUMO_HOME"], "data", "proj")
    info = json.loads(subprocess.check_output(["gdalinfo", "-json", filename], env=env))
    return info["geoTransform"], info["size"][0], info["size"][1]


def _srcExtentInNetCRS(tile_list, zoom, net):
    """Return (xmin, ymin, xmax, ymax) in the network's projected CRS.

    Projects the four corners of the source tile extent to the target CRS and
    returns the largest inscribed axis-aligned rectangle, eliminating the black
    rotation triangles that appear when the two CRS are not axis-aligned.
    """
    x_tiles = [x for x, y, _ in tile_list]
    y_tiles = [y for x, y, _ in tile_list]
    min_x, max_x = min(x_tiles), max(x_tiles) + 1
    min_y, max_y = min(y_tiles), max(y_tiles) + 1

    def corner(xt, yt):
        lat, lon = fromTileToLatLon(xt, yt, zoom)
        return net.convertLonLat2XY(lon, lat, rawUTM=True)

    nw, ne = corner(min_x, min_y), corner(max_x, min_y)
    se, sw = corner(max_x, max_y), corner(min_x, max_y)
    return max(nw[0], sw[0]), max(sw[1], se[1]), min(ne[0], se[0]), min(nw[1], ne[1])


def webMercatorTileBounds(x, y, zoom):
    size = 2 * WEB_MERCATOR_HALF_WORLD / (2 ** zoom)
    west = -WEB_MERCATOR_HALF_WORLD + x * size
    north = WEB_MERCATOR_HALF_WORLD - y * size
    return west, north - size, west + size, north


def reprojectTiles(options, tile_list, zoom, net, decals):
    """Merge downloaded tiles and reproject from EPSG:3857 to the network projection."""
    # Assign EPSG:3857 bounds to each tile and write a georeferenced copy
    tif_paths = []
    for x, y, filename in tile_list:
        west, south, east, north = webMercatorTileBounds(x, y, zoom)
        tpath = os.path.join(options.output_dir, "%s_%d_%d.tif" % (options.prefix, x, y))
        gdalCmd("gdal_translate", "-a_srs", "EPSG:3857", "-a_ullr",
                west, north, east, south, filename, tpath)
        tif_paths.append(tpath)
    vrt_path = os.path.join(options.output_dir, options.prefix + ".vrt")
    gdalCmd("gdalbuildvrt", vrt_path, *tif_paths)
    warped_path = os.path.join(options.output_dir, options.prefix + "_warped.tif")

    # Compute the tight valid extent before warping so gdalwarp receives it as -te,
    # eliminating black rotation triangles.
    xmin, ymin, xmax, ymax = _srcExtentInNetCRS(tile_list, zoom, net)
    if options.crop_margin:
        m = list(map(float, options.crop_margin.split(",")))
        if len(m) == 1:
            m = 4 * m
        xmin += m[0]
        ymin += m[1]
        xmax -= m[2]
        ymax -= m[3]
    gdalCmd("gdalwarp", "-t_srs", net._location["projParameter"], "-r", "bilinear",
            "-te", xmin, ymin, xmax, ymax, vrt_path, warped_path)

    out_path = os.path.join(options.output_dir, options.prefix + ".jpg")
    gt, xsize, ysize = getGeoTransform(warped_path)
    w, h = gt[1] * xsize, -gt[5] * ysize
    gdalCmd("gdal_translate", "-of", "JPEG", warped_path, out_path)
    if options.background_factor != 1.0 and HAVE_PIL:
        img = Image.open(out_path)
        for Enhancer in (ImageEnhance.Color, ImageEnhance.Brightness, ImageEnhance.Contrast):
            img = Enhancer(img).enhance(options.background_factor)
        img.save(out_path)
    center_x = gt[0] + w / 2 + net.getLocationOffset()[0]
    center_y = gt[3] - h / 2 + net.getLocationOffset()[1]
    print('    <decal file="%s" centerX="%s" centerY="%s" width="%s" height="%s" layer="%d"/>' %
          (os.path.basename(out_path), center_x, center_y, w, h, options.layer), file=decals)
    for tpath in tif_paths:
        os.unlink(tpath)
    os.unlink(vrt_path)
    os.unlink(warped_path)
    for x, y, filename in tile_list:
        os.unlink(filename)


def worker(options, request, filename):
    if options.simulate:
        print(request, filename)
    else:
        urllib.urlretrieve(request, filename)
        if os.stat(filename).st_size < options.min_file_size:
            raise ValueError("small file")


def writeSettings(options, net, tile_list, zoom, decals):
    if net is None:
        print("Warning: No network given, will not try reprojection or writing a decal file.", file=sys.stderr)
    if options.reproject:
        reprojectTiles(options, tile_list, zoom, net, decals)
    else:
        for x, y, filename in tile_list:
            lat, lon = fromTileToLatLon(x, y, zoom)
            nw = net.convertLonLat2XY(lon, lat)
            lat, lon = fromTileToLatLon(x + 1, y + 1, zoom)
            se = net.convertLonLat2XY(lon, lat)
            print('    <decal file="%s" centerX="%s" centerY="%s" width="%s" height="%s" layer="%d"/>' %
                  (os.path.basename(filename), (nw[0] + se[0]) / 2, (nw[1] + se[1]) / 2,
                   se[0] - nw[0], nw[1] - se[1], options.layer), file=decals)


def zoomFromResolution(resolution):
    """Convert a meters-per-pixel resolution to an OSM zoom level (at equator)."""
    R = 6378137.0
    return int(round(math.log2(2 * math.pi * R / (256 * resolution))))


def effectiveZoom(options):
    """Return the zoom level to use, considering --zoom, --resolution, and --max-zoom."""
    if options.zoom is not None:
        return min(options.zoom, options.maxZoom)
    if options.resolution is not None:
        return min(zoomFromResolution(options.resolution), options.maxZoom)
    return None


def wmsTileURL(url, layer, x, y, zoom):
    bounds = webMercatorTileBounds(x, y, zoom)
    params = {
        "SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetMap",
        "LAYERS": layer, "STYLES": "", "SRS": "EPSG:3857",
        "BBOX": ",".join("%.6f" % bound for bound in bounds),
        "WIDTH": MERCATOR_RANGE, "HEIGHT": MERCATOR_RANGE, "FORMAT": "image/png",
    }
    scheme, authority, path, query, fragment = urlsplit(url)
    extra = [(key, value) for key, value in parse_qsl(query, keep_blank_values=True) if key.upper() not in params]
    return urlunsplit((scheme, authority, path, urlencode(extra + list(params.items())), fragment))


def downloadWMSTile(options, request, filename):
    if options.simulate:
        worker(options, request, filename)
        return
    # Some WMS servers return an XML exception with HTTP status 200.
    with TemporaryDirectory(dir=options.output_dir) as directory:
        tile = os.path.join(directory, "tile.png")
        worker(options, request, tile)
        with open(tile, "rb") as image:
            if os.fstat(image.fileno()).st_size < 20 or image.read(8) != b"\x89PNG\r\n\x1a\n":
                raise ValueError("WMS response is not a PNG image")
            # A truncated transfer can contain the PNG signature without its final IEND chunk.
            image.seek(-12, os.SEEK_END)
            if image.read(12) != b"\x00\x00\x00\x00IEND\xaeB\x60\x82":
                raise ValueError("WMS response is an incomplete PNG image")
        os.replace(tile, filename)


def writeWMSSettings(options, net, tile_list, zoom):
    filename = os.path.join(options.output_dir, options.decals_file)
    with TemporaryDirectory(dir=os.path.dirname(filename)) as directory:
        staged_settings = os.path.join(directory, os.path.basename(filename))
        with sumolib.openz(staged_settings, "w") as decals:
            sumolib.xml.writeHeader(decals, root="viewsettings", options=options)
            writeSettings(options, net, tile_list, zoom, decals)
            print("</viewsettings>", file=decals)
        os.replace(staged_settings, filename)


def retrieveOpenStreetMapTiles(options, west, south, east, north, decals, net, is_retina):
    # Both XYZ and WMS requests use the OpenStreetMap tile grid.
    fixed_zoom = effectiveZoom(options)
    if fixed_zoom is not None:
        zoom = fixed_zoom
        sx, sy = fromLatLonToTile(north, west, zoom)
        ex, ey = fromLatLonToTile(south, east, zoom)
    else:
        zoom = options.maxZoom + 1
        numTiles = options.tiles + 1
        while numTiles > options.tiles:
            zoom -= 1
            sx, sy = fromLatLonToTile(north, west, zoom)
            ex, ey = fromLatLonToTile(south, east, zoom)
            numTiles = (ex - sx + 1) * (ey - sy + 1)

    if options.user_agent:
        opener = urllib.build_opener()
        opener.addheaders = [('User-agent', options.user_agent)]
        urllib.install_opener(opener)

    wms_layer = getattr(options, "wms_layer", None)
    tile_list = []
    for x in range(sx, ex + 1):
        for y in range(sy, ey + 1):
            filename = os.path.join(options.output_dir, "%s%s_%s.png" % (options.prefix, x, y))
            if wms_layer is None:
                scale = '@2x' if is_retina and "cartodb" in options.url else ''
                request = "%s/%s/%s/%s%s.png" % (options.url, zoom, x, y, scale)
                worker(options, request, filename)
            else:
                request = wmsTileURL(options.url, wms_layer, x, y, zoom)
                downloadWMSTile(options, request, filename)
            tile_list.append((x, y, filename))
    if wms_layer is None:
        writeSettings(options, net, tile_list, zoom, decals)
    elif net is not None and not options.simulate:
        writeWMSSettings(options, net, tile_list, zoom)


def retrieveMapServerTiles(options, west, south, east, north, decals, net, pattern):
    fixed_zoom = effectiveZoom(options)
    if fixed_zoom is not None:
        zoom = fixed_zoom
        sx, sy = fromLatLonToTile(north, west, zoom)
        ex, ey = fromLatLonToTile(south, east, zoom)
    else:
        zoom = 20
        numTiles = options.tiles + 1
        while numTiles > options.tiles:
            zoom -= 1
            sx, sy = fromLatLonToTile(north, west, zoom)
            ex, ey = fromLatLonToTile(south, east, zoom)
            numTiles = (ex - sx + 1) * (ey - sy + 1)

    # opener = urllib.build_opener()
    # opener.addheaders = [('User-agent', 'Mozilla/5.0')]
    # urllib.install_opener(opener)

    if options.parallel_jobs != 0:
        original_sigint_handler = signal.signal(signal.SIGINT, signal.SIG_IGN)
        pool = Pool(options.parallel_jobs)
        signal.signal(signal.SIGINT, original_sigint_handler)

    futures = []
    tile_list = []
    for x in range(sx, ex + 1):
        for y in range(sy, ey + 1):
            request = options.url + pattern.format(z=zoom, y=y, x=x)
            suffix = ".png" if pattern.endswith(".png") else ".jpeg"
            filename = os.path.join(options.output_dir, "%s%s_%s%s" % (options.prefix, x, y, suffix))
            if options.parallel_jobs == 0:
                worker(options, request, filename)
            else:
                futures.append((x, y, pool.apply_async(worker, (options, request, filename))))
            tile_list.append((x, y, filename))
    for x, y, future in futures:
        future.get()
    writeSettings(options, net, tile_list, zoom, decals)


def get_options(args=None):
    optParser = sumolib.options.ArgumentParser()
    optParser.add_option("-p", "--prefix", category="output", default="tile", help="for output file")
    optParser.add_option("-b", "--bbox", category="input",
                         help="bounding box to retrieve in geo coordinates west,south,east,north")
    optParser.add_option("-t", "--tiles", type=int, default=1,
                         help="maximum number of tiles the output gets split into")
    optParser.add_option("-d", "--output-dir", category="output", default=".",
                         help="optional output directory (must already exist)")
    optParser.add_option("-s", "--decals-file", category="output",
                         default="settings.xml", help="name of decals settings file")
    optParser.add_option("-l", "--layer", type=int, default=0,
                         help="(int) layer at which the image will appear, default 0")
    optParser.add_option("-x", "--polygon", category="input", help="calculate bounding box from polygon data in file")
    optParser.add_option("-n", "--net", category="input", help="get bounding box from net file")
    optParser.add_option("-k", "--key", help="API key to use")
    optParser.add_option("-m", "--maptype", default="satellite",
                         help="map type (roadmap, satellite, hybrid, terrain)")
    optParser.add_option("-u", "--url", default="arcgis",
                         help="Download from the given tile server")
    optParser.add_option("--wms-layer", category="input",
                         help="request this WMS layer from the service URL in EPSG:3857")
    optParser.add_option("-a", "--user-agent",
                         help="user agent string to be used when downloading tiles")
    optParser.add_option("-f", "--min-file-size", type=int, default=3000,
                         help="maximum number of tiles the output gets split into")
    optParser.add_option("--simulate", action="store_true", default=False,
                         help="print download urls and filenames instead of requesting from tile server")
    optParser.add_option("-z", "--max-zoom", type=int, default=19, dest="maxZoom",
                         help="restrict maximum zoom level")
    optParser.add_option("--zoom", type=int, default=None,
                         help="use this zoom level directly (overrides --tiles based selection, capped by --max-zoom)")
    optParser.add_option("--resolution", type=float, default=None,
                         help="target resolution in meters per pixel; the closest zoom level is used "
                              "(overrides --tiles based selection, capped by --max-zoom)")
    optParser.add_option("-j", "--parallel-jobs", type=int, default=0,
                         help="Number of parallel jobs to run when downloading tiles. 0 means no parallelism.")
    optParser.add_option("-r", "--retina", action="store_true", default=False,
                         help="set 'true' for double resolution tiles (applies to cartodb only).")
    optParser.add_option("--reproject", action="store_true", default=False,
                         help="reproject tiles from EPSG:3857 (Web Mercator) to the network projection")
    optParser.add_option("--crop-margin",
                         help="when using --reproject, shrink the output image by this many meters on each side "
                              "(either one value or west,south,east,north)")
    optParser.add_option("--background-factor", type=float, default=1.0,
                         help="reduce saturation, brightness and contrast of the reprojected image by "
                              "this factor (requires Pillow); 1.0 is unchanged, 0.8 looks fine.")

    URL_SHORTCUTS = {
        "arcgis": "https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile",
        "mapquest": "https://www.mapquestapi.com/staticmap/v5/map",
        "google": "https://maps.googleapis.com/maps/api/staticmap",
        "berlin": "https://tiles.codefor.de/berlin/geoportal/luftbilder/2025-dop20rgb/",
        "osm": "https://tile.openstreetmap.org",
        "osm_hot": "https://a.tile.openstreetmap.fr/hot",
        "cartodb_dark": "https://cartodb-basemaps-a.global.ssl.fastly.net/dark_nolabels/",
        "cartodb_light_all": "https://cartodb-basemaps-a.global.ssl.fastly.net/light_all/",
        "cartodb_dark_all": "https://cartodb-basemaps-a.global.ssl.fastly.net/dark_all/",
        "cartodb_light_nolabels": "https://cartodb-basemaps-a.global.ssl.fastly.net/light_nolabels/",
        "cartodb_light_only_labels": "https://cartodb-basemaps-a.global.ssl.fastly.net/light_only_labels/",
        "cartodb_dark_nolabels": "https://cartodb-basemaps-a.global.ssl.fastly.net/dark_nolabels/",
        "cartodb_dark_only_labels": "https://cartodb-basemaps-a.global.ssl.fastly.net/dark_only_labels/"
    }
    options = optParser.parse_args(args=args)
    if not options.bbox and not options.net and not options.polygon:
        optParser.error("At least one of 'bbox' and 'net' and 'polygon' has to be set.")
    if options.wms_layer is not None:
        if not options.wms_layer.strip() or options.url.lower() in URL_SHORTCUTS:
            optParser.error("--wms-layer requires a layer name and an explicit WMS service URL.")
        if options.tiles < 1:
            optParser.error("--tiles must be positive for WMS requests.")
    options.url = URL_SHORTCUTS.get(options.url.lower(), options.url)
    if not options.url.startswith("http"):
        options.url = "https://" + options.url
    if options.bbox:
        west, south, east, north = [float(v) for v in options.bbox.split(',')]
        if south > north or west > east:
            optParser.error("Invalid geocoordinates in bbox.")
    if options.reproject and not HAVE_GDAL:
        print("Warning: --reproject requested but the GDAL binaries are not available, "
              "falling back to unprojected tiles.", file=sys.stderr)
        options.reproject = False
    return options


def get(args=None):
    options = get_options(args)
    if options.polygon:
        west = 1e400
        south = 1e400
        east = -1e400
        north = -1e400
        for area in sumolib.output.parse_fast(options.polygon, 'poly', ['shape']):
            coordList = [tuple(map(float, x.split(',')))
                         for x in area.shape.split()]
            for point in coordList:
                west = min(point[0], west)
                south = min(point[1], south)
                east = max(point[0], east)
                north = max(point[1], north)
    if options.bbox:
        west, south, east, north = [float(v) for v in options.bbox.split(',')]
    net = None
    if options.net:
        net = sumolib.net.readNet(options.net)
        bboxNet = net.getBBoxXY()
        offset = (bboxNet[1][0] - bboxNet[0][0]) / options.tiles
        west, south = net.convertXY2LonLat(*bboxNet[0])
        east, north = net.convertXY2LonLat(*bboxNet[1])

    if options.wms_layer is not None:
        retrieveOpenStreetMapTiles(options, west, south, east, north, None, net, False)
        return

    prefix = os.path.join(options.output_dir, options.prefix)
    mapQuest = "mapquest" in options.url
    with sumolib.openz(os.path.join(options.output_dir, options.decals_file), "w") as decals:
        sumolib.xml.writeHeader(decals, root="viewsettings", options=options)
        if "MapServer" in options.url or "berlin" in options.url:
            pattern = "/{z}/{x}/{y}.png" if "berlin" in options.url else "/{z}/{y}/{x}"
            retrieveMapServerTiles(options, west, south, east, north, decals, net, pattern)
        elif "openstreetmap" in options.url or "geofabrik" in options.url or "cartodb" in options.url:
            retrieveOpenStreetMapTiles(options, west, south, east, north, decals, net, options.retina)
        else:
            b = west
            for i in range(options.tiles):
                e = b + (east - west) / options.tiles
                c, z, w, h = getZoomWidthHeight(south, b, north, e, 2560 if mapQuest else 640)
                if mapQuest:
                    size = "size=%d,%d" % (w, h)
                    maptype = 'imagetype=png&type=' + MAPQUEST_TYPES[options.maptype]
                else:
                    size = "size=%dx%d" % (w, h)
                    maptype = 'maptype=' + options.maptype
                request = ("%s?%s&center=%.6f,%.6f&zoom=%s&%s&key=%s" %
                           (options.url, size, c[0], c[1], z, maptype, options.key))
                # print(request)
                filename = os.path.join(options.output_dir, "%s%s.png" % (prefix, i))
                urllib.urlretrieve(request, filename)
                if os.stat(filename).st_size < options.min_file_size:
                    raise ValueError("small file")
                if net is not None:
                    print('    <decal file="%s" centerX="%s" centerY="%s" width="%s" height="%s" layer="%d"/>' %
                          (os.path.basename(filename),
                           bboxNet[0][0] + (i + 0.5) * offset, (bboxNet[0][1] + bboxNet[1][1]) / 2,
                           offset, bboxNet[1][1] - bboxNet[0][1], options.layer), file=decals)
                b = e
        print("</viewsettings>", file=decals)


if __name__ == "__main__":
    try:
        get()
    except urlerror as e:
        print("Error: Tile server returned %s." % e, file=sys.stderr)
        if e.code == 403:
            print(" Maybe an API key is required.", file=sys.stderr)
    except ValueError as e:
        print("Error: Tile server returned %s." % e, file=sys.stderr)
