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
import base64
import hashlib
import math
import os
import sys
import json
import shutil
import subprocess
from multiprocessing.pool import Pool
import signal

try:
    # python3
    import urllib.request as urllib
    from urllib.error import HTTPError as urlerror
    from urllib.parse import urlencode, urlsplit
except ImportError:
    import urllib
    from urllib import urlencode
    from urllib2 import HTTPError as urlerror
    from urlparse import urlsplit
try:
    from PIL import Image, ImageEnhance
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

HAVE_GDAL = shutil.which("gdalwarp") is not None and shutil.which("gdal_translate") is not None

import sumolib  # noqa

MERCATOR_RANGE = 256
MAX_TILE_SIZE = 640
APPLE_MIN_TILE_SIZE = 50
MAPQUEST_TYPES = {"roadmap": "map", "satellite": "sat", "hybrid": "hyb", "terrain": "sat"}
APPLE_TYPES = {
    "roadmap": "standard",
    "standard": "standard",
    "mutedStandard": "mutedStandard",
    "satellite": "satellite",
    "hybrid": "hybrid",
    "terrain": "standard",
}


def fromLatLonToPoint(lat, lon):
    # inspired by https://stackoverflow.com/questions/12507274/how-to-get-bounds-of-a-google-static-map
    x = lon * MERCATOR_RANGE / 360
    siny = math.sin(math.radians(lat))
    y = 0.5 * math.log((1 + siny) / (1 - siny)) * -MERCATOR_RANGE / (2 * math.pi)
    return x, y


def fromPointYToLat(y):
    return math.degrees(math.atan(math.sinh(-2.0 * math.pi * y / MERCATOR_RANGE)))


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


def reprojectTiles(options, tile_list, zoom, net, decals):
    """Merge downloaded tiles and reproject from EPSG:3857 to the network projection."""
    R = 6378137.0  # Web Mercator radius
    tile_size_m = 2 * math.pi * R / (2 ** zoom)
    # Assign EPSG:3857 bounds to each tile and write a georeferenced copy
    tif_paths = []
    for x, y, filename in tile_list:
        x_min = -math.pi * R + x * tile_size_m
        y_max = math.pi * R - y * tile_size_m
        tpath = os.path.join(options.output_dir, "%s_%d_%d.tif" % (options.prefix, x, y))
        gdalCmd("gdal_translate", "-a_srs", "EPSG:3857", "-a_ullr",
                x_min, y_max, x_min + tile_size_m, y_max - tile_size_m, filename, tpath)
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


def retrieveOpenStreetMapTiles(options, west, south, east, north, decals, net, is_retina):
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

    tile_list = []
    for x in range(sx, ex + 1):
        for y in range(sy, ey + 1):
            scale = '@2x' if is_retina and "cartodb" in options.url else ''
            request = "%s/%s/%s/%s%s.png" % (options.url, zoom, x, y, scale)

            filename = os.path.join(options.output_dir, "%s%s_%s.png" % (options.prefix, x, y))
            worker(options, request, filename)
            tile_list.append((x, y, filename))
    writeSettings(options, net, tile_list, zoom, decals)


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


def _derToP1363(der_sig, coord_len=32):
    """Convert an ASN.1 DER-encoded ECDSA signature to fixed-width raw (r || s) bytes."""
    if len(der_sig) < 8 or der_sig[0] != 0x30:
        raise RuntimeError("Invalid DER ECDSA signature.")
    idx = 2
    if der_sig[1] & 0x80:
        idx = 2 + (der_sig[1] & 0x7F)
    coords = []
    for _ in range(2):
        if idx + 2 > len(der_sig) or der_sig[idx] != 0x02:
            raise RuntimeError("Invalid DER ECDSA signature.")
        clen = der_sig[idx + 1]
        idx += 2
        if idx + clen > len(der_sig):
            raise RuntimeError("Invalid DER ECDSA signature.")
        val = int.from_bytes(der_sig[idx:idx + clen], "big")
        if val.bit_length() > coord_len * 8:
            raise RuntimeError("Apple Maps signing requires an ES256 (P-256 / secp256r1) private key.")
        coords.append(val.to_bytes(coord_len, "big"))
        idx += clen
    if idx != len(der_sig):
        raise RuntimeError("Invalid DER ECDSA signature.")
    return coords[0] + coords[1]


def _loadAppleSigner(key_path):
    """Return a callable that signs a UTF-8 snapshot path with ES256 and returns a Base64URL signature."""
    with open(key_path, "rb") as key_file:
        key_bytes = key_file.read()

    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

        private_key = serialization.load_pem_private_key(key_bytes, password=None)
        if not isinstance(private_key, ec.EllipticCurvePrivateKey) or private_key.curve.name != "secp256r1":
            raise RuntimeError("Apple Maps signing requires an ES256 (P-256 / secp256r1) private key.")

        def sign_with_cryptography(complete_path):
            der_sig = private_key.sign(complete_path.encode("utf-8"), ec.ECDSA(hashes.SHA256()))
            r, s = decode_dss_signature(der_sig)
            raw_sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
            return base64.urlsafe_b64encode(raw_sig).rstrip(b"=").decode("ascii")

        return sign_with_cryptography
    except ImportError:
        pass

    try:
        from ecdsa import NIST256p, SigningKey
        from ecdsa.util import sigencode_string

        signing_key = SigningKey.from_pem(key_bytes, hashfunc=hashlib.sha256)
        if signing_key.curve != NIST256p:
            raise RuntimeError("Apple Maps signing requires an ES256 (P-256 / secp256r1) private key.")

        def sign_with_ecdsa(complete_path):
            raw_sig = signing_key.sign(
                complete_path.encode("utf-8"),
                hashfunc=hashlib.sha256,
                sigencode=sigencode_string,
            )
            return base64.urlsafe_b64encode(raw_sig).rstrip(b"=").decode("ascii")

        return sign_with_ecdsa
    except ImportError:
        pass

    openssl = shutil.which("openssl")
    if openssl is not None:
        def sign_with_openssl(complete_path):
            try:
                der_sig = subprocess.check_output(
                    [openssl, "dgst", "-sha256", "-sign", key_path],
                    input=complete_path.encode("utf-8"),
                    stderr=subprocess.PIPE,
                )
            except subprocess.CalledProcessError as exc:
                msg = exc.stderr.decode("utf-8", errors="replace").strip()
                raise RuntimeError("OpenSSL failed to sign Apple Maps request: %s" % msg)
            raw_sig = _derToP1363(der_sig, 32)
            return base64.urlsafe_b64encode(raw_sig).rstrip(b"=").decode("ascii")

        return sign_with_openssl

    raise RuntimeError(
        "Apple Maps URL signing requires the 'cryptography' or 'ecdsa' Python package "
        "(or 'openssl' in PATH), or pass an Apple Maps token via --key."
    )


def _appleGridDimensions(total_w, total_h, options):
    fixed_zoom = effectiveZoom(options)
    if fixed_zoom is not None:
        zoom = max(3, min(fixed_zoom, 20))
        scale = 2 ** zoom
        nx = max(1, int(math.ceil(total_w * scale / MAX_TILE_SIZE)))
        ny = max(1, int(math.ceil(total_h * scale / MAX_TILE_SIZE)))
        return nx, ny
    max_tiles = max(1, options.tiles)
    best = None
    for cand_nx in range(1, max_tiles + 1):
        cand_ny = min(max_tiles // cand_nx, max(1, int(math.ceil(total_h * cand_nx / total_w))))
        cell_scale = max(total_w / cand_nx, total_h / cand_ny)
        key = (cell_scale, cand_nx * cand_ny)
        if best is None or key < best[0]:
            best = (key, cand_nx, cand_ny)
    return best[1], best[2]


def retrieveAppleMapsTiles(options, west, south, east, north, decals, net):
    if options.reproject:
        print("Warning: --reproject is not supported for Apple Maps snapshots, "
              "falling back to unprojected tiles.", file=sys.stderr)
    sw_x, sw_y = fromLatLonToPoint(south, west)
    ne_x, ne_y = fromLatLonToPoint(north, east)
    total_w = ne_x - sw_x
    total_h = sw_y - ne_y
    if total_w <= 0 or total_h <= 0:
        raise RuntimeError("Invalid bounding box for Apple Maps: non-positive extent.")

    nx, ny = _appleGridDimensions(total_w, total_h, options)
    cell_w = total_w / nx
    cell_h = total_h / ny

    if options.user_agent:
        opener = urllib.build_opener()
        opener.addheaders = [('User-agent', options.user_agent)]
        urllib.install_opener(opener)

    signer = _loadAppleSigner(options.key) if options.team_id else None
    parsed = urlsplit(options.url)
    base = "%s://%s" % (parsed.scheme, parsed.netloc)
    path = parsed.path if parsed.path and parsed.path != "/" else "/api/v1/snapshot"
    maptype = APPLE_TYPES[options.maptype]

    for ix in range(nx):
        for iy in range(ny):
            c_min_x = sw_x + ix * cell_w
            c_max_x = c_min_x + cell_w
            c_min_y = ne_y + iy * cell_h
            c_max_y = c_min_y + cell_h

            if cell_w >= cell_h:
                w = MAX_TILE_SIZE
                h = max(APPLE_MIN_TILE_SIZE, min(MAX_TILE_SIZE, int(round(MAX_TILE_SIZE * cell_h / cell_w))))
            else:
                h = MAX_TILE_SIZE
                w = max(APPLE_MIN_TILE_SIZE, min(MAX_TILE_SIZE, int(round(MAX_TILE_SIZE * cell_w / cell_h))))

            eff_w = max(cell_w, cell_h * w / h)
            eff_h = max(cell_h, cell_w * h / w)
            mid_x = (c_min_x + c_max_x) / 2.0
            mid_y = (c_min_y + c_max_y) / 2.0
            eff_west = (mid_x - eff_w / 2.0) * 360.0 / MERCATOR_RANGE
            eff_east = (mid_x + eff_w / 2.0) * 360.0 / MERCATOR_RANGE
            eff_north = fromPointYToLat(mid_y - eff_h / 2.0)
            eff_south = fromPointYToLat(mid_y + eff_h / 2.0)
            center_lat = (eff_north + eff_south) / 2.0
            center_lon = (eff_west + eff_east) / 2.0
            lat_span = eff_north - eff_south
            lon_span = eff_east - eff_west
            if not (0 < lat_span < 90 and 0 < lon_span < 180):
                raise RuntimeError(
                    "Tile span %.6f,%.6f exceeds Apple Maps limits (lat < 90, lon < 180); increase --tiles." %
                    (lat_span, lon_span)
                )

            params = [
                ("center", "%.6f,%.6f" % (center_lat, center_lon)),
                ("spn", "%.6f,%.6f" % (lat_span, lon_span)),
                ("size", "%dx%d" % (w, h)),
                ("t", maptype),
            ]
            if options.retina:
                params.append(("scale", "2"))
            if signer is not None:
                params.append(("teamId", options.team_id))
                params.append(("keyId", options.key_id))
                complete_path = "%s?%s" % (path, urlencode(params))
                request = "%s%s&signature=%s" % (base, complete_path, signer(complete_path))
            else:
                params.append(("token", options.key))
                request = "%s%s?%s" % (base, path, urlencode(params))

            filename = os.path.join(options.output_dir, "%s%d_%d.png" % (options.prefix, ix, iy))
            worker(options, request, filename)
            if net is not None:
                nw = net.convertLonLat2XY(eff_west, eff_north)
                se = net.convertLonLat2XY(eff_east, eff_south)
                print('    <decal file="%s" centerX="%s" centerY="%s" width="%s" height="%s" layer="%d"/>' %
                      (os.path.basename(filename), (nw[0] + se[0]) / 2, (nw[1] + se[1]) / 2,
                       se[0] - nw[0], nw[1] - se[1], options.layer), file=decals)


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
    optParser.add_option("-k", "--key",
                         help="API key, Apple Maps token, or path to Apple private key (.p8) file")
    optParser.add_option("--team-id", help="Apple Developer Team ID for signed Apple Maps requests")
    optParser.add_option("--key-id", help="Apple MapKit JS Key ID for signed Apple Maps requests")
    optParser.add_option("-m", "--maptype", default="satellite",
                         help="map type (roadmap, satellite, hybrid, terrain; apple also accepts "
                              "standard, mutedStandard)")
    optParser.add_option("-u", "--url", default="arcgis",
                         help="Download from the given tile server")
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
                         help="set 'true' for double resolution tiles (applies to cartodb and apple only).")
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
        "apple": "https://snapshot.apple-mapkit.com/api/v1/snapshot",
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
    options.url = URL_SHORTCUTS.get(options.url.lower(), options.url)
    if not options.url.startswith("http"):
        options.url = "https://" + options.url
    if options.bbox:
        west, south, east, north = [float(v) for v in options.bbox.split(',')]
        if south > north or west > east:
            optParser.error("Invalid geocoordinates in bbox.")
    if bool(options.team_id) != bool(options.key_id):
        optParser.error("Both --team-id and --key-id must be set together.")
    if "apple-mapkit" in options.url:
        if options.maptype not in APPLE_TYPES:
            optParser.error("Unsupported Apple Maps maptype '%s'. Choose from: %s." %
                            (options.maptype, ", ".join(sorted(APPLE_TYPES))))
        if not options.key:
            optParser.error("Apple Maps requires --key (a Maps token, or a .p8 private key file "
                            "with --team-id and --key-id).")
        if not options.team_id and options.key.lower().endswith((".p8", ".pem")):
            optParser.error("Signing Apple Maps requests with a private key file requires --team-id and --key-id.")
        if options.team_id and not os.path.isfile(options.key):
            optParser.error("Apple Maps private key file '%s' does not exist." % options.key)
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

    prefix = os.path.join(options.output_dir, options.prefix)
    mapQuest = "mapquest" in options.url
    with sumolib.openz(os.path.join(options.output_dir, options.decals_file), "w") as decals:
        sumolib.xml.writeHeader(decals, root="viewsettings", options=options)
        if "MapServer" in options.url or "berlin" in options.url:
            pattern = "/{z}/{x}/{y}.png" if "berlin" in options.url else "/{z}/{y}/{x}"
            retrieveMapServerTiles(options, west, south, east, north, decals, net, pattern)
        elif "openstreetmap" in options.url or "geofabrik" in options.url or "cartodb" in options.url:
            retrieveOpenStreetMapTiles(options, west, south, east, north, decals, net, options.retina)
        elif "apple-mapkit" in options.url:
            retrieveAppleMapsTiles(options, west, south, east, north, decals, net)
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
        if e.code == 401:
            print(" Maybe the API key, token, or signature is invalid.", file=sys.stderr)
        elif e.code == 403:
            print(" Maybe an API key is required.", file=sys.stderr)
    except ValueError as e:
        print("Error: Tile server returned %s." % e, file=sys.stderr)
    except RuntimeError as e:
        sys.exit("Error: %s" % e)
