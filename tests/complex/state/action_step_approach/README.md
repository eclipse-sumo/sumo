The shared state runner saves at 4.4 s, between 2 s vehicle action steps. The checkpoint contains pending junction approaches. A second simulation loads it and records the resumed trajectories.

Run this command in the fixture directory to regenerate the network.

```sh
netconvert -n own.nod.xml -e own.edg.xml -x own.con.xml -o net.net.xml \
    --tls.cycle.time 20 --tls.default-type static --no-turnarounds
```
