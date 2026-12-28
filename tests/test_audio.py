"""Synthetic signals only. Point AUDIO_SCRIPTS at an installed skill to replay."""
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest
import soundfile as sf

SCRIPTS = Path(os.environ.get("AUDIO_SCRIPTS", Path(__file__).parents[1] / "plugin/skills/audio-audit/scripts"))
sys.path.insert(0, str(SCRIPTS))


def test_handoff():
    import audit as au
    u = np.arange(4800) * (2 * np.pi * 40 / 48000)
    k = np.sin(u)[:, None]
    assert au.interaction(k, k) == pytest.approx(3.0103, abs=1e-5)
    assert au.interaction(k, -k) == "null_sum"
    assert au.interaction(k, np.cos(u)[:, None]) == pytest.approx(0, abs=1e-10)
    assert au.interaction(k, -.5*k) == pytest.approx(10*np.log10(.25/1.25))
    assert au.interaction(k, k*1e-8) is None
    assert au.ratio(au.power(.5*k), au.power(k)) == pytest.approx(-6.0206, abs=1e-5)
    assert au.ratio(1, 0) is None


def test_pulse_and_energy():
    import audit as au
    u = np.arange(20)*np.pi/10
    x, y = [np.sin(u)+.1*np.resize(signs, (12, 1))*np.cos(u)
            for signs in ([-1, 1], [-1, -1, 1, 1])]
    result = au.motion(x, y)
    assert result["raw_r"] == pytest.approx(1/1.01)
    assert result["residual_r"] == pytest.approx(0, abs=1e-10)
    assert au.motion(x, x)["residual_r"] == pytest.approx(1)
    assert au.motion(x, np.tile(np.sin(u), (12, 1)))["residual_r"] is None
    assert au.motion(x[:2], y[:2])["residual_r"] is None
    for n in (999, 1000):
        a = np.random.default_rng(n).normal(size=(n, 2))
        h = np.hanning(n)[:, None]
        assert au.band(a, 48000, 0, 24001) == pytest.approx(au.power(a*h)/au.power(h))
    assert au.changes(30, 45, 50, 75)["difference"] == -10


def cli(tmp, spec, ok=True, *args):
    path = tmp / "case file.json"
    path.write_text(json.dumps(spec))
    result = subprocess.run([sys.executable, str(SCRIPTS/"audit.py"), str(path), *args],
                            cwd=tmp, capture_output=True, text=True, timeout=30)
    if not ok:
        assert result.returncode and not result.stdout and "Traceback" not in result.stderr
        return result.stderr
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout, parse_constant=pytest.fail)


def case(tmp, rate=48000):
    t = np.arange(rate*4)/rate
    tone = .1*np.sin(2*np.pi*90*t)
    mix = tone + .1*np.sin(2*np.pi*1000*t)*np.where(t%.5 < .125, 1, .1)
    for key, x in dict(mix=mix, ref=mix*.5, kick=tone, bass=-tone*.5, pre=-tone).items():
        sf.write(tmp/f"{key}.wav", np.column_stack((x, x)), rate, subtype="FLOAT")
    grid = dict(bpm=120, sections={"sparse": [0, 4], "busy": [2, 4]})
    return dict(schema=1, gap_slot=3, tracks={"A": dict(grid, mix="mix.wav", aligned=True,
                kick="kick.wav", bass="bass.wav", pre="pre.wav"),
                "ref1": dict(grid, mix="ref.wav")})


@pytest.mark.parametrize("rate", [44100, 48000, 96000])
def test_render(tmp_path, rate):
    spec = case(tmp_path, rate)
    report = cli(tmp_path, spec, True, "--events")
    assert report == cli(tmp_path, spec, True, "--events")
    section = report["tracks"]["A"]["sections"]["busy"]
    event = section["events"][0]
    assert event["b1_sample"] == round(2.125*rate)
    assert event["duck_db"] == pytest.approx(-6.0206, abs=.0001)
    assert event["interaction_db"] == pytest.approx(-6.9897, abs=.0001)
    assert event["mono_db"] == pytest.approx(0)
    assert section["metrics"]["low_80_100_pct"] == 100
    assert section["metrics"]["mid_contrast_db"] == pytest.approx(20, abs=.01)
    assert report["comparisons"]["ref1"]["mid_gap_db"]["difference"] == pytest.approx(0)
    assert report["comparisons"]["ref1"]["mid_gap_db"]["ours"] == pytest.approx(
        report["comparisons"]["ref1"]["mid_gap_db"]["reference"])
    assert "interaction_db" not in report["tracks"]["ref1"]["sections"]["busy"]["metrics"]


def test_repeat_and_guardrail(tmp_path):
    spec = case(tmp_path)
    t = spec["tracks"]
    t["A2"] = t["A"]
    t["C"] = t["A"]
    x, rate = sf.read(tmp_path/"mix.wav")
    x[rate:rate+rate//2] *= .5
    x[-rate//2:] *= 2
    sf.write(tmp_path/"edit.wav", x, rate, subtype="FLOAT")
    t["B"] = dict(t["A"], mix="edit.wav")
    result = cli(tmp_path, spec)["edits"]
    assert result["C"]["busy"]["rms_db"]["affected"] == 0
    change = result["B"]["sparse"]["rms_db"]
    assert change["affected"] == 1 and change["worst"]["sample"] == rate
    assert change["worst"]["delta_db"] == pytest.approx(-6.0206, abs=.0001)
    assert result["B"]["busy"]["peak_db"]["worst"]["delta_db"] > 6
    t["A2"] = t["B"]
    assert cli(tmp_path, spec)["edits"]["B"]["busy"]["peak_db"]["affected"] == 0


def test_local_repeat_outlier():
    import audit as au

    def series(first, second):
        rows = [dict(sample=i, seconds=i/2, rms_db=x) for i, x in enumerate([first, second]+[0]*30)]
        return dict(events=rows, metrics={"rms_db": 0})

    a, repeat = series(0, 0), series(-12, 0)
    assert au.screen(a, repeat, a)["rms_db"]["affected"] == 0
    change = au.screen(a, repeat, series(0, -3))["rms_db"]
    assert change["affected"] == 1 and change["worst"]["beat"] == 2
    assert change["worst"]["delta_db"] == -3


def test_meter(tmp_path):
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg not installed")
    t = np.arange(48000)/48000
    sf.write(tmp_path/"tone.wav", .1*np.sin(2*np.pi*1000*t), 48000, subtype="FLOAT")
    tone = dict(schema=1, tracks={"A": dict(bpm=120, mix="tone.wav", sections={"busy": [0, 2]})})
    r = cli(tmp_path, tone, True, "--lufs")["tracks"]["A"]
    assert r["lufs"] == pytest.approx(-23, abs=.15)
    assert r["true_peak_dbtp"] == pytest.approx(-20, abs=.1)


def test_meter_unavailable(tmp_path, monkeypatch):
    spec = case(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert "FFmpeg" in cli(tmp_path, spec, False, "--lufs")


def test_invalid(tmp_path):
    spec = case(tmp_path)
    t = spec["tracks"]
    original = t["A"]
    for change in (dict(aligned=False), dict(bpm=[120, 125]), dict(sections={"busy": [0, 4]}),
                   dict(sections={"sparse": [0, 4], "busy": [1, 4]}), dict(mix="screen.png")):
        t["A"] = dict(original, **change)
        cli(tmp_path, spec, False)
    for malformed in ([], {"schema": 1, "tracks": ["A"]}, dict(schema=1, tracks={"A": "mix"})):
        cli(tmp_path, malformed, False)
    t["A"] = dict(bpm=120, sections=original["sections"])
    for i, (channels, value, reason) in enumerate(((2, 0., "silent mix"), (3, 1., "layout"),
                                                   (2, np.nan, "non-finite"))):
        t["A"]["mix"] = f"bad{i}.wav"
        sf.write(tmp_path/t["A"]["mix"], np.full((192000, channels), value), 48000, subtype="FLOAT")
        assert reason in cli(tmp_path, spec, False)
    t["A"]["mix"] = "bad.wav"
    (tmp_path/"bad.wav").write_bytes((tmp_path/"mix.wav").read_bytes()[:-32])
    assert "truncated" in cli(tmp_path, spec, False)


def test_masks_and_stereo(tmp_path):
    spec = case(tmp_path)
    spec["gap_slot"] = None
    t = spec["tracks"]["A"]
    x, rate = sf.read(tmp_path/"mix.wav")
    x[:, 1] *= -1
    sf.write(tmp_path/"inverse.wav", x, rate, subtype="FLOAT")
    t.update(mix="inverse.wav", fx1="mix.wav", fx2="ref.wav")
    out = cli(tmp_path, spec)["tracks"]["A"]["sections"]["sparse"]
    assert out["nulls"]["mono_db"] == 4
    assert "mid_gap_db" not in out["metrics"]
    assert out["motion"]["residual_r"] is None
    assert out["motion"]["raw_r"] == pytest.approx(1)
    assert out["balance"]["crossings"] == 0
    import audit as au
    for sides, count in (([0, 0, 1, 1], 1), ([0, 1, 0, 1], 3)):
        assert au.balance(np.eye(2)[sides], range(5))["crossings"] == count


def test_persistence_and_gap(tmp_path):
    spec = case(tmp_path)
    r = cli(tmp_path, spec)
    row = r["tracks"]["A"]["sections"]["busy"]
    assert row["metrics"]["mid_occupied_pct"] == 100
    assert row["low_pct"]["mix"]["longest_s"] == pytest.approx(2)
    import audit as au
    y = np.sin(np.arange(48000)*2*np.pi*90/48000)[:, None]
    y[12000:36000] = 0
    assert au.persistence(y, 48000)["longest_s"] < .5
    assert au.persistence(y*0, 48000)["-12"] is None


def test_single_role_and_reference_weighting(tmp_path):
    spec = case(tmp_path)
    t = spec["tracks"]
    t["ref2"] = dict(t["ref1"], mix="mix.wav")
    t["ref3"] = dict(t["ref1"], mix="kick.wav")
    for row in t.values():
        row["sections"] = {"reentry": [2, 1]}
    out = cli(tmp_path, spec)
    assert not out["comparisons"]
    metric = out["references"]["reentry"]["mid_gap_db"]
    assert metric["n"] == 2
    assert metric["delta"] == pytest.approx(0, abs=1e-6)
    assert out["references"]["reentry"]["low_80_100_pct"]["n"] == 3
    assert "b1_db" not in out["references"]["reentry"]


def test_held_out_noise_and_null(tmp_path):
    spec = case(tmp_path)
    t = spec["tracks"]
    for row in t.values():
        row["sections"] = {"busy": [0, 4], "holdout": [2, 4]}
    x, rate = sf.read(tmp_path/"mix.wav")
    for i, seed in enumerate((123, 989)):
        rng = np.random.default_rng(seed)
        x[rate*i*2+rate//2:rate*i*2+rate, 1] = -x[rate*i*2+rate//2:rate*i*2+rate, 0]
        x[rate*i*2+20000:rate*i*2+21000] += rng.normal(0, .5, (1000, 2))
    sf.write(tmp_path/"burst.wav", x, rate, subtype="FLOAT")
    t["A2"] = t["A"]
    t["B"] = dict(t["A"], mix="burst.wav")
    r = cli(tmp_path, spec)
    assert r["tracks"]["B"]["peak_dbfs"] > 0
    assert "delay" not in str(r)
    assert r["edits"]["B"]["holdout"]["peak_db"]["affected"] == 1
    assert set(r["tracks"]["B"]["sections"]["busy"]["events_missing"]) == {
        "mono_db", "low_mono_db", "high_gap_db", "air_gap_db"}


def test_no_gap_assumption_and_alignment(tmp_path):
    spec = case(tmp_path)
    t = spec["tracks"]
    del spec["gap_slot"]
    assert "mid_gap_db" not in cli(tmp_path, spec)["tracks"]["A"]["sections"]["busy"]["metrics"]
    t["B"] = dict(t["A"], bpm=121)
    assert "grid" in cli(tmp_path, spec, False)
    t.pop("B")
    t["A"]["bass"] = "pre.wav"
    t["A"]["bus"] = "mix.wav"
    out = cli(tmp_path, spec, True, "--events")["tracks"]["A"]["sections"]["busy"]
    assert out["nulls"]["interaction_db"] == 4
    assert out["events"][0]["bus_error_dbfs"] > -30
    assert out["events"][0]["kick_b1_db"] == pytest.approx(out["events"][0]["b1_db"])
    assert out["events"][0]["low_mono_db"] == pytest.approx(0)


def test_documented_manifest(tmp_path):
    doc = (SCRIPTS.parent/"references/measure.md").read_text()
    spec = json.loads(doc.split("```json\n")[1].split("```")[0])
    case(tmp_path)
    assert cli(tmp_path, spec)["match"] == "RMS"


def test_reject_ambiguous_spec(tmp_path):
    import audit as au
    path = tmp_path/"ambiguous.json"
    path.write_text('{"schema":1,"schema":1,"tracks":{}}')
    with pytest.raises(ValueError, match="duplicate"):
        au.analyze(path, False, False)
    spec = case(tmp_path)
    spec["tracks"]["A"]["sections"]["busy"] = {"x": 1, "y": 2}
    cli(tmp_path, spec, False)
    assert au.grid(dict(bpm=145, sections={"busy": [0, 128]}), 44100, 44100*60)["busy"][-1] == round(44100*128*60/145)
