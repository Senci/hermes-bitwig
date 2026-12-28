"""Offline comparison of explicitly marked, constant-tempo renders."""
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

try:
    import numpy as np
    import soundfile as sf
except (ImportError, OSError):
    sys.exit("Audio dependencies unavailable. Install scripts/requirements.lock in a private venv.")

FLOOR = 1e-10  # -100 dBFS power


def power(x):
    return float(np.mean(x*x))


def db(p):
    return 10 * math.log10(p) if p > 0 else None


def ratio(p, q):
    return db(p/q) if q > FLOOR and p > FLOOR else None


def interaction(k, b):
    pk, pb = power(k), power(b)
    if min(pk, pb) <= FLOOR:
        return None
    total = power(k+b)
    return db(total/(pk+pb)) if total else "null_sum"


def band(x, rate, lo, hi):
    n = len(x)
    h = np.hanning(n)[:, None]
    bins = np.fft.rfftfreq(n, 1/rate)
    p = np.mean(abs(np.fft.rfft(x*h, axis=0))**2, axis=1)
    p[1:1+(n-1)//2] *= 2
    return float(p[(bins >= lo) & (bins < hi)].sum() / (n*np.sum(h*h)))


def motion(x, y):
    # Keep whole common beats: never paste together phases across missing data.
    valid = np.isfinite(x+y).all(axis=1)
    x, y = x[valid], y[valid]
    result = dict(valid_beats=len(x), raw_r=None, residual_r=None)
    if len(x) < 4 or len(x)*2 < len(valid):
        return result

    def corr(a, b):
        if min(a.std(), b.std()) < .01:
            return None
        return float(np.corrcoef(a.ravel(), b.ravel())[0, 1])

    def residual(a):
        return np.array([row - np.median(np.delete(a, i, axis=0), axis=0)
                         for i, row in enumerate(a)])

    rx, ry = residual(x), residual(y)
    result.update(raw_r=corr(x, y), residual_r=corr(rx, ry),
                  residual_sd_db=[float(rx.std()), float(ry.std())])
    return result


def changes(a, b, c, d):
    return dict(ours=[a, b], reference=[c, d], ours_change=b-a,
                reference_change=d-c, difference=(b-a)-(d-c))


BANDS = {"mid": (500, 2000), "high": (2000, 6000), "air": (6000, 12000)}
ROLES = {"mix", "kick", "bass", "pre", "bus", "fx1", "fx2"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_audio(root, spec):
    expected = None
    data, hashes = {}, {}
    require(isinstance(spec, dict), "expected track object")
    require("mix" in spec and not spec.keys()-ROLES-{"aligned", "bpm", "sections"},
            "expected mix, bpm, sections and known optional taps")
    if spec.keys() & (ROLES-{"mix"}):
        require(spec.get("aligned") is True, "verify sync and routing before declaring aligned")
    require("pre" not in spec or "bass" in spec, "pre requires bass")
    require("bus" not in spec or {"kick", "bass"} <= spec.keys(), "bus requires both stems")
    for key in sorted(ROLES & spec.keys()):
        path = root/spec[key]
        require(path.is_file() and path.suffix.lower() in {".wav", ".flac"}, "expected local WAV or FLAC")
        with path.open("rb") as stream:
            header = stream.read(8)
            if header[:4] == b"RIFF":
                require(int.from_bytes(header[4:], "little") + 8 <= path.stat().st_size, "truncated WAV")
        with sf.SoundFile(path) as src:
            require(src.format in {"WAV", "WAVEX", "FLAC"} and src.channels in (1, 2),
                    "unsupported format or layout: use mono or stereo WAV/FLAC")
            require(src.samplerate in (44100, 48000, 96000) and 0 < len(src) <= 120*src.samplerate,
                    "use 44.1/48/96 kHz excerpts up to 120 seconds")
            layout = src.samplerate, src.channels, len(src)
            if data:
                require(layout == expected, "tap rate, layout or length mismatch")
            expected = layout
            x = src.read(always_2d=True)
            require(len(x) == len(src) and np.isfinite(x).all(), "incomplete or non-finite audio")
        data[key] = x
        with path.open("rb") as stream:
            hashes[key] = hashlib.file_digest(stream, "sha256").hexdigest()
    return data, expected, hashes


def grid(spec, rate, size):
    bpm, sections = spec["bpm"], spec["sections"]
    require(type(bpm) in (float, int) and 60 <= bpm <= 240, "expected constant BPM 60..240")
    require(isinstance(sections, dict) and sections and
            not sections.keys()-{"sparse", "busy", "reentry", "holdout"}, "invalid section roles")
    result = {}
    for role, bounds in sections.items():
        require(isinstance(bounds, list) and len(bounds) == 2, "expected [start seconds, beats]")
        start, count = bounds
        require(type(count) is int and 1 <= count <= 128 and type(start) in (int, float)
                and 0 <= start < 120, "expected [start seconds, beat count 1..128]")
        edges = [round(rate*(start+j*3/bpm)) for j in range(20*count+1)]
        require(edges[-1] <= size, "section extends past audio")
        for other in result.values():
            require(edges[0] >= other[-1] or edges[-1] <= other[0], "overlapping sections")
        result[role] = edges
    return result


def measure(data, rate, edges, gain, gap):
    start, b1, end = edges[0], edges[5], edges[-1]
    x = data["mix"][start:end]
    event = dict(sample=start, seconds=start/rate, b1_sample=b1, rms_db=db(power(x)),
                 peak_db=db(float(np.max(abs(x)))**2))
    if x.shape[1] == 2 and power(x) > FLOOR:
        mid = x.mean(axis=1, keepdims=True)
        mono = power(mid)
        event["mono_db"] = db(mono/power(x)) if mono else "null_sum"
        low = band(x, rate, 20, 120)
        if low > FLOOR:
            folded = band(mid, rate, 20, 120)
            event["low_mono_db"] = db(folded/low) if folded else "null_sum"
    for name, limits in BANDS.items():
        for label, slot in (("attack", 0), ("gap", gap)):
            if slot is None:
                continue
            frame = data["mix"][edges[5*slot]:edges[5*slot+5]]
            p = band(frame, rate, *limits)
            event[f"{name}_{label}_db"] = db(p)+gain if p > FLOOR else None
    stems = {k: v[b1:edges[10]] for k, v in data.items()}
    if "kick" in stems:
        event["kick_b1_db"] = db(power(stems["kick"]))
        event["tail_db"] = ratio(power(stems["kick"]), power(data["kick"][start:b1]))
    if "bass" in stems:
        event["b1_db"] = db(power(stems["bass"]))
        event["bass_at_k_db"] = db(power(data["bass"][start:b1]))
    if "pre" in stems:
        event["duck_db"] = ratio(power(stems["bass"]), power(stems["pre"]))
    if {"kick", "bass"} <= stems.keys():
        k, b = stems["kick"], stems["bass"]
        event.update(interaction_db=interaction(k, b), sum_db=db(power(k+b)))
        if "bus" in stems:
            event["bus_error_dbfs"] = db(power(stems["bus"]-(k+b)))
    return event


def persistence(x, rate):
    hop = rate//10
    levels = []
    streak = longest = 0
    for i in range(0, len(x)-2*hop+1, hop):
        frame = x[i:i+2*hop]
        h = np.hanning(len(frame))[:, None]
        p = power(frame*h)/power(h)
        active = p > FLOOR
        if active:
            levels.append(band(frame, rate, 80, 100)/p)
        streak = streak+1 if active and levels[-1] > 10**(-12/10) else 0
        longest = max(longest, streak)
    return {str(t): 100*sum(v > 10**(t/10) for v in levels)/len(levels) if levels else None
            for t in (-15, -12, -9)} | {"frames": len(levels),
                                        "longest_s": (longest+1)*hop/rate if longest else 0}


def envelope(x, edges):
    values = []
    for start, end in zip(edges, edges[1:]):
        p = power(x[start:end])
        values.append(db(p) if p > FLOOR else np.nan)
    return np.array(values).reshape(-1, 20)


def balance(x, edges):
    previous = crossings = 0
    positions = []
    for i, j in zip(edges, edges[1:]):
        left, right = np.mean(x[i:j]**2, axis=0)
        if left+right <= 2*FLOOR:
            previous = 0
            continue
        pos = (right-left)/(right+left)
        positions.append(pos)
        if abs(pos) > .1:
            side = 1 if pos > 0 else -1
            crossings += int(previous == -side)
            previous = side
    return dict(crossings=crossings, frames=len(positions),
                span=float(np.ptp(np.percentile(positions, [10, 90]))) if positions else None)


def section(data, rate, edges, gain, gap):
    events = [measure(data, rate, edges[i:i+21], gain, gap) for i in range(0, len(edges)-1, 20)]
    metrics, counts = {}, {}
    for key in sorted(set().union(*events)):
        if not key.endswith(("_db", "_dbfs")):
            continue
        values = [e[key] for e in events if isinstance(e.get(key), float)]
        counts[key] = len(values)
        if len(values) == len(events):
            metrics[key] = float(np.median(values))
    occupancy = {}
    for name in BANDS:
        attack, sustain = name+"_attack_db", name+"_gap_db"
        if gap is not None and counts[sustain]:
            occupancy[name] = {str(t): 100*sum(e[sustain] is not None and e[sustain] > t
                                               for e in events)/len(events) for t in (-51, -48, -45)}
            metrics[name+"_occupied_pct"] = occupancy[name]["-48"]
        if attack in metrics and sustain in metrics:
            metrics[name+"_contrast_db"] = metrics[attack]-metrics[sustain]
    low = {k: persistence(data[k][edges[0]:edges[-1]], rate)
           for k in ("mix", "kick", "bass") if k in data}
    if low["mix"]["-12"] is not None:
        metrics["low_80_100_pct"] = low["mix"]["-12"]
    out = dict(events=events, metrics=metrics, valid=counts, low_pct=low, occupied_pct=occupancy,
               nulls={k: sum(e.get(k) == "null_sum" for e in events)
                      for k in ("interaction_db", "mono_db", "low_mono_db")})
    out["events_missing"] = [k for k, n in counts.items() if 0 < n < len(events)]
    if data["mix"].shape[1] == 2:
        out["balance"] = balance(data["mix"], edges)
    if {"fx1", "fx2"} <= data.keys():
        out["motion"] = motion(envelope(data["fx1"], edges), envelope(data["fx2"], edges))
    return out


def meter(x, rate):
    # One independent pass per file; never pass user paths to a media player.
    cmd = ["ffmpeg", "-nostdin", "-nostats", "-threads", "1", "-filter_threads", "1",
           "-f", "f64le", "-ar", str(rate), "-ac", str(x.shape[1]), "-i", "pipe:0",
           "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"]
    try:
        proc = subprocess.run(cmd, input=x.astype("<f8", copy=False).tobytes(),
                              capture_output=True, timeout=60, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("FFmpeg ebur128 unavailable; omit --lufs for RMS") from exc
    text = proc.stderr.decode(errors="replace")
    loud = re.findall(r"I:\s+([-0-9.]+) LUFS", text)
    peak = re.findall(r"Peak:\s+([-0-9.]+) dBFS", text)
    require(len(loud) == len(peak) == 1 and float(loud[0]) > -70,
            "insufficient FFmpeg meter data: check duration, level and ebur128 support")
    return dict(lufs=float(loud[0]), true_peak_dbtp=float(peak[0]), ffmpeg=text.splitlines()[0])


def screen(a, repeat, edit):
    result = {}
    for key in sorted(set(a["metrics"]) & set(repeat["metrics"]) & set(edit["metrics"])):
        if not key.endswith("_db") or key not in a["events"][0]:
            continue
        x, y, z = [np.array([event[key] for event in row["events"]]) for row in (a, repeat, edit)]
        noise = float(np.percentile(abs(x-y), 95))
        delta = z-(x+y)/2
        mask = abs(delta) > np.maximum(abs(x-y), max(1., noise))
        worst = None
        if mask.any():
            i = int(np.where(mask, abs(delta), -1).argmax())
            e = a["events"][i]
            worst = dict(sample=e["sample"], seconds=e["seconds"], beat=i+1,
                         delta_db=float(delta[i]), baseline_db=float((x[i]+y[i])/2))
        result[key] = dict(repeat_p95_db=noise, median_db=float(np.median(delta)),
                           affected=int(mask.sum()), beats=len(x), worst=worst)
    return result


def reference_summary(results, role):
    rows = {name: track["sections"][role]["metrics"] for name, track in results.items()}
    summary = {}
    for key, value in rows["A"].items():
        refs = {name: row[key] for name, row in rows.items() if name.startswith("ref") and key in row}
        if refs:
            median = float(np.median(list(refs.values())))
            summary[key] = dict(n=len(refs), median=median, delta=value-median, values=refs)
    return summary


def analyze(path, details, lufs):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate field")
        return obj

    spec = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    require(isinstance(spec, dict) and type(spec.get("schema")) is int and spec["schema"] == 1
            and not spec.keys()-{"schema", "tracks", "gap_slot"}, "unsupported schema")
    gap = spec.get("gap_slot")
    require(gap is None or type(gap) is int and gap in (1, 2, 3), "gap_slot must be null or 1..3")
    tracks = spec["tracks"]
    require(isinstance(tracks, dict) and "A" in tracks and all(k in ("A", "A2", "B", "C") or k.startswith("ref") for k in tracks),
            "expected A, optional A2/B/C or ref identifiers")
    expected = original = None
    results = {}
    for name in sorted(tracks):
        track = tracks[name]
        data, (rate, channels, n), hashes = read_audio(path.parent, track)
        windows = grid(track, rate, n)
        signature = channels, {k: len(v) for k, v in windows.items()}
        if results:
            require(signature == expected, "match layout, section roles and beat counts")
            if not name.startswith("ref"):
                require((rate, n, windows) == original, "edit grid or length mismatch")
        else:
            expected, original = signature, (rate, n, windows)
        x = data["mix"]
        level = power(x)
        require(level > FLOOR, "insufficient evidence: silent mix")
        measured = meter(x, rate) if lufs else {}
        gain = -20-measured.get("lufs", db(level))
        results[name] = dict(**measured, bpm=track["bpm"], windows=track["sections"],
                             rate=rate, channels=channels, frames=n, sha256=hashes,
                             peak_dbfs=db(float(abs(x).max())**2), gain_db=gain,
                             sections={k: section(data, rate, v, gain, gap) for k, v in windows.items()})
        del data, x
    comparisons = {}
    for name in results:
        if name.startswith("ref") and {"sparse", "busy"} <= windows.keys():
            rows = [results[t]["sections"][role]["metrics"] for t in ("A", name)
                    for role in ("sparse", "busy")]
            comparisons[name] = {k: changes(*(row[k] for row in rows))
                                 for k in sorted(set.intersection(*(set(row) for row in rows)))}
    references = {role: reference_summary(results, role) for role in windows} if any(
        name.startswith("ref") for name in results) else {}
    edits = {}
    if "A2" in results:
        for name in sorted({"B", "C"} & results.keys()):
            edits[name] = {role: screen(*(results[t]["sections"][role] for t in ("A", "A2", name)))
                           for role in windows}
    if lufs:
        trim = max(0, 1 + max(r["true_peak_dbtp"]+r["gain_db"] for r in results.values()))
        for r in results.values():
            r["audition_gain_db"] = r["gain_db"]-trim
    if not details:
        for track in results.values():
            for item in track["sections"].values():
                del item["events"]
    return dict(schema=1, match="LUFS" if lufs else "RMS", edits=edits, tracks=results,
                references=references, comparisons=comparisons, gap_slot=gap,
                numpy=np.__version__, soundfile=sf.__version__, libsndfile=sf.__libsndfile_version__,
                script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--events", action="store_true", help="include each beat")
    parser.add_argument("--lufs", action="store_true", help="match by FFmpeg integrated loudness")
    args = parser.parse_args()
    try:
        print(json.dumps(analyze(args.manifest, args.events, args.lufs), allow_nan=False, sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, sf.LibsndfileError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
