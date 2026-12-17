Generate the network with the plain node, edge, and connection files.

```sh
netconvert -n input_nodes.nod.xml -e input_edges.edg.xml -x input_connections.con.xml --no-turnarounds --write-metadata false -o input_net.net.xml
```

The passenger and bus connections to `end` use different internal edges.
The path through `spur` costs more than the passenger turn and less than the bus turn.
