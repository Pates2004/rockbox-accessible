# Rockbox Accessible / Mespeak on RG35XX H

[Polski](ESPEAK-RG35XXH-PL.md)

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
| L2 + R2 | Key lock | Z + C |
| Hold Start + R2 | Exit the application | Hold G + C |

Up/Down adjust application volume during playback. Physical system volume and
Power behavior also depend on the CFW. The Windows simulator accepts `+`/`-` for
application volume. Standard Rockbox context-dependent mappings remain in use;
plugins can have their own controls. Physical controller mapping, hardware
volume, sleep/resume and remote headphone buttons need console testing.


The full shared button editor is available under System → Physical button settings. Both sticks are initially unassigned. See [button settings](ACCESSIBILITY-BUTTONS.md) for all inputs and Windows F1–F11 equivalents.

## Console menu and OS services

Open **Settings -> Console**. Its lists use shared spoken labels and item indices.

- **System and battery:** actual available battery percentage, brightness and
  CFW name. Missing or invalid readings are unavailable, never a fake 0%.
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

Brightness/dimming uses standard backlight sysfs or the H700 legacy display
interface when readable/writable. Original brightness is restored on a normal
application exit. An OS power cut or forced kill requires separate validation.

| OS | Integration path | Limits |
| --- | --- | --- |
| Knulli | `knulli-*` / compatible `batocera-*`, BlueZ/HCI, PulseAudio | Primary target; hardware and frontend accessibility not yet accepted |
| ROCKNIX | `rocknix-bluetooth`, BlueZ, `nmcli`, PulseAudio-compatible server | Version/service dependent; hardware untested |
| muOS / MustardOS | BlueZ and its init helper; mounted storage and backlight; temporary idle-setting adapter | Its custom Wi-Fi profile service is not yet integrated; audio depends on installed services |
| Stock / other OS | Generic available Linux interfaces only | No claim of an installable stock-OS package or working Bluetooth audio |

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
