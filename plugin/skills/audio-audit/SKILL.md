---
name: audio-audit
description: Compare renders, kick/bass handoff and moving FX offline.
license: MIT
---

# Audit audio exports

Use for a weak hit, reference comparison or edit check. Work only from authorized local exports. No live tools, capture, playback, uploads or edits. During another session do not install into its profile or touch its bridge, audio or screen. If only screenshots are available, confirm which side is which; give hypotheses, not timestamps, meter readings or prescriptions.

## Run

1. Get the mix, tempo and verified beat windows. Mark comparable sparse and busy grooves **before** measuring. Separate re-entry and holdout; exclude fills, switches and deliberate breaks. Confirm attack/gap positions. Match processing stage, register, instrumentation, bandwidth and excerpt boundaries. Stop if uncertain. See [inputs and math](references/measure.md).
2. Use `skill_view` on `bitwig:audio-audit` for its `skill_dir`. In `terminal` set `S` to that absolute directory, not the checkout. Use a new private environment outside the plugin; ask before downloading dependencies. Linux, Python 3.11–3.14 and uv. Reuse the environment on repeat runs.

```sh
V="$HOME/.local/share/bitwig-audit/v1"
test -e "$V" || uv venv --python python3 "$V"
uv pip install --python "$V/bin/python" --only-binary :all: --require-hashes -r "$S/scripts/requirements.lock"
"$V/bin/python" "$S/scripts/audit.py" --help
```

3. Use `write_file` to create a fresh private manifest. Run with `terminal` from its directory:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$V/bin/python" "$S/scripts/audit.py" case.json --lufs --events
```

Omit `--events` for section summaries. If FFmpeg with ebur128 is unavailable, omit `--lufs` for RMS screening only. Never call that loudness matched. JSON goes to stdout; keep it private with the manifest. Do not overwrite an existing report. If startup fails, check the venv interpreter and lock; if evidence is missing, get a better export rather than guessing.

## Decide and verify

- **Stereo only:** compare the four sparse/busy levels, their changes and threshold sensitivity for each reference. Check mono and peak, then re-entry separately. A gap with hats need not be delay. Compare percussion and returns separately. A reference is a clue, not a population or a target.
- **Weak first bass:** compare kick tail, bass before/after ducking, predicted sum and actual bus. Match pitch, velocity and intended accents. Check if 80–100 Hz moves with twice the known note across pitches; fixed-band occupancy cannot tell. If the dry handoff holds, bypass one return or master stage on a copy before redesigning the bass. If attenuation persists, try one shorter recovery step; if cancellation repeats, test a shorter kick tail instead. Preserve later notes and headroom.
- **Moving answers:** compare raw and beat-removed envelopes of two returns, then repeat pre/post duck. A low residual correlation is not proof of independence. Test one filtered throw against a deliberate dry gap. If tails mask the reply, shorten only that throw. Keep a bold alternate phrase separate from the causal test.
- **Edit check:** keep A and untouched A2. Compare B and optional C against both and check holdout, mono, peak and tails. Audition blind with randomized labels and one constant `audition_gain_db` per whole excerpt, never per beat. If no listening, say listening pending. If no repeatable benefit or punch suffers, keep A.

Return up to three distinct timestamps with track, section, beat, sample, measured delta and units, baseline, affected count, confound, one reversible test, pass criterion and rollback. Prioritize repeatable changes over isolated excursions. Report missing evidence; do not manufacture three findings.
