@echo off
REM Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
REM Copyright (C) 2008-2026 German Aerospace Center (DLR) and others.
REM This program and the accompanying materials are made available under the
REM terms of the Eclipse Public License 2.0 which is available at
REM https://www.eclipse.org/legal/epl-2.0/
REM This Source Code may also be made available under the following Secondary
REM Licenses when the conditions for such availability set forth in the Eclipse
REM Public License 2.0 are satisfied: GNU General Public License, version 2
REM or later which is available at
REM https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
REM SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

setlocal
call "%~dp0testEnv.bat"
set "LC_ALL=en_US.UTF-8"
set "selection=-ts basic/files/save_default/network"
if not "%~1"=="" set "selection=%*"
set "status=0"
set "found="

call :testLanguage C
for /d %%L in ("%SUMO_HOME%\data\locale\*") do (
    if exist "%%L\LC_MESSAGES\sumo.mo" (
        set "found=1"
        call :testLanguage %%~nxL
    )
)
if not defined found (
    echo No compiled SUMO translations found in "%SUMO_HOME%\data\locale". 1>&2
    exit /b 1
)
exit /b %status%

:testLanguage
set "NETEDIT_TEST_LANGUAGE=%~1"
"%TEXTTESTPY%" -a netedit.internal.localized.%~1 -con %selection% <nul
if errorlevel 1 set "status=1"
exit /b 0
