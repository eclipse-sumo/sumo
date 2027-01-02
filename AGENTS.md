# Working on Eclipse SUMO

Eclipse SUMO (Simulation of Urban MObility) is an open source, microscopic traffic simulation suite written in C++ with Python tooling.

Follow [CONTRIBUTING.md](CONTRIBUTING.md) and the [code style guide](docs/web/docs/Developer/CodeStyle.md). Consult the [source contribution notes](src/README_Contributing.md) when changing a public interface.

## Find the relevant code

| Area | Paths |
| --- | --- |
| Microscopic and mesoscopic simulation | `src/microsim`, `src/mesosim` |
| Network import, building, and editing | `src/netimport`, `src/netbuild`, `src/netedit` |
| Routing and route tools | `src/router`, `src/duarouter`, `tools/route` |
| TraCI clients, server, and in-process API | `src/libtraci`, `src/traci-server`, `src/libsumo`, `tools/traci` |
| Python utilities and shared library | `tools`, `tools/sumolib` |
| Schemas, documentation, and tests | `data/xsd`, `docs/web/docs`, `tests`, `unittest` |

## Build and test

Use CMake and the platform dependencies described in the build guides for [Linux](docs/web/docs/Installing/Linux_Build.md), [macOS](docs/web/docs/Installing/MacOS_Build.md), and [Windows](docs/web/docs/Installing/Windows_Build.md). Configure a separate build directory and build the application affected by the change. Reuse the same build directory across iterations instead of creating a new one each time, so that builds stay incremental and `ccache` hits (the cache key includes the absolute build path).

```sh
cmake -S . -B build -DISOLATED_BUILD=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build --target sumo --parallel
```

For a multi-configuration generator, pass `--config Release` when building. For native unit tests, see the [GoogleTest and CTest instructions](docs/web/docs/Developer/Unit_Tests.md).

Use [TextTest](docs/web/docs/Developer/Tests.md) for application regressions and expected outputs. If TextTest is not installed, install it with `pip install texttest` (console mode `-con` requires no GUI dependencies) and run it directly rather than writing ad-hoc test runners. Set `SUMO_HOME` to the checkout and `TEXTTEST_HOME` to its `tests` directory. Point the application binary variable at the executable from your build, such as `SUMO_BINARY` for sumo or `NETCONVERT_BINARY` for netconvert. The repository launchers are [runTests.sh](tests/runTests.sh) and [runAllTests.bat](tests/runAllTests.bat).

```sh
texttest -a sumo -ts basic/routes/simtime_fractional -con
```

Place regression fixtures in the affected application suite. Reuse an existing test network when it covers the case. Check related open pull requests for suitable fixtures. If no existing network covers the case, generate the network with netconvert or netgenerate. Keep fixtures, simulation horizons, and written output attributes minimal (generally under 50 KB) so test suites stay fast. Check the relevant simulation or routing variants when a change affects shared behavior. Inspect differences before updating expected output.

Tests that are only relevant for mesosim are placed in `tests/sumo/meso`. All other meso tests are defined in `tests/sumo` and launched with the texttest
variant `-a sumo.meso`. Place `options.sumo.meso` files in relevant test suites to activate additional meso options that are required (i.e. with `--meso-junction-control`).

Tests for saving or loading simulation state should be placed in complex/state and use tests/complex/state/runner.py to run a first simulation pass for saving the state
and a second pass for loading the state.

For Python tools under `tests/tools`, follow the declarative TextTest paradigm with [toolrunner.py](tests/toolrunner.py) and [config.tools](tests/tools/config.tools): specify options and the target tool script (listed last) in `options.tools`, provide small static input files, and check expected results (`output.tools`, `errors.tools`, and collated files). Keep as little code as possible in tests. Do not add custom `runner.py` scripts to `tests/tools` unless testing `sumolib` as a Python library; reserve `tests/complex` for scenarios that require multiple application or tool calls or TraCI scripts.

For tests selected by `complex.libsumo`, drive the simulation through `traci.start`, `traci.simulationStep`, and `traci.close`. The wheel job runs the binding in an isolated Python environment. Run tests that invoke the SUMO executable in the CLI wheel test shard.

Existing test and code coverage is limited, so passing current suites alone does not confirm that modified code paths are exercised. Check the [daily LCOV coverage report](https://sumo.dlr.de/daily/lcov/html/) to verify whether touched code is covered and identify gaps that need targeted tests.

Prioritize shared testing resources. Run targeted builds, unit tests, and focused TextTest selections locally first rather than relying on full CI matrices for iteration, and avoid unnecessary pushes that re-trigger multi-platform workflows. When the newly added tests behave as desired, run all tests for that application locally to check for regressions before pushing.

Other useful test commands: `cd tests && ./runTests.sh -a sumo` (all simulation tests), `./runToolTests.sh` (Python tools), `./runNeteditInternalTests.sh` (netedit), `--gui` as first argument to run with GUI. Extract a single test without texttest with `python tools/extractTest.py <path/to/test>`. Key CMake options: `ENABLE_NETEDIT`, `ENABLE_PYTHON_BINDINGS`, `ENABLE_GTEST`, `ENABLE_FOX`; `SUMO_HOME` must point to the repo root.


## Keep interfaces and documentation aligned

- Preserve the units used by `SUMOTime` and use the repository's time conversion helpers.
- Keep the C++ and Python TraCI interfaces consistent when changing a shared command. Check the server, client, and binding paths that the change affects.
- Update the relevant [schemas](data/xsd) and user documentation when changing an XML format or an option. The [configuration generator](tools/build_config/rebuildConfigDocsAndXsd.py) updates application option documentation and configuration schemas.

## Notes on Preserving Compatibility

Unless given as an explicit design request, a changeset should abide by the
following compatibility constraints:

- Older input files must be loadable. The exception are state files which need
  not be loadable (and not compapatibility code should be written for state files)
- Appplication features that change behavior should be optional. This should be
  accomplished with an option that restores old behavior or activates the new behavior. The choice is guided by what would be useful to the majority of users.
  If the change reflects a bugfix rather than a feature, the change should generally not be optional.
- TraCI scripts should still work. Whenever a method signature changes, new
  parameters should be appended and made optional in the protocol.
- If possible newer network files should still be loadable by older SUMO versions.
  There is some tradeoff between readability (of files and code) and compatibility that must be carefully evaluated in such cases
- Any break in compatibility (forward or backward) must be carefully documented

## Report and fix defects that you encounter

Prepare a fix for every defect that you encounter while working with SUMO, including defects outside the current task. Keep each fix separate from the current change. The contributor you work for reviews the issue and the pull request before you submit them.

1. Reproduce the defect on the current `main` with a minimal example: the input files, the command, the SUMO version, the observed result, and the expected result.
2. Search the open and closed issues and pull requests. Use the existing issue if there is one.
3. Otherwise, create an issue first. Use the bug report template and include the reproducible example.
4. Then create a pull request that links the issue. Include the reproducible example as a regression test and follow [Submit changes](#submit-changes).

Do the same for a defect in an upstream package that you encounter while using this repository, if that project accepts contributions from agents. Read its contribution guidelines first and follow its process. If the project does not accept them, give the reproducible example and the proposed fix to the contributor.

Report security vulnerabilities privately.

## Submit changes

- Break oversized issues and broad tasks into smaller, well-scoped issues and atomic, single-topic pull requests that can be reviewed and merged independently.
- Keep standalone test-coverage additions and test-suite cleanups in dedicated test-only pull requests rather than combining them with functional code changes.
- Structure pull requests that modify application or tool behavior into three commits as specified in [CONTRIBUTING.md](CONTRIBUTING.md):
  1. One commit that adds the new test (including the "old" outputs).
  2. One commit that modifies the source code.
  3. One commit that updates the results of all affected tests and thereby shows the difference in behavior.
- Use context-based rebasing on open pull requests. Rebasing and force-pushing clears completed CI check results, requires workflows to run again, and disrupts the review flow. Inspect upstream `main` changes first and rebase only when semantically needed, such as for merge conflicts, upstream changes that affect the touched code, interfaces, schemas, or expected test outputs, or an explicit maintainer request.
- Link the relevant issue and report the reproduction and verification in the PR. Sign off the commits, complete the Eclipse Contributor Agreement, and allow maintainer edits.
- Declare co-authorship on every commit by adding option `--trailer "Co-authored-by: <Agent Name> <email>"` (i.e. `--trailer "Co-authored-by: Claude <noreply@anthropic.com>"`)

## Architecture

### C++ Source (`src/`)

- `microsim/` — core microscopic simulation engine (vehicles, lanes, traffic lights, devices)
  - `cfmodels/` — car-following models (IDM, Krauss, etc.)
  - `lcmodels/` — lane-change models
  - `devices/` — vehicle device modules (emissions, routing, communication)
  - `output/` — simulation output writers
  - `traffic_lights/` — TLS logic
- `netbuild/` — network building/processing shared by netconvert and netedit
- `netimport/` — network import formats
- `netwrite/` — network export formats
- `router/` — routing algorithms shared by duarouter, jtrrouter, etc.
- `mesosim/` — mesoscopic simulation engine
- `netedit/` — GUI network editor (FOX toolkit)
- `gui/`, `guisim/` — sumo-gui graphical frontend
- `utils/` — shared utilities: geometry (`geom/`), options, XML handlers, emissions, GUI widgets
- `traci-server/` — TraCI protocol server (in-process with sumo)
- `libsumo/` — libsumo API (same interface as TraCI but as a library)

Main entry points: `sumo_main.cpp`, `netconvert_main.cpp`, `guisim_main.cpp`, `od2trips_main.cpp`.

### Python Tools (`tools/`)

- `traci/` — Python TraCI client library for controlling a running SUMO simulation
- `sumolib/` — Python library for reading/processing SUMO networks, routes, and outputs
- Many standalone scripts: `randomTrips.py`, `osmBuild.py`, `routeSampler.py`, `ptlines2flows.py`, etc.

### Tests (`tests/`)

Each subdirectory (e.g., `tests/sumo/`, `tests/netconvert/`, `tests/tools/`) is a texttest application. Test cases consist of input files plus expected output files. `config.*` files define texttest app configurations.

### Key Concepts

- **SUMO_HOME**: environment variable pointing to the repo root; required by Python tools and test scripts
- **Network files** (`.net.xml`): compiled road networks; produced by `netconvert` or `netedit`
- **Route files** (`.rou.xml`): vehicle definitions and routes
- **TraCI**: protocol for external control of running simulations (Python client in `tools/traci/`, C++ server in `src/traci-server/`)
- **libsumo**: alternative to TraCI — same API but used as a linked library instead of a socket connection
