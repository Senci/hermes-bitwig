# Sidechain ducking

Turning a track down for a moment so that the kick has room. This page holds for any genre; tempo-specific targets are in the [genre pages](../SKILL.md#genres).

- **Measured**: recorded from Bitwig 6.1.10 (Linux, Flatpak).
- **Calculated**: simulated from a recorded kick, not heard.
- **Reported**: stated by the linked source.

## Before you duck

1. Trim the kick and the bass notes only where they overlap, and duck what is left. Do not shorten the bass further than that: tight does not mean short.
2. Work out the time you have: one 16th is 15000 / BPM milliseconds, 125 ms at 120 BPM. The gain should be back when the next note that matters starts.

## Choose a way

All three use Bitwig's own devices.

| Want | Way |
|---|---|
| A simple duck; start here | A. Audio Sidechain modulator |
| An exact cut that follows the kick's length | B. FX Grid patch |
| The same curve on every hit, audible pumping | C. Note Sidechain modulator |

The bridge can insert Tool and FX Grid, but it has no tool that adds modulators, builds Grid patches or picks a sidechain source. Ask the user to do that part in Bitwig, and give them the steps below.

### A. Audio Sidechain modulator

1. Put a Tool device after the bass and add the Audio Sidechain modulator to it.
2. Choose the kick as its source.
3. Map it negatively to the Tool's volume.
4. Start with a low rise and fall. Raise the fall until the distortion is gone; too much of it makes the timing loose.

Reported: Polarity Music [recommends this](https://polarity.me/posts/polarity-music/2024-10-28-ringmod-sidechain-in-bitwig/) as the simple default. We have not measured it.

### B. FX Grid patch

Put an FX Grid after the bass and build:

```
Audio Sidechain (kick, PRE) > Gain (dB) > Abs > Follower RF (Peak) > Clip (0 dB) > Subtract: Constant 1 minus this signal
Audio In > Multiply with the result of Subtract > Audio Out
```

- Put Gain, Rise and Fall on the device's remote-control page.
- The device's Mix sets how deep the cut can go: 100 % allows silence, 85 % leaves about -16 dB.
- More gain cuts deeper and also longer.

Start with Gain +6 dB, Rise 0.1 ms, Fall 8 ms, then fit it to the kick. Calculated for a 75 ms kick that peaks at 0.89 (full scale is 1), Mix 100 %:

| Gain | Fall | Cut during the kick | 100 ms after its start |
|---|---|---|---|
| 0 dB | 12 ms | only about 13 dB, with ripple | 0.7 dB down |
| +6 dB | 8 ms | full, no ripple | 0.6 dB down |
| +6 dB | 20 ms | full, no ripple | still 4.3 dB down |

Measured on a synth group, approximately (real-time recording, noise about 2 dB), with Gain 0 dB, Rise 0.1 ms, Fall 20 ms: -7.6, -16.2, -12.6 and -4.8 dB in the first four 25 ms steps from the kick's start, back to normal at 100 ms.

### C. Note Sidechain modulator

1. Put a Tool device after the bass and add the Note Sidechain modulator to it.
2. Choose the kick track's notes as its source.
3. Map its ADSR envelope negatively to the Tool's volume. The envelope is the shape of the duck.

It follows the notes, not the sound: it needs a kick played by notes, and a longer kick sample does not lengthen the duck. We have not measured it.

### Not the default

- **Raw ring modulation**, the rectified kick without smoothing (Audio Rate modulator with Rectify). Reported by Polarity: it leaks and distorts, how much depends on the two sounds. Use it as an effect.
- **Kilohearts Compactor**, a plug-in for the same job. Reported by its maker: [10 ms of latency per instance](https://kilohearts.com/blog/compact_mixing_with_kilohearts_compactor), and [system requirements](https://kilohearts.com/docs/system_requirements) that name only Windows and macOS. Not tested.

## Rules for all three

- Use one envelope for the left and right channel, or the stereo image moves with every kick.
- `bitwig_set_device_parameters` reaches a modulator's or patch's knobs only after they were added to the device's remote-control page. If a knob is missing there, ask the user to add it.
- To duck another track the same way, let the user copy the finished device: the copy keeps its sidechain source.

## Measure it

Do this only when the user wants it checked. The tools cannot record or export audio, so the user does that part.

1. Read and note the pan of both tracks. Pan the kick hard left and the ducked track hard right with `bitwig_set_track`. One file then holds both on the same clock.
2. Use Bitwig's offline export, not a real-time recording: on a busy computer ours had dropouts. Export the same bars twice with the duck off. The difference between these two is the noise of the method; smaller effects mean nothing.
3. Export them again with the duck on. Compare the right channel with the duck off, in steps of 25 ms from each kick's start.
4. Set both pans back to the noted values and read them back.

Good means: the cut covers the kick, there is no ripple in it, and the level is back when the next important note starts. Whether it sounds right is for the user to hear.
