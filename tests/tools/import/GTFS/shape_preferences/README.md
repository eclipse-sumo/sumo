The two corridors share their first and last edges. The three bus trips have the same stops and relative schedule. One shape follows the longer corridor, one follows the shorter corridor, and one trip has no shape.

Regenerate the SUMO network from the included inputs with this command.

```sh
netconvert --node-files diamond.nod.xml --edge-files diamond.edg.xml --proj.utm --no-internal-links --no-turnarounds --junctions.corner-detail 0 --output-file net.net.xml
```

The multi-feed case swaps the two shape identifiers in a copy of the base archive. A third copy omits the shape table. All three archives reuse the trip and stop IDs.
