#!/bin/bash
# Temporary: try one way of starting an X server with GLX on a headless macOS runner.
# usage: xquartz_probe.sh <variant>
variant=$1
SUMO_BIN=$(cd "$(dirname "$0")/../../bin" && pwd)
export PATH=/opt/X11/bin:$PATH
export DYLD_FALLBACK_LIBRARY_PATH=/usr/local/lib:$DYLD_FALLBACK_LIBRARY_PATH
echo "=== variant $variant"
sw_vers | tr "\n" " "; defaults read /Applications/Utilities/XQuartz.app/Contents/Info CFBundleShortVersionString

# clean slate
for n in xinit startx X11.bin Xquartz Xvfb; do pkill -x $n; done; sleep 3; rm -f /tmp/.X11-unix/X*
unset DISPLAY GALLIUM_DRIVER LIBGL_ALWAYS_INDIRECT MESA_LOADER_DRIVER_OVERRIDE

wait_display() {
    for i in $(seq 40); do
        xdpyinfo -display "$1" >/dev/null 2>&1 && return 0
        sleep 1
    done
    return 1
}

diag() {
    pgrep -fl -i "xquartz|xvfb" || echo "no X process"
    ls -la /tmp/.X11-unix/ 2>&1
    echo "launchd DISPLAY: $(launchctl getenv DISPLAY)"
    tail -30 ~/Library/Logs/X11/org.xquartz.log 2>/dev/null
    ls ~/Library/Logs/DiagnosticReports/ 2>/dev/null
}

case $variant in
    open-default)
        defaults write org.xquartz.X11 enable_iglx -bool true
        open -a XQuartz
        D=:0 ;;
    open-indirect)
        defaults write org.xquartz.X11 enable_iglx -bool true
        open -a XQuartz
        export LIBGL_ALWAYS_INDIRECT=1
        D=:0 ;;
    open-softpipe)
        defaults write org.xquartz.X11 enable_iglx -bool true
        open -a XQuartz
        export GALLIUM_DRIVER=softpipe LIBGL_ALWAYS_INDIRECT=1
        D=:0 ;;
    open-applegl)
        defaults write org.xquartz.X11 enable_iglx -bool true
        open -a XQuartz
        export MESA_LOADER_DRIVER_OVERRIDE=applegl
        D=:0 ;;
    privstart-open)
        sudo /opt/X11/libexec/privileged_startx || true
        defaults write org.xquartz.X11 enable_iglx -bool true
        defaults write org.xquartz.X11 app_to_run /usr/bin/true
        open -a XQuartz
        export GALLIUM_DRIVER=softpipe LIBGL_ALWAYS_INDIRECT=1
        D=:0 ;;
    privstart-launchd)
        sudo /opt/X11/libexec/privileged_startx || true
        defaults write org.xquartz.X11 enable_iglx -bool true
        defaults write org.xquartz.X11 app_to_run /usr/bin/true
        launchctl bootstrap "gui/$(id -u)" /Library/LaunchAgents/org.xquartz.startx.plist || true
        open -a XQuartz
        export GALLIUM_DRIVER=softpipe LIBGL_ALWAYS_INDIRECT=1
        D=$(launchctl getenv DISPLAY); D=${D:-:0} ;;
    xquartz-direct)
        sudo /opt/X11/libexec/privileged_startx || true
        GALLIUM_DRIVER=softpipe /opt/X11/bin/Xquartz :0 +iglx -nolisten tcp > xquartz.log 2>&1 &
        export GALLIUM_DRIVER=softpipe LIBGL_ALWAYS_INDIRECT=1
        D=:0 ;;
    xvfb-softpipe)
        sudo /opt/X11/libexec/privileged_startx || true
        /opt/X11/bin/Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp +iglx +extension GLX > xvfb.log 2>&1 &
        export GALLIUM_DRIVER=softpipe
        D=:99 ;;
    xvfb-llvmpipe)
        sudo /opt/X11/libexec/privileged_startx || true
        /opt/X11/bin/Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp +iglx +extension GLX > xvfb.log 2>&1 &
        export GALLIUM_DRIVER=llvmpipe
        D=:99 ;;
    *) echo "unknown variant"; exit 2 ;;
esac

if [ "$D" = ":0" ] && ! wait_display :0; then
    L=$(launchctl getenv DISPLAY)
    [ -n "$L" ] && wait_display "$L" && D=$L
fi
if ! wait_display "$D"; then
    echo "display $D never came up"
    cat xquartz.log xvfb.log 2>/dev/null
    diag
    exit 1
fi
export DISPLAY=$D
echo "display $D is up"
export LIBGL_DEBUG=verbose
# the real test: does sumo-gui start with an OpenGL visual?
mkdir -p probe && cd probe
"$SUMO_BIN/netgenerate" --grid --grid.number 2 -o net.net.xml
"$SUMO_BIN/sumo-gui" -n net.net.xml --start --quit-on-end --no-step-log -e 5 &
gui=$!
for i in $(seq 60); do kill -0 $gui 2>/dev/null || break; sleep 1; done
if kill -0 $gui 2>/dev/null; then echo "sumo-gui still running after 60s (probably OK, GUI is up)"; kill $gui; else wait $gui; echo "sumo-gui exit code $?"; fi
pgrep -fl -i "xquartz|xvfb|X11.bin" || echo "X process gone after sumo-gui"
cd ..
echo "--- glxinfo (after sumo-gui)"
xdpyinfo | grep -i -E "GLX|version number"
export LIBGL_DEBUG=verbose
glxinfo -B 2>&1 | grep -v 'unknown fbconfig' | head -30
sleep 2
pgrep -fl -i "xquartz|xvfb|X11.bin" || echo "X process gone after glxinfo"
diag
f=$(ls -t ~/Library/Logs/DiagnosticReports/X11.bin*.ips 2>/dev/null | head -1)
[ -n "$f" ] && { echo "--- crash report $f"; head -c 6000 "$f"; }
