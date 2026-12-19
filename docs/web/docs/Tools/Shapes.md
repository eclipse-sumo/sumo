---
title: Shapes
---

Run these commands from the SUMO root directory.

# circlePolygon.py

Generate circular polygons with custom radius, and number of vertices.

```shell
python tools/shapes/circlePolygon.py --radius 100 --corners 10 0,0 100,100,10,4
```

Each polygon is specified as `X,Y[,RADIUS[,NUMVERTICES]]`. The `--radius` and `--corners` options supply defaults for omitted values.

# CSV2polyconvertXML.py

Converts a semicolon-separated CSV file with POIs to an XML file that POLYCONVERT can read.

```
python tools/shapes/CSV2polyconvertXML.py <CSV_FILE> <OUTPUT_FILE> <VALUENAME>[,<VALUENAME>]*
```

- <CSV_FILE\>: CSV document to be converted
- <OUTPUT_FILE\>: POIs compatible with POLYCONVERT

# pois2inductionLoops.py

Converts a PoIs within a given PoI-file which are located on lanes into
induction loop detectors. Each PoI is replicated to cover all lanes of
the road. The detectors are named "<POINAME\>__l<LANE_INDEX\>".

The [archived converter]({{Source}}tools/purgatory/pois2inductionLoops.py) uses the former `sumolib.poi` API. Its original usage is documented in the script.

# poi_alongRoads.py

Spatial distribute of POIs along given edges on a given network.

So far POIs are situated in the middle on all edges without regard to
the type of the edge (street, junction). Edges may be given in arbitrary
order, connected edges are found automatically. Therefore: crossing
chains of connected edges are not allowed -\> this needs two different
runs of this script. Output is written in file 'pois.add.xml'

```
python tools/shapes/poi_alongRoads.py <NET> <EDGE_ID>[,<EDGE_ID>]* <DISTANCE>
```

- <NET\>: The net to use for retrieving the geometry
- <EDGE_ID\>\[,<EDGE_ID\>\]\*: The edges to go along
- <DISTANCE\>: Distance between PoIs

Edges are separated with comma and without spaces in between. The
distance between POIs may be any positive real number PoIs are stored
with type="default", color="1,0,0", and layer="0".

# poi_at_stops.py

Generates a POI at the midpoint of each bus stop.

```shell
python tools/shapes/poi_at_stops.py <NET> <STOPS>
```

- `<NET>` is a georeferenced SUMO network.
- `<STOPS>` is an additional file containing `busStop` elements.

The script writes geographic coordinates to `pois.add.xml` and places the POIs on layer 100.

# poi_atTLS.py

Generates POIs for traffic-light-controlled junctions in a SUMO network.

```shell
python tools/shapes/poi_atTLS.py <NET> [join]
```

The script writes one POI per controlled junction to `pois.add.xml` by default. Pass `join` to write one POI per traffic light at the mean position of the junctions it controls.

The POIs use `type="default"`, `color="1,0,0"`, and `layer="0"`.

# poly2edgedata.py

Transform polygons with params into edgedata with attributes.
For each polygon a unique edge is selected that gives the best geometrical match.

```
python tools/shapes/poly2edgedata.py <POLYGONS> -n NETFILE -o OUTPUT_EDGEDATA
```

Further options:

- **--split-attributes** and **--nosplit-attributes** support the use case where a single polygon applies to both directions of a road and related data must be split for the forward and reverse edge (i.e. traffic counts).
- **--filter ATTR,MIN,MAX** supports filtering out polygons where ATTR is not in range [MIN,MAX]
- **--radius**: maximum matching radius (default 20)
- **--min-length**: avoid matching to short edges (default 10)
- **--angle-tolerance**: avoid matching if edge and shape angle are too different (default 20 degrees)

!!! note
    polygons can be obtained from OSM, shapefiles or geojson with the help of [polyconvert](../polyconvert.md)

## patches
Option **--patchfile** loads instructions to modify the matching in special cases.
The following syntax is supported in the patch file (one patch per line):

```
# lines starting with '#' are ignored as comments
# rev overrides the reverse edge of EDGEID to be REVEDGEID
rev EDGEID REVEDGEID
# edg overrides the edge to assign for POLYID to be EDGEID
edg POLYID EDGEID
# dat overrides the data attribute ATTR for POLYID to take on value VALUE
dat POLYID ATTR VALUE
```

any ID or VALUE may bet set to 'None' to signify that

- a reverse edge should not be assigned
- a polygon should not be mapped
- data should be ignored
