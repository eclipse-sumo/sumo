---
title: DlrNavteq
---

The DLR-Navteq importer reads Navteq's GDF databases converted using
Elmar's tools. The importer reads unsplitted network versions. The
option for reading them is **--dlr-navteq-prefix** {{DT_FILE}} or **--dlr-navteq** {{DT_FILE}} for short. Please note that the prefix
must be given only, example:

```
netconvert --dlr-navteq=berlin_ --output-file=MySUMOFile.net.xml
```

# Vehicle permissions

Use **--type-files** {{DT_FILE}} to supply a vehicle permission typemap. Each type ID joins the `VEHICLE_TYPE` and `FORM_OF_WAY` column values with an underscore. Copy both values as written, including leading zeroes. For example, save this rule as `permissions.typ.xml` to allow bicycles and mopeds on links with vehicle mask `1000000000` and form of way `1`.

```xml
<types>
    <type id="1000000000_1" allow="bicycle moped"/>
</types>
```

```sh
netconvert --dlr-navteq-prefix=elmar --type-files=permissions.typ.xml --output-file=network.net.xml
```

A matching rule supplies the complete permission set for the link. The same type ID can occur on both a ferry and a road, so check which links each rule covers. Links with no matching type use the built-in vehicle mask, pedestrian area, and ferry rules.

# Format
The DLR-Navteq format encodes geometries in a tabular structure with the following columns separated by tabs `\t`:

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
