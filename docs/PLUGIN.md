# Motor Music

Experimental: turn a MIDI file or your own notes into a motor melody for the Bambu Lab X1 Carbon.
Listen on your computer, then send the song as a job of its own. Two test files have played on a printer; no song made with this version has yet.

A stepper motor hums while it turns, and the faster it turns, the higher the note. Motor Music moves the head at the speed of each note. A song sends no heating and no extrusion.

### Before you start
- **Bambu Lab X1 Carbon with a 0.4 mm nozzle only.** With any other printer preset, or an X1 Carbon preset with another bed size, height, structure or nozzle or with motion limits the plugin cannot use, you can write and listen, but the tab makes no printer file.
- **The build plate must be on the printer and empty.** The job asks the bed to go down by up to 30 mm, and the head then travels above it, so a print left on the plate can be hit.
- **Opening a song closes your open project.** Save it, and any presets you changed, before you select the X1 Carbon preset. If a model with unsaved changes is open when you open a song, the tab also writes a copy and shows its path. That has brought work back in one test, described under What has been checked.
- Stay beside the printer while it plays. Its screen has Stop.

### How to install
On the plugin's Orca Cloud page, press **Subscribe**, sign in to OrcaSlicer 2.5.0 or later with the same account, then activate the plugin on the Plugins tab. The **Motor Music** tab then appears.

### Your first melody
1. In **Prepare**, select the **Bambu Lab X1 Carbon** preset with the 0.4 nozzle.
2. Open the **Motor Music** tab. **First melody**, 8 seconds long, is already loaded. Press **Play here** to hear an electronic preview on your computer.
3. Press **Make printer file**.
4. Look at the printer. When the plate is on it, empty, and nothing is in the way, tick the box in step 2 of the tab.
5. Press **Open for Print plate**. If OrcaSlicer asks how to open the file, choose **Open as project**, then OK. The answer it suggests, Import geometry only, opens nothing. If it asks to save your project or presets, save them.
6. Check **Preview**. The plate is empty, Slice plate is gray and **Print plate** is on: that is how a song looks. Every song looks like that, so also compare OrcaSlicer's window title with the name in step 4 of the tab. If the title shows another name, or you still see your model, this song did not open; repeat steps 4 and 5.
7. Press **Print plate**, which opens OrcaSlicer's send window. Check there that the printer is your X1 Carbon with a 0.4 mm nozzle, turn every calibration and the timelapse off, then send. The song declares one PLA filament and uses none.

The job takes about 40 seconds by the plugin's estimate: it asks the printer to lower the bed and home the head, and then it plays. It ends with the head at the center and does not ask the bed to come up again.

### Back to printing
1. Press **Prepare**. OrcaSlicer asks whether to close the song file; Yes gives you a new, empty project.
2. Look under the steps in the tab. If it shows **Project copy with your unsaved changes**, that file holds your project with the changes you had not saved, as it was at the time in its name. To get them back, open the copy and save it somewhere else. If it says **Project copy from an earlier song**, the last song needed no copy, and the one shown is older. If it shows none, open your own project.
3. Check the printer, the plate type and the presets before you slice. A song file carries the presets, plate type and filament colors you had when the tab wrote it, so they should be as you left them.

### Your own songs
- **Import MIDI** reads .mid and .midi files. The highest note at each moment goes to **Melody** and the lowest to **Middle**. Drums are left out, and notes outside the printer's range move by octaves. A file can hold up to 4,000 notes.
- Click to add a note, drag to move it, drag its right edge to lengthen it, right-click to delete it. Gray rows are out of the printer's range.
- A note that cannot play gets a red frame. **Remove notes that cannot play** takes all of them out at once and keeps as much of the melody as it can.
- A song can be up to 5 minutes long. **Save** keeps it in the plugin's own folder as a MIDI file, and asks before it replaces another saved song. The question appears right under the button, which then reads **Replace**, and only pressing it replaces the saved song; March and march count as the same name. Names use letters, digits, spaces, - and _, up to 40 characters. OrcaSlicer blocks names that contain conf, cert or secret, so "Concert" has to be called something else. A song without notes is not saved. When a song cannot be saved, the reason appears under the button too.
- **First melody**, **Import MIDI**, **New** and **Open** replace the notes on the screen without asking, so save your song first.
- When one lane changes its note, the other pauses for a moment, because the head stops between notes. Long notes break briefly where the head turns around.

### Tune the pitch (optional)
The pitch is an estimate, and nobody has measured it yet, so a song may sound higher or lower than **Play here**. **Make tuning file** makes a job that plays one note four times. Send it like a song, read the note with a tuner app on your phone, and enter what the app shows. The tuning file has not been played yet either.

### What keeps the printer safe
- Before a file is written, every command of the song is checked against a short list. Anything else stops the export: heating, extrusion, a command from another printer family, or a move outside the allowed box or above the speed limit.
- The box and the start of a job are fixed for the X1 Carbon. They do not follow an edited preset: a preset the plugin cannot use gets no file, never another start.
- During the music, the song keeps the head at least 40 mm in from every edge of the plate, and the song never sends the nozzle to the plate.
- A song asks for at most 150 mm/s on each axis and an acceleration of at most 2,000 mm/s². How the printer's firmware applies that acceleration to moves without extrusion is not known. The X1 Carbon profile in OrcaSlicer allows 500 mm/s and 20,000 mm/s².
- The file also holds your own OrcaSlicer settings, start and end G-code included, because OrcaSlicer needs settings to open it. They are not part of the song, and the check does not cover them.
- A process preset that names a script or a plugin for finished G-code is refused, because nobody has tried whether it would change a song after the check. If the tab cannot read that setting, it makes no file either.
- The tab prepares one job at a time and asks you to confirm the empty plate each time. When the notes, the tuning or the printer values the tab reads change, the job has to be made again. A song that is already open in OrcaSlicer stays as it was.

The plugin cannot see the plate, cannot tell which nozzle is in the printer, and does not control the calibrations OrcaSlicer offers when you send.

### What has been checked
- **On a printer:** two test files, one with one voice and one with two, were sent from OrcaSlicer 2.5.0 and played on an X1 Carbon in November 2026. This version still writes the G-code of both byte for byte. They asked for up to 105 mm/s. The first melody uses the same types of G-code commands as the two-voice file and asks for up to 100 mm/s, before any tuning; your own songs can ask for more, up to the 150 mm/s limit.
- **Not on a printer:** the first melody, the tuning file, an imported song, or anything else made with this version.
- **In OrcaSlicer:** on January 2, 2027 this version ran in OrcaSlicer 2.5.5 on Windows with an X1 Carbon preset, and all nine scripted runs passed. The tab loaded, a MIDI file was imported, and the first melody opened on an empty plate, in place of a saved project and in place of another song. After **Import geometry only** the tab said that the song was not open. Save asked before it replaced a song, and a process preset with a script got no printer file. Nothing was sent to a printer.
- **In OrcaSlicer 2.5.3, with a test build from December 26, 2026 only:** one ordinary cube was sliced before and after a song, and the G-code was the same apart from the time, the pictures and the object numbers. A song was also opened while a project held one added cube that was not saved. The question about saving was answered No, and the tab's copy, opened after the song, held both cubes. OrcaSlicer was set to ask how to open project files, its default, and no preset had unsaved changes.
- **Not tried in OrcaSlicer:** the messages for a song that cannot be saved and for a wrong tuner reading, getting other kinds of unsaved work back from a copy, presets with unsaved changes, the send window with a song of this version, OrcaSlicer set to always open or always import project files, OrcaSlicer 2.6.0-dev, macOS and Linux.
- Automatic tests cover MIDI import, the note limits, the printer files and the safety check.

Version 1.0.0 waits for one thing: the first melody, made with the released plugin, played on an X1 Carbon.

### Left out until it has worked on a printer
Earlier versions had settings that no recorded run has shown to work. They are not in this version: any volume other than the one the test files used, a third voice on the Z motor with its own tuning, and Bambu's built-in tones (`M1006`), which an X1 Carbon refused twice with error `0500-4002`. A song saved with bass notes still opens; **Remove notes that cannot play** takes them out.

### If something goes wrong
- **Make printer file is gray:** read the note under the printer preset, add a note, or remove the notes with a red frame.
- **"This preset differs from the supported X1 Carbon":** select the original Bambu Lab X1 Carbon 0.4 nozzle preset in Prepare.
- **"This preset has motion limits Motor Music cannot use":** select the original preset, as above.
- **"Motor Music could not check whether your process preset changes finished G-code":** select another process preset in Prepare.
- **"The printer selected in OrcaSlicer is not an X1 Carbon":** select your X1 Carbon on the Device tab.
- **Nothing opens:** confirm the plate again, open **Open the file yourself** under the steps, press **Write the file** and **Copy path**, then choose File > Open Project (Ctrl+O) in OrcaSlicer right away and paste it. The file carries your settings, and a project copy your work, as they were when you pressed the button. On macOS and Linux this is the only way, and nobody has tried it there.
- **Your model is still on the plate:** OrcaSlicer imported only geometry. Confirm the plate again, press **Open for Print plate** and choose **Open as project**.
- **"Failed to start print job":** this was shown once for a job that had been sent and played. Look at the printer before you send again: the job may be running.

### Notes
- Open songs from the tab, not from OrcaSlicer's list of recent files. An old file carries the settings you had back then, and nobody asks about the plate. The tab removes its earlier printer files when it writes a new one, and all of them when it first opens after a restart.
- The tab never deletes a project copy. The copies are in the folder `project copies` inside the plugin's own folder; delete the ones you no longer need.
- The file names a 0.4 mm nozzle and one unused PLA filament.
- Songs, tuning and printer files stay on your computer, in the plugin's own folder. The plugin sends nothing over the network. **Print plate** opens OrcaSlicer's send window, and OrcaSlicer sends the job when you confirm there.
- If you import a song somebody else wrote, its rights are yours to check before you share a recording.
- Not made or endorsed by Bambu Lab or the OrcaSlicer project.
- Free and open source, GPL-3.0-or-later. Source, issues and releases on GitHub: [barismert98/orcaslicer-motor-music](https://github.com/barismert98/orcaslicer-motor-music)

Played something? Leave a comment and say which printer, which song and how it sounded. If it was the first melody on an X1 Carbon, you may be the first to hear it.
