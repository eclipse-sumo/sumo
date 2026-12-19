---
title: Exploring the structure
---

# Introduction

Each night a documentation of the C++ source code is generated with the tool [Doxygen](https://www.doxygen.nl/).
The result is accessible via [inline code documentation
  (doxygen)](https://sumo.dlr.de/daily/doxygen/).

# Looking for a class by name

Select either from the menu "Data Structures" the item Data Structure Index or from the tree view on the left "Data Structures" -> "Data Structure Index". You can navigate with the alphabet to the section of all classes starting with that letter.
Select e.g. first M and then the class MSCFModel.
![Image:DevDoxygenIndex.jpg](../images/DevDoxygenIndex.jpg "Image:DevDoxygenIndex.jpg")

# Information about a class

For a selected class the following information is shown

## Inheritance and collaboration diagram

For a select class you will see first the inheritance and collaboration diagram.
In these diagrams you can navigate to other classes by clicking on the box with the class name.
![Image:DevDoxygenClassDiagrams.png](../images/DevDoxygenClassDiagrams.png "DevDoxygenClassDiagrams.png")

## Data Structures

## List of member functions

For each function you see a description, the parameters, return values, the references to other variables and functions, from where it is references and the caller graph.

You can navigate to the references items and explore the structure of one or more classes interactively in the browser
![DevDoxygenFunctionInfo](../images/DevDoxygenFunctionInfo.png)

## List of variables

# Static library dependencies

From the repository root, generate a graph of CMake targets using an existing build directory. This example uses a build directory named `build`.

```sh
cmake --graphviz=build/link-dependencies.dot build
```

Two cycles involve the `microsim` static library.

- `microsim` and `netload` link to each other. In `MSNet.cpp`, `quickReload` and `loadState` use `NLBuilder::buildRouteLoaderControl`. In `NLBuilder.cpp`, the loader calls `MSNet::closeBuilding` to finish installing the network.
- `microsim` and `traciserver` link to each other. `MSNet` asks `TraCIServer` to process commands during a simulation step. `TraCIServer` reads the time step from `MSNet` to decide which clients can send commands.

CMake can repeat the static libraries in a cycle on the link line so that linkers that scan archives in order can resolve references from a later archive. To inspect the link line while diagnosing a failed executable link, rebuild the affected target with `--verbose`. For the `sumo` target, run `cmake --build build --target sumo --verbose`. [CMake static library cycles](https://cmake.org/cmake/help/latest/command/target_link_libraries.html#cyclic-dependencies-of-static-libraries)
