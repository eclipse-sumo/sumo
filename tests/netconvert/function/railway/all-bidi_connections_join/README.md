The loaded network connects the two lanes of `a` to `north` and the two lanes of `b` to `main`. Joining parallel tracks orders the forward lanes as `b+a` and the reverse lanes as `-a+-b`. Generate the input network from the plain XML sources with this command.

```sh
netconvert -n input_nodes.nod.xml -e input_edges.edg.xml -x input_connections.con.xml --no-turnarounds --no-internal-links --write-metadata false -o input_net.net.xml
```
