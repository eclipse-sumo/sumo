# Copilot development environment

The setup workflow provides a headless Release build of SUMO and its command-line
tools, accelerated by ccache, plus TextTest. `SUMO_HOME` points to the repository
root, compiled binaries are in `$SUMO_HOME/bin` and on `PATH`, and `CCACHE_DIR`
points to `$HOME/.ccache`. GUI applications and language bindings are not built.

## Incremental C++ builds

A pre-configured Ninja build exists at `$SUMO_HOME/build`. From the repository
root, rebuild incrementally with:

```sh
ninja -C build
```

For focused changes, specify the affected targets, for example
`ninja -C build sumo netconvert`. Reuse this build directory to preserve compiler
cache hits. Do not re-run CMake unless `CMakeLists.txt` or another CMake build
configuration file changes; when needed, use `cmake -S . -B build`.

## Headless regression tests

Run focused TextTest suites in batch/console mode, never the GUI:

```sh
export TEXTTEST_HOME="$SUMO_HOME/tests"
export SUMO_BINARY="$SUMO_HOME/bin/sumo"
export NETCONVERT_BINARY="$SUMO_HOME/bin/netconvert"
texttest -a <app> -b local -con -t <test_path>
```

Use the application's test path relative to its suite. The existing launcher
sets these variables and all other application binary variables automatically:

```sh
"$SUMO_HOME/tests/runTests.sh" -a sumo -b local -con -t basic/routes
```

Select the smallest relevant test path, inspect differences before updating
expected results, and consult `CONTRIBUTING.md` and the developer testing
documentation for regression fixture conventions.
