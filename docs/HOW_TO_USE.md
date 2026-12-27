# Motor Music

Convert a MIDI file into standalone stepper motor music for your Bambu Lab X1 Carbon.

### 1. Choose a MIDI file
Open **Motor Music**, load your MIDI file, and pick safe speed/volume settings.

![Motor Music tab](images/tab.png)

### 2. Prepare the standalone job
Generate the standalone G-code or 3MF job directly inside OrcaSlicer.

![Prepared standalone Motor Music job](images/step2-prepared.png)

### 3. Verify and play
Confirm the build plate is completely empty, then run the standalone job.

![Motor Music melody path preview](images/first-melody-path.svg)

*Safety: X1 Carbon only. Keep the build plate completely empty before playing. Volume above 50 is untested; built-in `M1006` tones are experimental.*

License: [GPL-3.0-or-later](../LICENSE)
