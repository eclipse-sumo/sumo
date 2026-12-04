---
title: Change GUI State
---

# Command 0xcc: Change GUI State

|  ubyte   | string  |       ubyte       | <value_type\> |
| :------: | :-----: | :---------------: | :----------: |
| Variable | View ID | Type of the value |  New Value   |

Changes the simulation visualization. The view id that must be supplied
is usually something like "View \#0", where the last digit counts the
open (sub-)windows in the simulation GUI. The id is shown in the view
title-bar when un-maximizing the view subwindow (this happens
automatically when [opening a new view](../sumo-gui.md#multiple_views)).

Because it is possible to change different values, the number of
parameter to supply and their types differ between commands. The
following values can be changed, the parameter(s) which must be given
are also shown in the table.

<center>**Overview Changeable GUI Variables**</center>

| Variable             | ValueType                    | Description                                                                                                                                                                                                       | [Python Method](../TraCI/Interfacing_TraCI_from_Python.md)                  |
| -------------------- | ---------------------------- | -------------------------------------------------------------------- | ------------------------------------------ |
| zoom (0xa0)          | double                       | Sets the current zoom level in %           | [setZoom](https://sumo.dlr.de/pydoc/traci/_gui.html#GuiDomain.setZoom)    |
| offset (0xa1)        | 2D-position (double, double) | Moves the center of the visible network to the given position   | [setOffset](https://sumo.dlr.de/pydoc/traci/_gui.html#GuiDomain.setOffset)       |
| schema (0xa2)        | string     | Sets the visualization scheme (e.g. "standard")    | [setSchema](https://sumo.dlr.de/pydoc/traci/_gui.html#GuiDomain.setSchema)       |
| boundary (0xa3)      | 2D-polygon (length 2)        | Sets the boundary of the visible network. If the window has a different aspect ratio than the given boundary, the view is expanded along one axis to meet the window aspect ratio and contain the given boundary. | [setBoundary](https://sumo.dlr.de/pydoc/traci/_gui.html#GuiDomain.setBoundary)   |
| screenshot (0xa5)    | filename (string)            | Save a screenshot to the given file    | [screenshot](https://sumo.dlr.de/pydoc/traci/_gui.html#GuiDomain.screenshot)  |
| track vehicle (0xa6) | vehicle ID (string)     | tracks the given vehicle in the GUI  | [trackVehicle](https://sumo.dlr.de/pydoc/traci/_gui.html#GuiDomain.trackVehicle) |
| decal (0xa8) | compound | Adds or replaces a named decal | [setDecal](https://sumo.dlr.de/pydoc/traci/_gui.html#GuiDomain.setDecal) |
| remove decal (0xa9) | string | Removes a named decal | [removeDecal](https://sumo.dlr.de/pydoc/traci/_gui.html#GuiDomain.removeDecal) |
| decal layer (0xaa) | compound | Changes a named decal's layer | [setDecalLayer](https://sumo.dlr.de/pydoc/traci/_gui.html#GuiDomain.setDecalLayer) |


The message contents are as following:

### zoom (0xa0)

|        ubyte        |     double     |
| :-----------------: | :------------: |
| value type *double* | New zoom level |

### offset (0xa1)

|          ubyte          |    double    |    double    |
| :---------------------: | :----------: | :----------: |
| value type *position2D* | x-coordinate | y-coordinate |

### schema (0xa2)

|        ubyte        |   string   |
| :-----------------: | :--------: |
| value type *string* | New schema |

### boundary (0xa3)

|        ubyte         | ubyte |         double          |         double          |          double          |          double          |
| :------------------: | :---: | :---------------------: | :---------------------: | :----------------------: | :----------------------: |
| value type *polygon* |   2   | x-coordinate lower left | y-coordinate lower left | x-coordinate upper right | y-coordinate upper right |

### screenshot (0xa5)

|        ubyte        |       string        |
| :-----------------: | :-----------------: |
| value type *string* | Screenshot filename |

### track vehicle (0xa6)

|        ubyte        |      string       |
| :-----------------: | :---------------: |
| value type *string* | id of the vehicle |

### Set decal (0xa8)

Supply a compound containing the decal ID and image filename as strings, followed by six doubles. In order, they specify the center x and y coordinates, width, height, drawing layer and rotation. Coordinates and dimensions are in network meters and rotation is in degrees. The dimensions must be positive. The filename is relative to the simulation process's working directory or is an absolute path. Setting an existing ID replaces its image and placement.

### Remove decal (0xa9)

Supply the decal ID as a string.

### Set decal layer (0xaa)

Supply a compound containing a decal ID string and the new layer as a double.

These commands queue changes in the GUI event loop. They apply to 2D views and follow the order in which TraCI sends them. Assign a decal a name with the optional id attribute in a view settings file. Use unique names within a view. A file with duplicate names keeps the first decal for each name. The GUI reports unknown views and decal IDs as warnings when applying the change.
