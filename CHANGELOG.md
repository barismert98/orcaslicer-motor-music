# Changelog

## 0.7.1
This version is experimental. Two test files have played on an X1 Carbon, but no song made with this version has played on a printer. Version 1.0.0 waits for that: the first melody, made with the released plugin, played on an X1 Carbon.

- The note grid gives way when something opens below it. Before, "Open the file yourself" cut off its lowest rows and its scroll bar.
- When a preset allows no printer file, a line beside the gray button says where the reason is.
- The steps to the printer are shorter. The details open under the steps, and the warning about sending a job twice is always visible.
- When a song cannot be saved, the reason appears under the Save button. A song without notes is no longer saved, because it could not be opened again.
- In a narrow or short window, an error message scrolls into view.
- A tuner reading that cannot be right is answered with the range in Hz that can be.
- A printer preset with a value the tab cannot read no longer stops the tab. It gets no printer file, and you can still write and listen.
- The check before export also refuses every character that is not plain text, because a printer could read another number or command there.
- A song file names OrcaSlicer 2.5.5 when the running version cannot be read.

## 0.7.0
This version is experimental. Two test files have played on an X1 Carbon, but no song made with this version has played on a printer. Version 1.0.0 waits for that: the first melody, made with the released plugin, played on an X1 Carbon.

- A first melody is loaded when you open the tab. Listen to it, check it, confirm that the plate is empty, and open it: the steps are numbered in the tab.
- Opening a song should no longer change your plate type, presets or filament colors. Before, each file carried settings of its own, and OrcaSlicer kept their plate type and filament colors after the song was closed. Now a file carries the settings you have when you open it.
- Opening a song closes your open project, so save it first. If a model with unsaved changes is open, the tab also writes a copy and shows its path.
- Printer files need a Bambu Lab X1 Carbon preset with the supported bed size, height, structure and 0.4 mm nozzle. Before, the tab also wrote files for other printers, with a start that was never tried. On another printer you can still write and listen.
- The limits of the X1 Carbon are fixed in the plugin. An edited preset with a larger bed, or with motion limits the plugin cannot use, gets no file.
- Settings with no recorded run on a printer are gone: volumes other than the one the test files used, the bass voice on the Z motor with its tuning, and Bambu's built-in tones (`M1006`), which an X1 Carbon refused.
- The tab writes a printer file only after you confirm the empty plate, and asks again each time. Printer files left in the plugin's folder from an earlier start of OrcaSlicer, 0.6 included, are deleted.
- When the notes, the tuning or the printer values the tab reads change, the file has to be made again.
- Each printer file has a name of its own. OrcaSlicer's window title shows it, so you can tell which song is open.
- The tab says when your model is still on the plate and the song did not open.
- Save asks before it replaces a different saved song, also when only upper and lower case differ.
- "Remove notes that cannot play" cleans up an imported song in one step.
- The check before export is stricter. It now also refuses commands from another printer family, zero or unreadable speeds, a repeated axis, a second homing, and a process preset that names a script or a plugin for finished G-code or whose setting cannot be read.
- Buttons, notes and grid lines are easier to read in OrcaSlicer's light and dark themes.
- The test song is replaced by a melody written for the plugin.
- Songs and tuning saved by 0.6 can still be read. Bass notes in a saved song have to be removed before it can play.

## 0.6.1
- First public version, under GPL-3.0-or-later.

## 0.6.0
- A sound choice with Bambu's built-in tones (removed in 0.7.0).

## 0.5.0
- A Volume slider from 0 to 100.

## 0.3.0
- Bed size and speed limits come from the OrcaSlicer printer preset. Tuning is kept for each printer.

## 0.2.0
- A note editor with three lanes, sound preview, tempo and grid. Songs are saved and opened as MIDI, and "Open for Print plate" hands the file to OrcaSlicer.

## 0.1.0
- MIDI import, a tuner, and one or two voices on the head's motors.
