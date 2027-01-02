Each train runs on its own track. This lets the test isolate scheduled waits from shared-track occupancy. The control constrains train t1 at the second signal on its route while train t0 waits for it at the first signal.

Regenerate the network with this command from this directory.

```sh
netconvert -n input_nodes.nod.xml -e input_edges.edg.xml --no-turnarounds -o input_net.net.xml
```
