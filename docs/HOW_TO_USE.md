# How to Use Motor Music — v0.7.0

## Safety Warnings

> **Bambu Lab X1 Carbon with a 0.4 mm nozzle only. Install the build plate and empty it completely. Stay beside the printer with Stop within reach.**
>
> The job requests up to 30 mm of downward bed travel and homes the head. Check clearance for both. The song never commands nozzle contact with the plate. Stop if the nozzle approaches contact or anything obstructs motion.

- Turn off every calibration and timelapse in the send window. The plugin cannot verify the physical nozzle, plate, or clearance.
- **Volume above 50 is untested.** Version 0.7.0 uses the tested setting of 50 and has no volume control.
- **Built-in tones (M1006) are experimental and unavailable in this release.** An X1 Carbon rejected them twice with error `0500-4002`.
- Two earlier test files played on an X1 Carbon. No song produced by this release has a recorded printer run.

## What You Need

Use OrcaSlicer 2.5.0+ and the original X1 Carbon 0.4 mm nozzle preset for printer output. You can edit and listen with other presets. Start with the built-in melody, your own notes, or a `.mid` or `.midi` file.

## Install from OrcaCloud or GitHub Release

- **OrcaCloud** — Find Motor Music in the [plugin hub](https://cloud.orcaslicer.com/app/plugins/plugin-hub), press **Subscribe**, sign in to OrcaSlicer with the same account, and activate it on the **Plugins** tab.
- **GitHub** — Download the 0.7.0 `.whl` file from [Releases](https://github.com/barismert98/orcaslicer-motor-music/releases). Use OrcaSlicer's **Plugins** menu to install the local file, then activate Motor Music.

## Step-by-Step Quick Start

1. Save your project and any changed presets. Opening a song replaces the current project. In **Prepare**, select the supported X1 Carbon preset.
2. Open **Motor Music**. The eight-second **First melody** is ready. Press **Play here** to hear a computer preview.
3. Press **Make printer file**. Check the physical printer, then tick the box confirming that the plate is installed and empty and the head and bed can move freely.
4. Press **Open for Print plate**. If prompted, select **Open as project**, then **OK**. A song has no geometry to import.
5. Verify **Preview** shows an empty plate, **Slice plate** is gray, and **Print plate** is enabled. Compare the window title with the name in step 4 of the tab. If it differs, do not send.
6. Press **Print plate**. Verify the destination printer and nozzle, turn off all calibrations and timelapse, then send and watch the entire job.
7. After playback, select **Prepare** and answer **Yes** to close the song. Reopen your project and check the printer, plate type, and presets. If needed, open **Project copy with your unsaved changes** and save it elsewhere.

## Controls, Modes & Options

| Control | How to use it |
| --- | --- |
| **Import MIDI** | Import up to 4,000 notes. The highest simultaneous note goes to **Melody** and the lowest to **Middle**. Drums are skipped. Out-of-range pitches shift by octaves. |
| **Melody** and **Middle** | Select a lane. Click to add, drag to move, drag the right edge to resize, and right-click to delete. Gray rows are outside that lane's range. |
| **BPM** and **Grid** | Set tempo from 40 to 240 beats per minute. Snap notes to **1/4**, **1/8**, or **1/16**. Use **–** and **+** to zoom. |
| **Remove notes that cannot play** | Remove red-framed notes. Save a copy first if you want to preserve the arrangement. |
| **Save**, **Replace** | Save a local MIDI file. Confirm an overwrite with **Replace**. **First melody**, **New**, **Open**, and **Import MIDI** replace the notes on screen without asking. |
| **Tune the pitch (optional)** | **Make tuning file** prepares four repetitions of a target 440 Hz tone. Follow the same safety and send steps. Enter the tuner reading and press **Apply**, or use **Reset**. This test has no recorded printer run. |

### Three-voice arrangements

Earlier arrangements can contain **Melody**, **Middle**, and **Bass**. Version 0.7.0 only plays the two head motors. The third voice used the Z motor and could involve nozzle contact. An older song can still open. Save the original separately and use **Remove notes that cannot play** to clear unsupported notes before export.

### Standalone G-code and 3MF output

The tab packages checked G-code as a standalone `.gcode.3mf` printer job. It offers no separate raw `.gcode` export. The job requires no slicing, heating, or extrusion. The listed PLA filament is unused.

For manual opening, complete steps 1 and 2 **in the tab**, expand **Open the file yourself**, then press **Write the file** and **Copy path**. Immediately use **File** > **Open Project** and paste the path. This is the only route on macOS and Linux and remains untested there.

## Safety & Limitations

- Songs can last up to five minutes. During playback the head stays at least 40 mm from each plate edge. Requests are capped at 150 mm/s per axis and 2,000 mm/s² acceleration. Firmware behavior may differ. The two hardware tests reached at most 105 mm/s.
- The plugin checks the song commands. Stored slicer settings are outside that check. A process preset with a finished G-code script or plugin blocks output.
- Rebuild and reopen after changing notes, tuning, or printer settings. An already open job retains its previous contents. Always open songs from the tab so you get a fresh plate check.

## Troubleshooting

- **Make printer file is gray.** Check the printer message, restore the original supported preset, add notes if needed, and fix red-framed notes.
- **The process check fails.** Choose a process preset without finished G-code post-processing.
- **Your model is still visible.** Confirm the empty plate again and reopen with **Open as project**. If necessary, use the manual opening steps above.
- **“Failed to start print job” appears.** Check the printer before retrying. The job may already be running.

## License

[GPL-3.0-or-later](../LICENSE).

## Screenshots

![Motor Music tab](images/tab.png)

![Motor Music loaded in OrcaSlicer](images/3-song-open.png)

![Prepared standalone job](images/4-prepare-after.png)
