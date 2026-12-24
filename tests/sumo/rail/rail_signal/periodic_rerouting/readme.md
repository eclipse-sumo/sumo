The first routing update happens inside the train's braking distance to the near signal. Consequently, the train keeps its protected prefix and takes a faster branch after the safe signal. Meanwhile, the `prefix_stop` variant places a scheduled stop in the protected prefix to verify that rerouting retains the stop's original route occurrence.

Regenerate the base network and the two multi-lane variants from this directory:

```sh
netconvert -n guard.nod.xml -e guard.edg.xml --no-turnarounds --no-internal-links -o net.net.xml
netconvert -c mixed_signal/net.netccfg
netconvert -c shorter_lane/net.netccfg
```

After running `netconvert -c shorter_lane/net.netccfg`, set `length="8.00"` on lane `beforeSlow_1` in `shorter_lane/net.net.xml` so the two rail lanes on `beforeSlow` have unequal lengths.
