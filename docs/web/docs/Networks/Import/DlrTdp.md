---
title: DLR-TDP
---

The DLR-TDP importer reads the unsplit network files that Elmar's tools generate from Navteq GDF databases. Pass their common filename prefix to **--dlr-tdp-prefix** {{DT_FILE}} or **--dlr-tdp** {{DT_FILE}}. Existing scripts and configurations can still use the `dlr-navteq` option names.

```
netconvert --dlr-tdp=berlin_ --output-file=MySUMOFile.net.xml
```

# Format
The DLR-TDP format encodes geometries in a tabular structure with the following columns separated by tabs `\t`:

| Column index | Meaning                                    |
|--------------|--------------------------------------------|
| 1            | Geometry feature ID                        |
| 2            | City                                       |
| 3            | Type                                       |
| 4            | Name                                       |
| 5            | X value of the first geometry point        |
| 6            | Y value of the first geometry point        |
| ...          |                                            |
| 5 + 2n       | X value of the nth geometry point          |
| 6 + 2n       | Y value of the nth geometry point          |

The X and Y values can be supplied in geographic coordinates and will be projected during the import.
