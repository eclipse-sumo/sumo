---
title: Unit Tests
---

# Introduction

The Unit Tests for SUMO are carried out with the help of the Framework
[Google Test](https://github.com/google/googletest). With *Google Test*
new Unit Tests can be simple added or existing tests extended. All
available tests are executed daily and it is checked whether these tests
run through successfully.

# Windows Setup

Please download the
[SUMOLibraries](https://github.com/DLR-TS/SUMOLibraries/releases) and set the
environment variable `SUMO_LIBRARIES` to the unzipped directory. If you place
them beside or inside the sumo folder they get picked up automatically.
Google Test should be found and set up automatically then.

# Linux setup

For Ubuntu 22.04 and later a simple `sudo apt install libgtest-dev` suffices.

For older Ubuntu versions follow [this
recipe](https://stackoverflow.com/questions/24295876/cmake-cannot-find-googletest-required-library-in-ubuntu),
which boils down to:

```
sudo apt install libgtest-dev build-essential cmake
cd /usr/src/googletest
sudo cmake .
sudo cmake --build . --target install
```
