The loaded network connects `approach` to `main` for regular trains and leaves `branch` disconnected. The conversion splits the curved approach after the reverse tracks are added. Both tracks at the second junction initially point towards it. The third junction can gain a connection between the west and northeast tracks while retaining the existing `incoming` to `west` connection. Generate the input network from the plain XML sources with this command.

```sh
netconvert -n input_nodes.nod.xml -e input_edges.edg.xml -x input_connections.con.xml --no-turnarounds --no-internal-links --write-metadata false -o input_net.net.xml
```
