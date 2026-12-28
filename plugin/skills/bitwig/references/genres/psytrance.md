# Psytrance

Parent page for its subgenres: a child page such as [forest-psytrance.md](forest-psytrance.md) wins where the two differ. Only genre values are here; the technique is in [sidechain-ducking.md](../sidechain-ducking.md).

These are the habits of the linked sources, mostly tutorials, not measurements of ours. **Inferred** marks our own conclusions. What the user asks for wins.

## Values

| Subject | Value |
|---|---|
| Tempo | [135 to 145 BPM](https://dj.dancecult.net/index.php/dancecult/article/download/1167/1002/) for full-on and progressive; subgenres differ |
| Kick | On every beat, its [tail tuned to the root](https://wtfplugins.com/en/learn/psytrance-kick/) |
| Bass | Never on the kick's 16th. Standard is [kick-bass-bass-bass](https://wtfplugins.com/en/learn/psytrance-bassline-patterns/): one kick and three bass 16ths per beat |
| Bass notes | Almost all on the root, each about 80 to 90 % of a 16th long |
| Bass variation | At most one move per bar: an octave jump, the flat second on the last 16th, the fifth or flat seventh at a phrase end, or a dropped note (same source) |
| Form | [Blocks of 16 bars](https://koorow.site/learn/psytrance-track-structure/). Changes in energy fall on bar 2, 4, 8 or 16 of a block, the biggest on 16 |

## Kick and bass

The gain has to be back at the first bass 16th, one 16th after the kick:

| BPM | 138 | 140 | 145 | 148 | 150 |
|---|---|---|---|---|---|
| One 16th | 109 ms | 107 ms | 103 ms | 101 ms | 100 ms |

- Remove the overlap first: kick and bass that take turns may need little or no ducking. Inferred: tight does not mean short, so keep the note length above and trim only what runs into the kick.
- For an exact cut use [way B](../sidechain-ducking.md#b-fx-grid-patch). Its starting values recover in about 100 ms with a 75 ms kick (calculated); after a longer kick the level returns later.
- Sources disagree. One guide wants a [fast, gated duck](https://www.myloops.net/how-to-make-psytrance-kick-and-bass-work-together) instead of a slow compressor. Another [does without ducking](https://ableton.onefootstep.us/deconstructions/psytrance-track.html) and high-passes the bass while the kick plays.

## Transitions

- [Give each loss a cause](https://eclipmusic.com/post/why-your-psytrance-track-feels-flat-and-how-i-fix-mine): an impact, then kick and bass without sub for 8 bars before a big jump. Add filter resonance only once the cutoff is above 150 Hz.
- After a boom, wait about half a bar before the fill and cut the tails that still ring (same source).
- Bring new layers in one after the other, and drop a section that repeats the 16 bars before it (same source).
- To carry a lead over the change, throw it into a [ping-pong delay](https://psytrance-blueprint.com/tutorials/psytrance-fx-racks-transitions/), dotted 1/8 or 1/4, about 30 % mix, with a filtered tail.
- Sources disagree on risers: the delay guide above wants one at every 16-bar change, the author of the first point avoids them. Inferred: match the effect to the size of the change.
