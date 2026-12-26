### What it does

Motor Music maps notes to printer movement and packages the job as a separate `.gcode.3mf` file. Use the Melody, Middle, and Bass lanes to arrange parts.

### Safety

- **Bambu Lab X1 Carbon only.** Install an empty build plate. Remove prints, tools, and debris. Keep clear of the moving head and bed.
- **Clean the cold nozzle first.** Z tuning and motion jobs with bass home Z. The nozzle touches the plate once, and the bed moves during bass playback.
- **Check Volume before every job.** Settings persist. Values above 50 are untested. Stay at or below 50 and watch the first run.

### Quick Start

1. Save your current project. Select the X1 Carbon preset and open **Motor Music**.
2. Choose **Test song** or **Import MIDI**. Start with a short melody in **Motion** mode and leave Bass empty.
3. Select **Play** for a local preview. Check Volume, then select **Make printer file**.
4. Clear the installed plate and select **Open for Print plate**. The preview can look empty because the job extrudes nothing.
5. Select **Print plate**, turn off calibrations and timelapse, and send the job.

### Settings and modes

- **Motion** — Head movement produces the notes. One- and two-voice tests played on an X1 Carbon. A third voice uses the Z motor and requires Z tuning first.
- **Built-in tones** — The plugin writes Bambu M1006 commands intended to play tones without head travel during the notes. The job still includes startup movement. Two earlier test files were rejected with error `0500-4002`. The current implementation has not been tested on a printer.

### Requirements and limitations

Requires OrcaSlicer 2.5.0 or later. Direct job opening uses Windows. Three-voice motion playback is untested, and pitch accuracy has not been measured. The local preview cannot verify how the printer will sound.

### License

GPL-3.0-or-later.
