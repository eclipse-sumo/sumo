#!/bin/bash
# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    build_wheels.sh
# @author  Michael Behrisch
# @date    2026-01-06

# This script builds the python wheels using cibuildwheel.
# It understands one parameter which is the docker image to use.
# If it is provided, the docker image needs to contain all dependencies and the build should work
# without access to the packages of the distribution (but still needs pypi).

platform="auto"
if [[ $# -ge 1 && "$1" != "local" ]] ; then
    export CIBW_MANYLINUX_X86_64_IMAGE=$1
    host_os=$(uname)
    if [[ "$host_os" == "Linux" ]] ; then
        # on Linux we run isolated
        export CIBW_BEFORE_ALL=""
        export CIBW_ENVIRONMENT_PASS_LINUX="HTTP_PROXY HTTPS_PROXY"
    else
        platform="linux"
        export CIBW_ENVIRONMENT="SKBUILD_BUILD_TOOL_ARGS=-j2"
        container_engine=${CIBW_CONTAINER_ENGINE:-docker}
        if [[ "$host_os" == "Darwin" && "${container_engine%%;*}" =~ ^[[:space:]]*docker[[:space:]]*$ ]] \
                && ! docker info >/dev/null 2>&1; then
            build_user=$(id -un)
            console_user=$(stat -f '%Su' /dev/console 2>/dev/null) || console_user=
            echo "Docker is unavailable for the Linux wheel build on macOS." >&2
            if [[ -n "$console_user" && "$console_user" != "$build_user" ]]; then
                echo "Log in at the macOS console as $build_user and start Docker Desktop, or use a reachable Docker engine." >&2
                exit 1
            fi
            # Start the local Desktop only from the build user's console session.
            if [[ "$console_user" != "$build_user" || -n "${DOCKER_HOST:-}" ]] \
                    || [[ ! "$(docker context show 2>/dev/null)" =~ ^(default|desktop-linux)$ ]] \
                    || ! docker desktop start --timeout 60 \
                    || ! docker info >/dev/null 2>&1; then
                echo "Run 'docker info' as $build_user to check the Docker connection." >&2
                exit 1
            fi
        fi
    fi
fi
cd $(dirname $0)/../..
tools/build_config/version.py --pep440 build_config/pyproject/sumolib.toml pyproject.toml
python -m build -o wheelhouse
tools/build_config/version.py --pep440 build_config/pyproject/traci.toml pyproject.toml
python -m build -o wheelhouse
tools/build_config/version.py --pep440 build_config/pyproject/eclipse-sumo.toml pyproject.toml
pipx run cibuildwheel --platform $platform
tools/build_config/version.py --pep440 build_config/pyproject/sumo-data.toml pyproject.toml
pipx run cibuildwheel --platform $platform
tools/build_config/version.py --pep440 build_config/pyproject/libsumo.toml pyproject.toml
pipx run cibuildwheel --platform $platform
