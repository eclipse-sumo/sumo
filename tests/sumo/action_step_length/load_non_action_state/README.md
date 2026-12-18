Run these commands in the fixture directory to regenerate the network and checkpoint. The checkpoint contains outstanding junction approaches at 4.4 s, between 2 s vehicle action steps.

```sh
netconvert -n own.nod.xml -e own.edg.xml -x own.con.xml -o net.net.xml \
    --tls.cycle.time 20 --tls.default-type static --no-turnarounds
sumo -n net.net.xml -r own.rou.xml --step-length 0.2 --step-method.ballistic \
    --save-state.times 4.4 --save-state.files input_state.xml -e 5
```
