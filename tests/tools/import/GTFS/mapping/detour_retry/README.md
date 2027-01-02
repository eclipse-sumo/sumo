Regenerate the network with this command.

```text
netconvert -n input_nodes.nod.xml -e input_edges.edg.xml -o net.net.xml --proj.utm --no-turnarounds --no-internal-links
```

The two trips share the same stop coordinates. The imported middle stop forces a
detour for both trips. The stop patch keeps that position for the first trip. The
retry should map the second trip to the direct road and keep all three stops.
