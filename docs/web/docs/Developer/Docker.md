---
title: Docker
---

## Dockerized SUMO

Building and installing SUMO from source is not an easy task for beginner users.
Docker is a popular tool to solve this issue.
SUMO provides [Dockerfiles](https://github.com/eclipse-sumo/sumo/blob/main/build_config/docker) and [prebuilt Docker images](https://github.com/eclipse-sumo/sumo/pkgs/container/sumo) to use.

!!! note
    Until 2026-10-07 the tags for the containers v1_23_0, v1_23_1, v1_24_0, v1_25_0 and v1_26_0 pointed to containers which were either broken or contained two different SUMO versions. They have been fixed and republished.
    Make sure you use the current version of those containers.

### Available Dockerfiles

To build a runtime image, check out [the SUMO repository](https://github.com/eclipse-sumo/sumo) and run this command from `build_config/docker`.

```shell
docker build -t sumo -f Dockerfile.ubuntu.git .
```

Use the Dockerfile name from the table for a different runtime image.

The following Dockerfiles containing SUMO are available:

| Dockerfile                 | description                                                                                                                                                                                                                                                                                                                                                                              |
|----------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `Dockerfile.ubuntu.git`    | An image containing a complete SUMO installation (binaries, documentation, TraCI, ...) and [JuPedSim](https://www.jupedsim.org) based on Ubuntu Jammy (22.04). <br> When building this image, the latest version of SUMO from the repository is used. <br> This image is built nightly and uploaded to the container registry. <br> It is also built and tagged for each stable release. |
| `Dockerfile.fedora`        | An image with a SUMO installation based on the current Fedora development version (rawhide). <br> When building this image, the latest version of SUMO from the repository is used.                                                                                                                                                                                                      |
| `Dockerfile.ubuntu.latest` | An image based on Ubuntu Jammy (22.04) with SUMO installed from the APT package manager. <br> This image does not build SUMO from source, so it will always use a stable version.                                                                                                                                                                                                            |

The following Dockerfiles provide build environments:

| Dockerfile                 | Description                                                                                                                                 |
|----------------------------|---------------------------------------------------------------------------------------------------------------------------------------------|
| `Dockerfile.jenkins-build` | Environment for building SUMO on Jenkins. Installs all packages required to build SUMO, but does not contain any SUMO binaries.             |
| `Dockerfile.deps`          | Environment with all SUMO dependencies and JuPedSim preinstalled (via `install_dependencies.sh`) on top of a base image given by `--build-arg base_image=`, e.g. Ubuntu or [manylinux](https://github.com/pypa/manylinux). Built for CI and pushed to the container registry. |

From the repository root, build the Jenkins environment or the manylinux_2_28 environment for x86-64 with the corresponding command.

```shell
docker build -t sumo-jenkins-build -f build_config/docker/Dockerfile.jenkins-build .
docker build -t sumo-manylinux --build-arg platform=manylinux_2_28_x86_64 -f build_config/docker/Dockerfile.manylinux build_config
```

The final argument sets the build context. The Jenkins Dockerfile copies files from the repository root, and the manylinux Dockerfile copies its dependency script from `build_config`. See [Docker build contexts](https://docs.docker.com/build/concepts/context/).

### Available Images in the registry

SUMO publishes images to the [GitHub container registry](https://github.com/eclipse-sumo/sumo/pkgs/container/sumo), which can be pulled and
used immediately.
The published images are built from the `Dockerfile.ubuntu.git` Dockerfile.

To use any of the uploaded images, reference `ghcr.io/eclipse-sumo/sumo:${TAG}` (e.g. `docker pull ghcr.io/eclipse-sumo/sumo:main`).

The following tags are available:

| Tag                       | Description                                                                                                    |
|---------------------------|----------------------------------------------------------------------------------------------------------------|
| `main` `nightly`          | Nightly build containing the current version of SUMO from the repository (``main` may be more recent if a build has been triggered manually). |
| `vX_Y_Z`, `X.Y.Z` (e.g. `v1_21_0`, `1.21.0`) | A version of the image created alongside the respective release. Contains SUMO in the matching stable version. |
| `latest`                  | References the image of the latest stable release (e.g. `1.21.0`)                                             |

Note that only the containers from 1.22.0 to 1.25.0 include libsumo. Everywhere else it can be installed using pip.

### How to use dockerized SUMO

A complete example is available in [the tutorial on containerized SUMO](../Tutorials/Containerized_SUMO.md).

A quick example for running a prepared simulation looks like this:

```shell
docker run \
    -v /path/to/your/simulation/data:/data \
    ghcr.io/eclipse-sumo/sumo:main \
    sumo /data/simulation.sumocfg
```

A use-case for this could be preparing the simulation data on a computer with SUMO installed and then running the simulation on a server without needing to install SUMO.

The container images also contain the graphical applications.
However, configuring them for use depends on your operating system and graphical environment (e.g., X11, Wayland).
For guidance, consult Docker's documentation on GUI application forwarding.
Therefore, we cannot provide specific instructions here.
