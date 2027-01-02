---
title: Nightly Build
---

There are two main scripts responsible for the nightly build process
which are [{{SUMO}}/tools/build_config/dailyUpdateMakeGCC.sh]({{Source}}tools/build_config/dailyUpdateMakeGCC.sh) (for the linux part) and [{{SUMO}}/tools/build_config/dailyBuildMSVC.py]({{Source}}tools/build_config/dailyBuildMSVC.py) for Windows. Essentially they both
perform the following steps:

1.  git pull
2.  do a clean build (release and debug version)
3.  run unittests (currently linux only)
4.  build and upload packages
5.  build and upload documentation (linux only)
6.  run the acceptance tests (texttest)
7.  upload test results

All the results can be found in the [daily dir on the sumo web
space](https://sumo.dlr.de/daily/), also see
[Downloads\#Nightly_Snapshots](../Downloads.md#nightly_snapshots).
Coverage information based on running the nightly tests is generated as
well. The status can be found at [the sumo web
space](https://sumo.dlr.de/daily/lcov/html/).

There is also a local copy in the Sumo/daily directory (including
the most recent game scenarios) the DLR internal tsall NAS. The windows
script uses the sumo-all package from the local dir to build the binary
distributable zip and the game zip.

One final step is to trigger the nightly build on the opensuse build
service. This is achieved via uploading a new spec file via a cronjob,
which triggers an automatic download of the sources and a rebuild. All
errors and test result e-mails are directed to the sumo-tests list at
dlr.de, except for the build service errors which go to a private
account since the build is currently in a private project.

## Continuous integration

There are continuous integration builds on
[GitHub](https://github.com/eclipse-sumo/sumo/actions/) and on
[AppVeyor](https://ci.appveyor.com/project/eclipsewebmaster/sumo).
Both are configured such that they cancel a running build when a
new commit occurs, so we do not have build results for all commits
(but we avoid a large backlog this way).

To get build logs click on the marker beside the commit
message (red cross, yellow circle or green tick) and choose details
for the build in question.

The AppVeyor build also provides the binaries as download (currently
for about six months after the commit). To download choose details
using the marker (as above) for the commit from
https://github.com/eclipse-sumo/sumo/commits/main and then choose the
Visual Studio version in question (when in doubt use the latest version)
and click on artifacts where a bin.zip should be available.

## Platforms and tests

- "sumo" refers to the vanilla Eclipse SUMO version without optional libraries
- "extra" means the variant with GDAL, OSG and FFMPEG
  running mesoscopic and jupedsim tests
- the debug build builds the cmake Debug configuration
- msvc18 refers to Visual Studio 2026
- on ubuntu we usually update to the latest LTS a half year after the initial release and use the stock compilers
- all start times are local Berlin time

| variant | platform / compiler | start time    | estimated duration |
| ------- | ------------------- | ------------- | ------------------ |
| sumo    | Win64 msvc18        | 01:00         | 4h                 |
| debug   | Win64 msvc18        | (after plain) | 4h                 |
| extra   | Win64 msvc18        | 08:00         | 2h                 |
| sumo    | ubuntu64 gcc        | 00:00         | 3h                 |
| extra   | ubuntu64 gcc        | 09:00         | 1h                 |
| debug   | ubuntu64 clang      | 07:00         | 2h                 |
| extra+debug   | ubuntu64 clang      | 11:00         | 2h                 |
| sumo    | macOS x64 clang     | 00:00         | 3h                 |
| sumo    | macOS ARM clang     | 00:00         | 5h                 |

## Static analysis and coverage

The scheduled and manually started Linux workflows capture compiler commands from a full GCC build for SonarQube Cloud. Use the dashboard to inspect C++ and Python analysis results. Use the nightly LCOV report to see which lines and functions the tests execute. [Linux workflow]({{Source}}.github/workflows/linux.yml) | [SonarQube dashboard](https://sonarcloud.io/dashboard?id=org.eclipse.sumo) | [LCOV report](https://sumo.dlr.de/daily/lcov/html/)

The alternatives cover these parts of the workflow.

- Code Climate Quality moved to Qlty. Qlty can run Ruff and Flake8 on Python. Its C/C++ plug-in list covers dependency scanning. Build-aware C++ source checks would use an additional analyzer. [Qlty migration guide](https://docs.qlty.sh/migration/overview) | [Qlty tool catalog](https://github.com/qltysh/qlty)
- Codecov can use LCOV to show which changed lines a pull request tests. Compare the same build configuration and test selection at base and head. SUMO's nightly report supplies a snapshot. Patch reporting would also require coverage from the PR head. [Codecov patch and project coverage](https://docs.codecov.com/docs/coverage-percentages) | [Comparable coverage reports](https://docs.codecov.com/docs/unexpected-coverage-changes)
- Codacy supports Cppcheck for C++ and Pylint for Python. Clang-Tidy runs as a client-side check. These analyzers would add their own rules for languages that SonarQube already covers for SUMO. [Codacy supported tools](https://docs.codacy.com/getting-started/supported-languages-and-tools/)

The existing workflow supplies build-aware analysis and a nightly coverage report. The clearest additional capability is coverage reporting for changed lines in a pull request.

## Scenario tests

- "scenario" refers to the internal tests available at
source:trunk/tests and includes the default and the daily tests
  - "weekly" are the weekly test suites of the internal tests
    available at source:trunk/tests
  - all scenario tests run with the "extra" variant of sumo

| variant         | platform     | start time         | estimated duration |
| --------------- | ------------ | ------------------ | ------------------ |
| scenario        | 64 bit gcc   | 02:00              | 5h ?               |
| scenario weekly | 64 bit gcc   | 02:00 (only sa)    | 72h ?              |
| scenario        | 64 bit clang | 02:00 (only mo-fr) | 8h ?               |
