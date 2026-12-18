---
title: Installing
---

# Windows

There are four different binary packages for Windows depending on the
license and feature set (GPL, including video encoding and 3D GUI or EPL without)
you choose and what you want to do with SUMO. If
you want to install it locally and have administrator rights on your
machine you should download and execute one of the installers.
If you need a "portable" version or do not have
admin rights, use the correct zip, extract it into a desired folder
using [7Zip](https://www.7-zip.org/),
[Winzip](https://www.winzip.com/win/de/prod_down.html), or a similar tool. Every
package contains the binaries, all dlls needed, the examples, tools, and
documentation in HTML format.

- Download 64-bit installer: [sumo-win64-{{Version}}.msi](https://sumo.dlr.de/releases/{{Version}}/sumo-win64-{{Version}}.msi)
- Download 64-bit zip: [sumo-win64-{{Version}}.zip](https://sumo.dlr.de/releases/{{Version}}/sumo-win64-{{Version}}.zip)
- Download 64-bit installer with all extras (contains GPL code): [sumo-win64extra-{{Version}}.msi](https://sumo.dlr.de/releases/{{Version}}/sumo-win64extra-{{Version}}.msi)
- Download 64-bit zip with all extras (contains GPL code): [sumo-win64extra-{{Version}}.zip](https://sumo.dlr.de/releases/{{Version}}/sumo-win64extra-{{Version}}.zip)

Within the installation folder, you will find a folder named "**bin**".
Here, you can find the executables (programs). You may double click on
[sumo-gui](../sumo-gui.md) and take a look at the examples located
in **docs/examples**. All other applications
([duarouter](../duarouter.md), [dfrouter](../dfrouter.md),
etc.) have to be run from the command line. To facilitate this there is
also a start-commandline.bat which sets up the whole environment for
you. If you feel unsure about the command line, please read
[Running Programs from the Command Line](../Basics/Basic_Computer_Skills.md#running_programs_from_the_command_line).

If you want a bleeding edge nightly build or need tests or source files,
you can download them from the [Download](../Downloads.md) page.

For building SUMO from source see [building SUMO under Windows](Windows_Build.md).

# Linux

If you run debian or ubuntu, SUMO is part of the regular distribution
and can be installed like this:

```
sudo apt-get install sumo sumo-tools sumo-doc
```

If you need a more up-to-date ubuntu version, it may be found in a
separate ppa, which is added like this:

```
sudo add-apt-repository ppa:sumo/stable
sudo apt-get update
```

and then again

```
sudo apt-get install sumo sumo-tools sumo-doc
```

The Debian and Ubuntu packages install SUMO's shared files under `/usr/share/sumo`. This directory contains the `data` directory
with the XML schemas and the `tools` directory from the `sumo-tools` package, etc. This is the directory `SUMO_HOME` should point to
which is ensured by a profile script for new login shells which is part of the package. If you do not want to start a new shell
or this profile script is for some reason not executed you should consider adding

```sh
export SUMO_HOME=/usr/share/sumo
```

to your profile / bashrc.

Precompiled binaries for different distributions like openSUSE and
Fedora can be found at these [repositories for binary Linux versions](https://download.opensuse.org/repositories/science:/dlr/).
These repositories contain nightly builds as well. In the case your
system is not listed here or you need to modify the sources, [you have to build SUMO from sources](Linux_Build.md).

SUMO's precompiled binary is also available as a Flatpak and is hosted on [Flathub](https://flathub.org/apps/details/org.eclipse.sumo). Any system that supports Flatpak should be able to run SUMO this way. Install Flatpak and add the Flathub repository as [directed here](https://flatpak.org/setup/).

To install SUMO:
```
flatpak install flathub org.eclipse.sumo
```
There should be a SUMO launcher in your menu.

To uninstall SUMO:
```
flatpak remove org.eclipse.sumo
```
Send bug reports regarding SUMO packaged as Flatpak [here](https://github.com/flathub/org.eclipse.sumo/issues).

# macOS

Download and open the official [sumo-{{Version}}.pkg](https://sumo.dlr.de/releases/{{Version}}/sumo-{{Version}}.pkg) installer.

Install [Python](https://www.python.org/downloads/macos/) for the Python tools and [XQuartz](https://www.xquartz.org/) for `sumo-gui` and `netedit`. If XQuartz prompts you to log out and back in, do so before starting the graphical applications.

To compile SUMO with dependencies from Homebrew or MacPorts, see [building SUMO on macOS](MacOS_Build.md).

## Older Homebrew releases

The [SUMO Homebrew tap](https://github.com/DLR-TS/homebrew-sumo) was archived on September 8, 2025. Its last bottled release was [SUMO 1.20.0](https://github.com/DLR-TS/homebrew-sumo/releases/tag/sumo-1.20.0). The archive contains [formulae for older versions](https://github.com/DLR-TS/homebrew-sumo/tree/main/Formula), such as `sumo@1.9.0`, and [the former macOS launcher casks](https://github.com/DLR-TS/homebrew-sumo/tree/main/Casks).

For an existing Homebrew installation, use the `SUMO_HOME` path printed in the formula's caveats. The [online tutorials](../Tutorials/index.md) and examples in the [source release archives](../Downloads.md#sources) are available separately.

## macOS Troubleshooting

### Segmentation faults on macOS Catalina
If you encounter segmentation faults on macOS Catalina, please follow the following steps (see [Issue 6242](https://github.com/eclipse-sumo/sumo/issues/6242#issuecomment-553458710)).

1. Uninstall Catalina bottle of fox:
```brew uninstall --ignore-dependencies fox```

2. Edit brew Formula of fox:
```brew edit fox```

3. Comment out or delete the following line:
```sha256 "c6697be294c9a0458580564d59f8db32791beb5e67a05a6246e0b969ffc068bc" => :catalina```

4. Install Mojave bottle of fox:
```brew install fox```

### Blank screen after update to XQuartz 2.8.0_beta3
If you encounter a blank screen after opening sumo-gui (cf. https://github.com/eclipse-sumo/sumo/issues/8208), try resetting your DISPLAY environment variable:

```export DISPLAY=:0.0```

# Additional Tools
SUMO contains lots of [Python tools](../Tools/index.md) which are part of the sources and the Windows distribution
and may be packaged on Linux in the sumo or a separate sumo-tools package. To take full advantage of these tools
you need several additional python modules. The easiest way to install them is to use `pip install -r $SUMO_HOME/tools/requirements.txt`.
If you want to use JuPedSim as a pedestrian model you also need to `pip install --no-deps jupedsim`.

# via Docker

Building and installing SUMO from source is not an easy task for beginner users.
Docker is a popular tool to solve this issue.
SUMO provides [Dockerfiles](https://github.com/eclipse-sumo/sumo/blob/main/build_config/docker) and [prebuilt Docker images](https://github.com/eclipse-sumo/sumo/pkgs/container/sumo/versions) to use.
For more details check out [the documentation on dockerized SUMO](../Developer/Docker.md) or [the tutorial on dockerized SUMO](../Tutorials/Containerized_SUMO.md).

# using pip

see the [Download information](../Downloads.md#python_packages__virtual_environments).
