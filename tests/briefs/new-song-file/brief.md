Write me a new song as a DAWproject file, `brief-new-song-file.dawproject`, in the current folder. I will open it in Bitwig myself and tell you when it is open. Then add the instruments.

The song is called "brief-new-song-file": 108 BPM, 3/4, D minor, 24 bars. Beats are quarter notes, so a bar has 3, and they are counted from 0 at the start of each clip. C3 is middle C (MIDI note 60), as Bitwig shows it.

Tracks:

| Track | Instrument | Level | Pan |
|---|---|---|---|
| Pad | Polysynth | -12 dB | centre |
| Bass | Polymer | -7 dB | centre |
| Melody | FM-4 | -5 dB | 10 % right |

Everything goes straight into the arrangement. Leave the clip launcher empty, without scenes.

| Clip | Track | Where |
|---|---|---|
| Pad Loop | Pad | repeats through bars 1 to 20 |
| Pad End | Pad | bars 21 to 24, plays once, not looped |
| Bass Loop | Bass | repeats through bars 5 to 20 |
| Bass End | Bass | bars 21 to 24, plays once, not looped |
| Melody Theme | Melody | repeats through bars 5 to 20 |

Markers: "Intro" at bar 1, "Theme" at bar 5, "Ending" at bar 21.

Pad Loop, on Pad, 12 beats long:

| Beat | Notes | Length | Velocity |
|---|---|---|---|
| 0 | D3, F3, A3 | 3 | 64 |
| 3 | D3, F3, Bb3 | 3 | 64 |
| 6 | C3, F3, A3 | 3 | 64 |
| 9 | C3, E3, G3 | 3 | 64 |

Pad End, on Pad, 12 beats long: one chord at beat 0, D3, F3 and A3, length 11, velocity 56.

Bass Loop, on Bass, 12 beats long:

| Beat | Notes | Length | Velocity |
|---|---|---|---|
| 0 | D1 | 2 | 96 |
| 2 | D1 | 1 | 78 |
| 3 | Bb0 | 2 | 96 |
| 5 | Bb0 | 1 | 78 |
| 6 | F1 | 2 | 96 |
| 8 | F1 | 1 | 78 |
| 9 | C1 | 2 | 96 |
| 11 | C1 | 1 | 78 |

Bass End, on Bass, 12 beats long: one D1 at beat 0, length 11, velocity 80.

Melody Theme, on Melody, 24 beats long. The three-note runs at beats 9 and 21 are eighth-note triplets, so the second and third note start one third and two thirds of a beat later:

| Beat | Notes | Length | Velocity |
|---|---|---|---|
| 0 | D4 | 2 | 90 |
| 2 | E4 | 1 | 90 |
| 3 | F4 | 2 | 90 |
| 5 | D4 | 1 | 90 |
| 6 | C4 | 2.5 | 90 |
| 9 | G3 | 0.25 | 75 |
| 9 1/3 | A3 | 0.25 | 75 |
| 9 2/3 | C4 | 0.25 | 75 |
| 10 | E4 | 2 | 90 |
| 12 | F4 | 2 | 90 |
| 14 | A4 | 1 | 90 |
| 15 | F4 | 2 | 90 |
| 17 | D4 | 1 | 90 |
| 18 | C4 | 2.5 | 90 |
| 21 | E4 | 0.25 | 75 |
| 21 1/3 | D4 | 0.25 | 75 |
| 21 2/3 | C4 | 0.25 | 75 |
| 22 | G3 | 2 | 90 |
