<p align="center"><img src="branding/logo-320.png" width="96" alt="Motor Music logo"></p>

# Motor Music

**Experimental.** Two test files have played on a Bambu Lab X1 Carbon. No song made with this version has played on a printer yet.

![The Motor Music tab: the first melody in the note editor, and the five steps to the printer with the song checked and the plate confirmed](docs/images/tab.png)

Turn a MIDI file or your own notes into a melody for the motors of a **Bambu Lab X1 Carbon**, from a tab in OrcaSlicer. A first melody is already there. Listen on your computer, then send the song to the printer as a job of its own.

A stepper motor hums while it turns, and the faster it turns, the higher the note. Motor Music moves the head at the speed of each note. A song sends no heating and no extrusion.

![The path of the head during the first melody, drawn on the build plate from above](docs/images/first-melody-path.svg)

*The path the first melody asks the head to take, drawn from the printer file: from blue at the start to coral at the end.*

## How to install

Find Motor Music on the [Orca Cloud plugin hub](https://cloud.orcaslicer.com/app/plugins/plugin-hub). On the plugin's Orca Cloud page, press **Subscribe**, sign in to OrcaSlicer 2.5.0 or later with the same account, then activate the plugin on the Plugins tab. The **Motor Music** tab then appears.

## Before the first song

- **Printer:** the Bambu Lab X1 Carbon with a 0.4 mm nozzle only. The tab makes a printer file only with an X1 Carbon preset of the supported bed size, height, structure and nozzle. With another preset you can write and listen.
- **Plate:** on the printer and **empty**. The job asks the bed to go down by up to 30 mm, and the head then travels above it.
- **Your project:** opening a song closes it, so save it first. If a model with unsaved changes is open, the tab also writes a copy and shows its path.
- **You:** stay beside the printer. Its screen has Stop.

Requires OrcaSlicer 2.5.0 or later. The first melody step by step, what keeps the printer safe, and what has and has not been tried are in [docs/PLUGIN.md](docs/PLUGIN.md). What changed is in [CHANGELOG.md](CHANGELOG.md).

[How to Use](docs/HOW_TO_USE.md) is a short guide with screenshots.

## License

Free and open source, GPL-3.0-or-later. Not made or endorsed by Bambu Lab or the OrcaSlicer project.

Also on [Orca Cloud](https://cloud.orcaslicer.com/app/plugins/shared-plugins/34a759ca-40e0-4efd-88ec-2781f65a24f4).
