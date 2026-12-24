The conversion removes geometry nodes from the first rail fan and joins the two junctions in the second. Each approach has a loaded connection to one branch. Generate the input network from the plain XML sources with this command.

```sh
netconvert -n input_nodes.nod.xml -e input_edges.edg.xml -x input_connections.con.xml --no-turnarounds --no-internal-links --write-metadata false -o input_net.net.xml
```
