# Rockbox Accessible / Mespeak on RG35XX H

[Polski](ESPEAK-RG35XXH-PL.md)

First Knulli installation: [step-by-step setup, speech and full controls](https://github.com/Pates2004/rockbox-accessible/blob/accessible/docs/RG35XXH-KNULLI.md).

This is an experimental **application**, launched through PortMaster. It does
not replace the console's firmware, kernel or bootloader. Physical RG35XX H
validation is still required. Sansa and HiBy releases are separate packages.

## Installation and first start

Use a 64-bit Linux CFW with PortMaster and SDL2. Knulli is the primary integration
choice; its Bluetooth, Wi-Fi and audio service interfaces are used when present.
ROCKNIX provides alternative NetworkManager/BlueZ interfaces. See the matrix
below before choosing another OS. Availability of a Bluetooth chip alone does
not establish Bluetooth audio support in an OS.

Extract the install ZIP into the CFW's PortMaster `ports` directory. Keep both
`Rockbox Accessible.sh` and its sibling `rockbox-accessible` directory. Start
**Rockbox Accessible** from the Ports menu. Its name and directory differ from
the existing PortMaster Rockbox port so both can be kept deliberately.

Some CFWs separate launch scripts from port data. On muOS, put the script in the
card's `roms/PORTS` directory and the `rockbox-accessible` folder in its `ports`
directory. Both SD slots are searched. A portable layout with both items beside
each other also works when that directory is exposed by the frontend.

New packages use English, Talkbox off, and an enabled accessibility shortcut.
Press **Select three times** to toggle Talkbox. The physical Power button remains
under the CFW's control for sleep/power management. This is the RG35XX H shortcut;
existing Sansa/HiBy profiles continue using their Power shortcut. No touchscreen
settings are included. Import `Accessible-Polish.cfg` through Files if desired;
the native package places it beside the application, so browse to that folder.
For the Windows simulator, copy the supplied CFG into `simdisk` first.
The profile enables Polish Talkbox and retains the triple-Select shortcut.

Application settings, databases, logs and plugin data stay next to `rockbox`, in
its `.rockbox` directory. The playlist catalogue defaults to `.rockbox/Playlists`.
Do not overwrite an existing profile when updating; preserve needed settings,
bookmarks and resume information first. `launch.log` is also in the app folder.

## Controls

| Console control | Main use | Windows simulator key |
| --- | --- | --- |
| D-pad | Lists; previous/next track and seek in playback | Arrow keys |
| A | Accept; play/pause | Enter or Space |
| B | Back; playback menu | Backspace |
| X | Playback screen / track information | I |
| Y | Main menu / file browser | J |
| Start | Context menu | G |
| Select, three presses | Toggle the accessibility service group | F, three presses |
| L1 | Hotkey; hold to stop playback | Q |
| R1 | Quickscreen; hold for pitch controls | E |
| F/Fn/Guide, short press | Lock/unlock keys | F11 |
| Hold F/Fn/Guide | Exit Rockbox and return to the CFW | Hold F11 |
| Volume +/− | Rockbox volume; both controls remain remappable | + / −; multimedia volume keys |
| L2 + R2 | Key lock | Z + C |
| Hold Start + R2 | Exit the application | Hold G + C |

Up/Down also adjust application volume during playback. Linux reads the state
of available volume keys directly when SDL does not forward multimedia keys;
duplicate SDL delivery does not create an extra application press. It does not
grab input or change the CFW's handlers, so the system may also adjust its own
volume or handle brightness chords. Physical Power remains OS-owned.

Both Fn actions are remappable in both profiles. Short Fn locks keys; it does
not itself enable the screen curtain. Holding Fn also exits while locked,
without a second short action on release. Other button activity cancels the
pending standalone Fn gesture. The old lock and exit chords remain fallbacks.
Existing all-System Fn rows inherit these defaults; explicitly customized or
unassigned rows remain unchanged. System-default Fn slots also work immediately
after editing. Unassigned disables the chosen volume gesture in Rockbox too;
it does not disable the CFW's own response. Plugins can have their own controls. Physical
key delivery, sleep/resume and remote headphone buttons still need console tests.


The full shared button editor is available under System → Physical button settings. Both sticks are initially unassigned. See [button settings](ACCESSIBILITY-BUTTONS.md) for all inputs and Windows F1–F11 equivalents.

## Console menu and OS services

Open **Settings -> Console**. Its lists use shared spoken labels and item indices.

- **System and battery:** actual available battery percentage, brightness and
  CFW name. Missing or invalid readings are unavailable, never a fake 0%.
  BatteryPlus (`/tmp/battery.percent`) takes precedence when available, matching
  Knulli's calibrated percentage. A transient empty/invalid update retains the
  last valid sample; without that source the system battery's sysfs percentage
  is used. Rockbox does not add its own calibration or a fixed correction.
- **Bluetooth:** power/state, discovery, device selection, connect/disconnect,
  pairing/trust and confirmed removal. Pairing uses a NoInputNoOutput agent for
  compatible headphones; devices needing an interactive PIN/confirmation may
  require the OS's pairing UI. Service state and HCI/BlueZ observations are
  distinct from physical RF testing.
- **Wi-Fi:** enable/disable, observed radio state, scan/select an SSID, or enter
  a hidden SSID and password. Knulli/Batocera helpers and NetworkManager are
  connection backends; a ConnMan-only fallback currently provides radio state
  and power control. OS-specific service availability is checked at runtime.
- **Audio output:** list system outputs and select one. PulseAudio-compatible
  routing can move this application's active mixed music/Talkbox stream. The
  native application prefers a usable SDL PulseAudio backend when no driver was
  explicitly chosen; SDL's normal fallback remains available. The OS supplies
  speaker/jack detection and USB/Bluetooth audio drivers.
- **Memory cards and USB drives:** browse mounted partitions from either microSD
  slot and USB storage. The app does not repartition, remount or export cards
  as USB mass storage. Use the CFW for USB operating modes and safe removal.

Brightness/dimming uses standard backlight sysfs, the H700 `/dev/disp` kernel
interface, or the legacy display debug interface when available. Original raw
brightness is restored on normal exit. On Knulli the launcher also uses its
bounded `brightness` helper for signal cleanup when sysfs is absent. A power
cut or killing the launcher itself cannot guarantee restoration.

## Speech buffering, 25 December 2026

Alpha6 assembles small synthesis packets into mixer-sized PCM frames and prepares
the mixer's two initial buffers before starting hosted playback. The final
partial frame is explicitly flushed when an utterance ends, including short
messages. Pause, cancellation and pending-frame timeout handling are preserved.
The engine, speech parameters and OS audio-driver selection remain compatible.

An actual queue/mixer regression reproduced an unwanted 1408-frame silence gap
at 44.1 kHz in the previous path. The corrected path conserves samples without
interior gaps across the tested packet sizes and sample rates. These controlled
DSP tests establish software behavior; they do not prove that every audible
stutter on a physical console has the same cause. A device listening test and,
if needed, PipeWire/driver timing observations remain necessary.

## Software review, 14 December 2026

Alpha3 adds the H700 display backend, repeated off/on tests, failed-write
handling and exit/signal restoration. The host fixtures run the actual C and
launcher code against owned inputs; they do not operate console hardware.

Two core fixes were backported from current Rockbox: invalidating scratch
metadata before freeing the audio buffer ([18d21274, Marcin Bukat](https://github.com/Rockbox/rockbox/commit/18d21274e44934a09e94bd650315dd3d36514cfc))
and preventing a zero divisor when queued tracks disappear during shuffled
insertion ([e9d0a216, Michael Giacomelli](https://github.com/Rockbox/rockbox/commit/e9d0a216050241911808052d9c6caad5948d8184)).
The base remains `0ed3734e`; this is selective integration, not a full update to
upstream master. Mespeak, accessibility profiles and plugin ABI `0xe008` remain
compatible. Existing Sansa/HiBy binary releases have not been rebuilt for this review.

| Function | What was checked | Still needs the console |
| --- | --- | --- |
| Bluetooth/Wi-Fi | Actual menu flows, service failures, observed state and connection readback; current Knulli helpers | Radio range, pairing/audio and suspend/resume |
| Both SD slots and USB storage | Actual mount-table parser, escaped paths, missing entries and duplicate filtering | CFW mounting, card formats, hotplug and safe removal |
| Jack/speakers/Bluetooth/USB audio | Own-stream routing and failure paths; OS supplies the drivers | Audible output, jack switching, USB DAC compatibility and latency |
| Brightness and battery | Actual backends, range/error handling, off/on and restoration | Panel behavior, permissions, battery readings and power use |
| USB keyboard/gamepad | Keyboard mapping and SDL controller lifecycle | Physical devices; the current port uses one SDL controller at a time, usually the built-in controller |

[Knulli documents Bluetooth audio](https://knulli.org/configure/bluetooth/),
[second-card setup](https://knulli.org/play/add-games/second-sd-card/) and
[USB audio support](https://github.com/knulli-cfw/distribution/blob/knulli-main/knulli-Changelog.md).
These are OS capabilities, not proof that every peripheral works with this app.

| OS | Integration path | Limits |
| --- | --- | --- |
| Knulli | `knulli-*` / compatible `batocera-*`, BlueZ/HCI, PulseAudio | Primary target; hardware and frontend accessibility not yet accepted |
| ROCKNIX | `rocknix-bluetooth`, BlueZ, `nmcli`, PulseAudio-compatible server | Version/service dependent; hardware untested |
| muOS / MustardOS | Canonical `MUOS/PortMaster` paths; BlueZ and its init helper; mounted storage, backlight and temporary idle-setting adapter | Its custom Wi-Fi profile service is not yet integrated; native PipeWire-only output selection needs the OS UI unless a PulseAudio-compatible service is present |
| 64-bit Stock OS Mod | Installed community PortMaster adapter, inherited control directory and generic Linux interfaces | Conditional launch path only; OS libraries, display, audio and radios need device testing |
| NextUI H700 | Community H700 PortMaster pak, `/PortMaster` or inherited control directory; standard controller API | Requires a compatible 64-bit runtime and current H700 pak; RG35XX H and its OS services are untested |
| MinUI / old 32-bit Stock / other OS | No qualified ready-to-run route | A 64-bit kernel alone does not supply the required 64-bit loader and SDL2 userland |

### Cross-CFW review, 2026-12-10

The official [PortMaster device list](https://portmaster.games/supported-devices)
names Knulli, ROCKNIX and muOS for RG35XX H. The launcher accepts PortMaster's
inherited `controlfolder` / `PORTMASTER_HOME`, its `/PortMaster` root and both
muOS card paths. It also declares `GAMEDIR` in the form inspected by the NextUI
wrapper. Host tests exercise those launch layouts, controller mapping, application
exit and restoration of temporary settings; they do not emulate the CFW itself.

[ROCKNIX documents Bluetooth audio and controllers](https://rocknix.org/devices/anbernic/rg35xx-h/).
Current [MustardOS documents Bluetooth pairing](https://muos.dev/tour/modules/muxbtall),
but its custom network profiles and native PipeWire routing differ from
NetworkManager/ConnMan and PulseAudio. The application never reports those
unavailable interfaces as a successful connection or output change.

[Stock OS Mod](https://github.com/cbepx-me/Anbernic-H700-RG-xx-StockOS-Modification)
points to a separate community PortMaster build. The
[NextUI H700 PortMaster pak](https://github.com/Logarythms/nextui-portmaster-h700)
requires NextUI rc11 or newer and its maintainer explicitly leaves other H700
models, including RG35XX H, unverified. MinUI and older Stock installations may
have a 32-bit userland; this AArch64 application is not a 32-bit build.

Knulli's frontend screen-reader availability has **not** been confirmed. Talkbox
inside Rockbox does not establish accessibility of boot, CFW menus or PortMaster.
The Windows simulator does not control the PC's Bluetooth, Wi-Fi or backlight.

## Building

Use the [general prerequisites and source guide](BUILD-ACCESSIBLE.md). Mespeak
r49 core/data are bundled and verified; no separate eSpeak checkout is needed.
Build in Linux/WSL:

```sh
python3 -B tools/prepare_rg35xxh_toolchain.py
python3 -B tools/build_espeak_rg35xxh.py --allow-experimental-espeak --jobs 4
```

The pinned local GNU8/AArch64 SDK uses the glibc2.28 baseline and SDL2 link inputs
from verified Debian packages. Preparation runs no package maintainer scripts
and installs no system packages. Outputs/logs remain in the central Workspace;
a new validated install ZIP and corresponding source archive go to
`installfiles/rg35xxh`. An existing release is not silently replaced. The source
tree must be committed and clean before a source-bound release build.

On Windows-mounted NTFS, the SDK contains case-only header names. The preparer
refuses extraction into case-insensitive directories. Its error identifies the
required paths. Enable case sensitivity on **empty** owned SDK directories, using
an administrator PowerShell if required; do not change the whole drive or WSL
configuration. If a previous extractor already collapsed headers, preserve and
replace the affected folders before extracting again. Every final SDK file is
still checked against the verified archive bytes.

For a Windows simulator, follow the Windows SDK prerequisites in the general
guide and use:

```sh
python3 -B tools/build_espeak_simulator.py --target rg35xxh --allow-experimental-espeak --jobs 4
```

The simulator goes to `installfiles/simwindows-rg35xxh`. The explicit experimental
flag is required until physical target acceptance; report results in an
[issue](https://github.com/Pates2004/rockbox-accessible/issues) or
[pull request](https://github.com/Pates2004/rockbox-accessible/pulls).

## Upstream basis

The controller/application work was informed by
[IncognitoMan's Rockbox port](https://github.com/IncognitoMan/rockbox/tree/2cd1af5ade2f2e345e1d260511834add9400a519),
the [PortMaster package](https://github.com/PortsMaster/PortMaster-New/tree/215135118e37a98ba2549b1574867c806f31e02d/ports/rockbox),
and [Knulli services](https://github.com/knulli-cfw/knulli-linux/tree/57afa662009641d181f57241bcc480119b131530).
Hairo R. Carela's existing RG Nano keymap remains the plugin-control basis.
Shared Talkbox/Mespeak code remains independent of this console.
