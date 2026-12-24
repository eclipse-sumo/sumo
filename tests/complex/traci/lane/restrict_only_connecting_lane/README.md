The two approach lanes initially allow all vehicle classes. Only the right lane connects to the short branch. Generate the input network from these plain XML files.

```sh
netconvert -n input_nodes.nod.xml -e input_edges.edg.xml -x input_connections.con.xml --no-turnarounds --no-internal-links --write-metadata false -o input_net.net.xml
```
