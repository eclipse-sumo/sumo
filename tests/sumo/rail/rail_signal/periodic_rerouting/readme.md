The first routing update happens inside the train's braking distance to the near signal. The train can take a faster branch after the safe signal. An optional stop in the protected prefix verifies that the reroute retains its original route occurrence.

Regenerate the network from this directory.

```sh
netconvert -n guard.nod.xml -e guard.edg.xml --no-turnarounds --no-internal-links -o net.net.xml
```

Both variants add a second rail lane to beforeSlow and connect beforeChoice to the added lane. The shorter_lane variant gives the new lane a length of 8 m and moves the controlled connection from beforeSlow to that lane. The mixed_signal variant keeps the controlled connection on the original lane and gives the new lane an uncontrolled connection to afterSafe. Adjust the safe junction's incoming lane list in each variant. In mixed_signal add the new link to the junction's request table.
