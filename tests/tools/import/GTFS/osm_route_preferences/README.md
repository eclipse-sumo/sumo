Generate this network with netconvert from the three plain XML files in this directory.

```sh
netconvert -n diamond.nod.xml -e diamond.edg.xml -x diamond.con.xml \
    --no-internal-links --no-turnarounds --offset.disable-normalization \
    --junctions.corner-detail 0 -o net.net.xml
```

The GTFS feed contains one bus trip and one trolleybus trip with the same endpoints. Its two stop coordinates are the WGS84 positions for (500025, 5700000) and (500275, 5700000) in UTM zone 32N. The supplied stop intervals are 19 to 31 m on start_0 and 69 to 81 m on end_0.
