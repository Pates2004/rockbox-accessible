#!/bin/bash
# RG35XX H application launcher. Hardware services remain owned by the CFW.
# SPDX-License-Identifier: GPL-2.0-or-later

# PortMaster wrappers, including NextUI's H700 adapter, inspect this declaration.
GAMEDIR="/${directory:-roms}/ports/rockbox-accessible"
launcher_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd) || exit 1
app_dir=
for candidate in "$launcher_dir/rockbox-accessible" "$GAMEDIR" \
    /mnt/mmc/ports/rockbox-accessible /mnt/sdcard/ports/rockbox-accessible \
    /userdata/roms/ports/rockbox-accessible /roms/ports/rockbox-accessible \
    /roms2/ports/rockbox-accessible; do
    if [[ -x "$candidate/rockbox" && -d "$candidate/.rockbox" ]]; then
        app_dir=$candidate
        break
    fi
done
if [[ -z "$app_dir" ]]; then
    printf '%s\n' 'Incomplete Rockbox Accessible installation / Niepełna instalacja.' >&2
    exit 1
fi

inherited_controlfolder=${controlfolder:-${PORTMASTER_HOME:-}}
controlfolder=
for candidate in "$inherited_controlfolder" /PortMaster \
    /opt/system/Tools/PortMaster /opt/tools/PortMaster \
    "${XDG_DATA_HOME:-$HOME/.local/share}/PortMaster" \
    /mnt/mmc/MUOS/PortMaster /mnt/sdcard/MUOS/PortMaster \
    /roms/ports/PortMaster /roms2/ports/PortMaster; do
    if [[ -r "$candidate/control.txt" ]]; then controlfolder=$candidate; break; fi
done
if [[ -z "$controlfolder" ]]; then
    printf '%s\n' 'PortMaster control.txt was not found / Nie znaleziono PortMastera.' >&2
    exit 1
fi
# These are the installed PortMaster's OS adapters, not downloaded shell text.
source "$controlfolder/control.txt" || exit 1
[[ -r "$controlfolder/mod_${CFW_NAME}.txt" ]] && source "$controlfolder/mod_${CFW_NAME}.txt"
get_controls || exit 1
export ROCKBOX_CFW="${CFW_NAME:-unknown}"
export SDL_GAMECONTROLLERCONFIG="${sdl_controllerconfig:-}"

# Knulli's logical AB/XY layout differs from the physical labels used here.
if [[ "${CFW_NAME,,}" == knulli ]]; then
    # Match the installed knulli-audio helper's PipeWire/Pulse socket scope.
    export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/var/run}"
    SDL_GAMECONTROLLERCONFIG=$(printf '%s\n' "$SDL_GAMECONTROLLERCONFIG" | awk -F, '
    BEGIN {OFS=","} {a="";b="";x="";y="";
      for(i=3;i<=NF;i++){split($i,v,":");if(v[1]=="a")a=v[2];if(v[1]=="b")b=v[2];if(v[1]=="x")x=v[2];if(v[1]=="y")y=v[2]}
      for(i=3;i<=NF;i++){split($i,v,":");if(v[1]=="a"&&b!="")$i="a:"b;else if(v[1]=="b"&&a!="")$i="b:"a;
        else if(v[1]=="x"&&y!="")$i="x:"y;else if(v[1]=="y"&&x!="")$i="y:"x} print}')
    export SDL_GAMECONTROLLERCONFIG
fi

cd -- "$app_dir" || exit 1
exec >>"$app_dir/launch.log" 2>&1
printf '\nRockbox Accessible start: %s (%s)\n' "$(date -u +%FT%TZ)" "$ROCKBOX_CFW"

app_pid=
pause_marker=
idle_saved=0
brightness_paths=()
brightness_values=()
legacy_backlight=/sys/kernel/debug/dispdbg
legacy_saved=
sunxi_saved=
for backlight in /sys/class/backlight/*; do
    for attribute in brightness bl_power; do
        file="$backlight/$attribute"
        if [[ -r "$file" && -w "$file" ]]; then
            read -r value <"$file"
            if [[ "$value" =~ ^[0-9]+$ ]]; then
                brightness_paths+=("$file"); brightness_values+=("$value")
            fi
        fi
    done
done
if [[ ${#brightness_paths[@]} == 0 && "${ROCKBOX_CFW,,}" == *knulli* ]] &&
   command -v brightness >/dev/null && command -v timeout >/dev/null; then
    # H700 Knulli's board helper reads /dev/disp. Keep an independent raw
    # value for signal cleanup too, when the application's atexit cannot run.
    if value=$(timeout 3 brightness get 2>/dev/null); then
        if [[ "$value" =~ ^([0-9]{1,3})$ ||
              "$value" =~ ^Current\ brightness:\ ([0-9]{1,3})\ \(.*\)$ ]]; then
            (( 10#${BASH_REMATCH[1]} <= 255 )) && sunxi_saved=$((10#${BASH_REMATCH[1]}))
        fi
    fi
fi
if [[ ${#brightness_paths[@]} == 0 && -z "$sunxi_saved" && -r "$legacy_backlight/info" &&
      -w "$legacy_backlight/name" && -w "$legacy_backlight/command" &&
      -w "$legacy_backlight/param" && -w "$legacy_backlight/start" ]]; then
    if printf 'lcd0\n' >"$legacy_backlight/name" &&
       printf 'getbl\n' >"$legacy_backlight/command" &&
       printf '1\n' >"$legacy_backlight/start"; then
        read -r value <"$legacy_backlight/info"
        if [[ "$value" =~ ^[0-9]{1,3}$ ]] && (( 10#$value <= 255 )); then
            legacy_saved=$((10#$value))
        fi
    fi
fi

cleanup() {
    local result=$?
    trap - EXIT INT TERM HUP
    if [[ -n "$app_pid" ]] && kill -0 "$app_pid" 2>/dev/null; then
        kill -TERM "$app_pid" 2>/dev/null
        wait "$app_pid" 2>/dev/null
    fi
    for ((i=0;i<${#brightness_paths[@]};i++)); do
        printf '%s\n' "${brightness_values[i]}" >"${brightness_paths[i]}"
    done
    if [[ -n "$sunxi_saved" ]]; then
        timeout 3 brightness set "$sunxi_saved" >/dev/null 2>&1 ||
            printf 'Rockbox: unable to restore display brightness\n' >&2
    fi
    if [[ -n "$legacy_saved" ]]; then
        printf 'lcd0\n' >"$legacy_backlight/name" &&
        printf 'setbl\n' >"$legacy_backlight/command" &&
        printf '%s\n' "$legacy_saved" >"$legacy_backlight/param" &&
        printf '1\n' >"$legacy_backlight/start"
    fi
    if [[ "$idle_saved" == 1 ]]; then
        SET_VAR config settings/power/idle_display "$idle_display"
        SET_VAR config settings/power/idle_mute "$idle_mute"
        SET_VAR config settings/power/idle_sleep "$idle_sleep"
        HOTKEY restart
    fi
    [[ -n "$pause_marker" ]] && rm -f -- "$pause_marker"
    type pm_finish >/dev/null 2>&1 && pm_finish
    exit "$result"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP

# Knulli's verified check_pause() accepts any *.pause marker. Only our unique
# marker is removed; an existing game's or scraper's inhibitor is untouched.
if [[ "${CFW_NAME,,}" == knulli && -d /var/run/battery-saver && -w /var/run/battery-saver ]]; then
    pending_marker="/var/run/battery-saver/rockbox-accessible-$$.pause"
    (set -o noclobber; : >"$pending_marker") || exit 1
    pause_marker=$pending_marker
fi

# Match the existing PortMaster Rockbox muOS adapter, preserving prior values.
if [[ "${CFW_NAME,,}" == muos ]] && type GET_VAR SET_VAR HOTKEY >/dev/null 2>&1; then
    idle_display=$(GET_VAR config settings/power/idle_display)
    idle_mute=$(GET_VAR config settings/power/idle_mute)
    idle_sleep=$(GET_VAR config settings/power/idle_sleep)
    if [[ "$idle_display" =~ ^[0-9]+$ && "$idle_mute" =~ ^[0-9]+$ && "$idle_sleep" =~ ^[0-9]+$ ]]; then
        idle_saved=1
        SET_VAR config settings/power/idle_display 0 || exit 1
        SET_VAR config settings/power/idle_mute 0 || exit 1
        SET_VAR config settings/power/idle_sleep 0 || exit 1
        HOTKEY restart || exit 1
    fi
fi

# Native SDL handles the controller directly; no global keyboard remapper is used.
type pm_platform_helper >/dev/null 2>&1 && pm_platform_helper "$app_dir/rockbox"
"$app_dir/rockbox" --nobackground "$@" &
app_pid=$!
wait "$app_pid"
result=$?
app_pid=
exit "$result"
