# RG35XX H with Knulli — Rockbox installation, speech and controls

[Polski](RG35XXH-KNULLI-PL.md)

For **Anbernic RG35XX H** and our **Mespeak r49 controls alpha 2, 2026-12-11**.
Checked against documentation and source on 2026-12-13. Physical-console
testing is still pending. Knulli menu wording can vary between releases.

## 1. Two independent speech systems

| Location | Reader | Activation |
| --- | --- | --- |
| Knulli menus / EmulationStation | OS screen reader, if included in the image | Start → System Settings → Screen Reader (Text to Speech) |
| Our Rockbox application | Talkbox with bundled Mespeak | Three short Select presses, or prepare the configuration in section 5 |
| PortMaster or another application | That application's own accessibility | Neither reader automatically makes it accessible |

Rockbox speech works offline using its bundled engine/data. It needs neither
system eSpeak installation nor prerecorded voice files. Knulli's reader uses a
separate system library; do not replace it with files from our application.

## 2. Prepare Knulli and the card

Skip this section if Knulli already runs.

1. Download the image specifically for **RG35XX H** from
   [Knulli releases](https://github.com/knulli-cfw/distribution/releases).
2. Extract and flash it to the intended microSD using an image-writing tool.
   Flashing erases the card's previous contents.
3. Boot with the system card in TF1 and TF2 empty for initial installation.
   Let installation finish.
4. Do not format partitions Windows cannot read. User files belong in SHARE,
   not the BATOCERA boot partition.

See [installation](https://knulli.org/play/install/),
[RG35XX H](https://knulli.org/devices/anbernic/rg35xx-h/) and
[second-card setup](https://knulli.org/play/add-games/second-sd-card/).
After changing data storage, use `roms/ports` on the active SHARE.

Default Knulli navigation is A confirm, B back, D-pad select, Start main menu.
On the RG face buttons, A is east, B south, X north and Y west.
See [Knulli basic inputs](https://knulli.org/play/basic-inputs/).

## 3. Speech in Knulli itself

The source places its switch under **Start → System Settings → Screen Reader
(Text to Speech)**, rather than User Interface Settings. Enable it, leave the
menu and check spoken navigation. For Polish choose **System Settings →
Language → Polish**.

**A missing switch does not establish an operating mistake.** It is compiled
conditionally and shown only when the speech library initializes. Source
support does not establish that every prebuilt H700 image contains it. We have
not verified an installed console image. Installing our app does not add a
missing reader to the Knulli frontend.

### Optional saved setting before frontend startup

For an image that **already supports TTS**, the saved setting is:

```xml
<bool name="TTS" value="true" />
```

It belongs inside the existing `<config>` in:

```text
/userdata/system/configs/emulationstation/es_settings.cfg
```

Relative to SHARE this is `system/configs/emulationstation/es_settings.cfg`.
Edit only while EmulationStation is closed, for example after normal shutdown
using a system able to read that card's filesystem. Preserve a personal backup
first. Update the existing TTS entry or add one, keeping other settings and
valid XML. Boot again. A running frontend can overwrite concurrent edits on
exit. This flag cannot install an omitted speech engine.

Sources: [menu](https://github.com/knulli-cfw/batocera-emulationstation/blob/10834d004ec3de0808703b46220b6a8574d53218/es-app/src/guis/GuiMenu.cpp),
[speech and Polish voice](https://github.com/knulli-cfw/batocera-emulationstation/blob/10834d004ec3de0808703b46220b6a8574d53218/es-core/src/TextToSpeech.cpp),
[settings serialization](https://github.com/knulli-cfw/batocera-emulationstation/blob/10834d004ec3de0808703b46220b6a8574d53218/es-core/src/Settings.cpp),
[configuration path](https://github.com/knulli-cfw/batocera-emulationstation/blob/10834d004ec3de0808703b46220b6a8574d53218/es-core/src/Paths.cpp).

Without a working OS reader, initial networking and selecting the port may
require another person's assistance. You can still prepare Polish Rockbox
speech before launching it, as described in section 5.

## 4. Networking, PortMaster and computer access

1. Open **Start → Network Settings** in Knulli. Enable Wi-Fi, choose the SSID,
   enter its key and leave the menu. Check the displayed IP address.
2. Install PortMaster through **Start → Device Settings → Install Portmaster**.
   Older images may instead offer `Install.PortMaster` in **Ports**.
3. For network file transfer enable **Start → System Settings → Services → SAMBA**.
   Newer releases need not enable file sharing by default.
4. In Windows Explorer enter `\\KNULLI\share`, or `\\IP_ADDRESS\share` using
   your console's actual address. If credentials are requested, use `root` and
   the console's current password, shown under System Settings → Security.

Sources: [networking](https://knulli.org/configure/networking/),
[PortMaster](https://knulli.org/systems/portmaster/) and
[file transfer](https://knulli.org/play/add-games/network-transfer/).
Installing/updating PortMaster needs Internet; local Rockbox playback and
speech do not.

## 5. Install the correct Rockbox package

Download **`rockbox-mespeak-r49-rg35xxh-alpha7-20261226-portmaster.zip`** from
[our release](https://github.com/Pates2004/rockbox-accessible/releases/tag/mespeak-r49-rg35xxh-alpha7-20261226).
Files named `win` are PC simulators; `source.tar.gz` contains source code.

Extract to `share\roms\ports`, corresponding to `/userdata/roms/ports`:

```text
roms/ports/
  Rockbox Accessible.sh
  rockbox-accessible/
    rockbox
    Accessible-Polish.cfg
    .rockbox/
      config.cfg
      espeak-data/
      langs/
      rocks/
```

Keep both top-level ZIP items. Do not insert another archive-named directory
or omit `.rockbox`. Our entry is **Rockbox Accessible**; the ordinary PortMaster
catalogue entry named `Rockbox` does not install our additions.

### Polish speech from the first launch

Before starting the fresh installation, open this extracted file on your PC:

```text
share/roms/ports/rockbox-accessible/.rockbox/config.cfg
```

Change these **two existing lines**:

```ini
lang: /.rockbox/langs/polski.lng
tts enabled: on
```

Preserve everything else, including `volume: -25` and the enabled accessibility
shortcut. Save plain UTF-8 as `config.cfg`, without a `.txt` extension. Only your
extracted installation is customized; the original ZIP still defaults to
English with Talkbox off.

### Alternatively, enable speech after startup

1. Launch **Ports → Rockbox Accessible**.
2. Once the main menu has loaded, press and release **Select three times**
   quickly, within the 300 ms multi-press window. Do not hold it or use the
   console's physical F/Fn button for this sequence.
3. Talkbox starts in English. Another triple press switches it off.
4. In **Files**, browse to `rockbox-accessible` and open `Accessible-Polish.cfg`
   to import the Polish profile. Alternatively select Polish in language
   settings. If the CFG is hidden, enable showing all files in File View settings.

If the port is missing after copying, use **Start → Game Settings → Update
Gamelists** in Knulli. Initially navigate Rockbox using the **D-pad**: both
sticks intentionally start unassigned.

## 6. Default Rockbox controls

These are physical button labels. Our launcher accounts for Knulli's AB/XY
mapping; leave the additional per-port button-swap option at its default.
Physical inputs still need console validation.

| Control | Menus and browser | Playback screen |
| --- | --- | --- |
| D-pad Up/Down | Previous/next item | Volume up/down |
| D-pad Left/Right | Context-dependent list paging | Short: previous/next track; hold: seek |
| A | Open/confirm | Play/pause; hold to stop |
| B | Back, e.g. parent directory | Playback menu |
| X | Browser to playback screen | Track information |
| Y | Main menu | File browser |
| Start, short | Context menu | Context menu |
| R1 | Quickscreen | Quickscreen; hold for pitch/speed |
| L1 | Context-dependent | Hotkey action; hold to stop |
| Select three times | Toggle Talkbox / selected accessibility services | Same |
| F/Fn/Guide, short | Lock/unlock keys | Same |
| Hold F/Fn/Guide | Exit Rockbox to Knulli, including while locked | Same |
| L2 + R2 together | Lock/unlock keys | Same |
| Hold Start + R2 together | Exit the app to Knulli | Same |
| Both sticks: directions and click | Unassigned until configured | Separate profile, also initially unassigned |
| Volume +/− | Rockbox volume; remappable | Same |
| Power | Knulli owns sleep/power management | Same |

Plugins can have their own controls. Raw-button plugins may need individual
remapping adapters. **Triple Select belongs to our app**, not Knulli's reader.
The physical console F/Fn button is different from the PC keyboard's F key.
The simulator uses F11 for physical F/Fn. Fn exits the application, not the
console. Other button activity cancels its pending standalone gesture.
Volume keys have a read-only Linux input path as well as SDL support; Knulli
may also respond to those system keys. No input grabbing or system handler
replacement is used. Physical behavior still needs handheld verification.

### Rockbox text entry

For an SSID, password or filename; Knulli's own keyboard has separate controls.

| Control | Action |
| --- | --- |
| D-pad | Select character |
| A | Insert selected character |
| Y | Delete character before cursor |
| L1 / R1 | Move text cursor |
| X | Change character page |
| Start | Accept completed text |
| B | Cancel text entry |

## 7. Map sticks and other buttons

Open **Settings → General Settings → System → Physical button settings**.

1. Select **Interface actions** or **Playback screen actions**. Background
   music does not make a menu use the playback-screen profile.
2. Find, for example, **Left stick up, Single press** and open it with A.
3. Choose **Up arrow**. Each stick's down/left/right/click is configured separately.
4. The change is a trial. **Confirm within 20 seconds**; cancellation or timeout
   restores the previous configuration.
5. Configure the second profile too if desired. Check one assignment before
   changing further controls.

Every available input has single/double/triple press and hold slots. Actions
also include volume, battery/time/summary announcements, menus and launch
targets. Stick directions are digital inputs rather than proportional pointer
movement.

The parent menu provides hold timing, reset of both profiles and the control
guide. Reset restores unassigned sticks, triple Select, short Fn to lock/unlock
and held Fn to exit the application. An older all-System Fn row inherits these
defaults; customized or fully unassigned Fn rows remain unchanged. Power remains
OS-owned. F/Fn/Guide and media buttons are assignable only if the OS actually
exposes them to the application.

## 8. Music, speech and accessibility settings

Copy recordings into a directory such as `share/Audio-Rockbox`. In **Files**,
browse there and press A on a recording. A plays/pauses on the playback screen;
B or Y returns to menus/files. Menu speech works while music plays in the
background. The factory configuration ducks music during speech.

Reader settings are under **Settings → General Settings → Accessibility →
Talkbox settings**. **Mespeak settings** contains synthesis parameters such as
language, speed, pitch and volume. The physical editor is under System instead.
RG35XX H has no touch-exploration menu.

For silence, check three independent volumes: Knulli system volume, Rockbox
volume and Talkbox volume. Check the current audio output too. Enabling speech
does not raise volume or select headphones automatically.

## 9. Bluetooth, Wi-Fi, battery, display and storage

Open **Settings → Console** in Rockbox.

- **System and battery:** available battery reading and brightness controls.
  Missing readings are reported as unavailable.
- **Bluetooth:** enable the radio, scan, put headphones in pairing mode, select
  the device and use available pairing/connection actions. Alternatively pair
  first in Knulli under **Start → Controller & Bluetooth Settings**, using manual
  device discovery.
- **Audio output:** select an output when the OS exposes it. Pairing,
  connection and audio routing are separate stages. For the first speech test,
  the speaker or wired jack is simplest.
- **Wi-Fi:** power, discovery/network selection or SSID/password entry, subject
  to the installed OS services.
- **Memory cards and USB drives:** browse mounted storage. Rockbox does not
  format cards or replace OS USB handling.

See [Knulli Bluetooth instructions](https://knulli.org/configure/bluetooth/).
Radio/headphones, battery, brightness, suspend, both cards and USB still need
physical RG testing. Establish local playback and speech before changing radio
or audio routing.

## 10. Exit, updates and settings recovery

Hold **Start + R2** until the app returns to Knulli. Then use the OS's normal
shutdown option. Test Power-button suspend separately; reliable audio resume
has not yet been established.

Personal settings live in `rockbox-accessible/.rockbox`, including `config.cfg`
and `accessibility.cfg`. Preserve needed settings, bookmarks and resume data
before updating. Install a complete release: core, codecs and plugins must
match. This generation uses plugin ABI `0xe008`; do not mix stock/older plugins.

Do not delete the whole `.rockbox` to fix one mapping. Try the editor's reset
first. If menus are unreachable, close the app and move `accessibility.cfg`
somewhere safe outside its active folder. The next launch uses factory button
bindings. This changes your app profile, not Knulli configuration.

## 11. Troubleshooting

| Symptom | Check |
| --- | --- |
| No Rockbox Accessible in Ports | Correct `roms/ports`, both ZIP items, no extra wrapper folder, Update Gamelists |
| Launch returns immediately to Knulli | Complete `.rockbox`, installed PortMaster, correct ARM64 package and `launch.log` |
| `control.txt` error | PortMaster installation; do not invent this file yourself |
| Launcher/binary `Permission denied` | Executable permissions and mount options; see below |
| No Knulli TTS switch | Section 3 conditions; app Talkbox may still work |
| Rockbox is silent | Triple Select after menu readiness, `tts enabled: on`, volumes and audio output |
| A stick does nothing | Factory default; map it in the appropriate profile |
| Mapping differs while music plays in background | Menus use Interface actions; playback profile requires the active playback screen |
| AB/XY swapped | Use our launcher and check Knulli's additional per-port swap option |
| Connected headphones are silent | OS audio output, headphone volume and Audio output menu |

For an executable-permission error in the standard location, use SSH
**on the console** to grant execution to these two exact files:

```sh
chmod +x "/userdata/roms/ports/Rockbox Accessible.sh" "/userdata/roms/ports/rockbox-accessible/rockbox"
```

Enable [SSH](https://knulli.org/configure/ssh/) through System Settings →
Services → SSH. Adjust paths if installed elsewhere. Do not run that command
in PC PowerShell. On a filesystem without Unix permission bits, `chmod` may
have no effect; the mount options must permit execution.

The app log is `/userdata/roms/ports/rockbox-accessible/launch.log`. Errors before
finding the application or PortMaster can occur before this log exists.
For a report include Knulli version, our package filename, install location
and the failing button or stage.

## 12. PC rehearsal and first-console checklist

Run `rockboxui.exe` from `installfiles/simwindows-rg35xxh`. Triple F toggles
Talkbox. Arrows are the D-pad, Enter/Space A, Backspace B, I X, J Y, G Start,
Q/E L1/R1, Z/C L2/R2, and `+`/`-` volume. F1–F5 represent left-stick
up/down/left/right/click; F6–F10 the right stick, F11 Guide and F12 help.
Hold G+C to exit. To import the Polish profile, copy `Accessible-Polish.cfg`
into `simdisk` and open it from Files. This simulator does not control PC
radios or qualify console hardware.

On the first console test check startup, Polish speech, A/B/D-pad, pause/seek,
one stick assignment, reset, Start+R2 exit, settings persistence on relaunch,
then headphones, Wi-Fi, battery, brightness, TF2/USB and suspend.

See the [general port guide](https://github.com/Pates2004/rockbox-accessible/blob/accessible/docs/ESPEAK-RG35XXH.md)
and [button editor documentation](https://github.com/Pates2004/rockbox-accessible/blob/accessible/docs/ACCESSIBILITY-BUTTONS.md).
This guide does not establish physical acceptance, complete Knulli/PortMaster
accessibility or full NVDA operation.
