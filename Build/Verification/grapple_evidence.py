"""Measure a release replay, including the recorded master output and the previous build."""
import csv
import json
import re
import wave
from pathlib import Path

import numpy as np
from scipy.signal import correlate

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "验证/P1G-强张力钩锁与坠落重生修复"
RUN = OUT / "运行记录"
ANCHORS = {"SpanHoist": (7950, 0, 505), "BellOnChain": (9275, 0, 720), "HomeBell": (15650, 0, 1210)}


def trajectory(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def sound(path):
    with wave.open(str(path), "rb") as stream:
        rate, channels = stream.getframerate(), stream.getnchannels()
        assert stream.getsampwidth() == 2 and rate == 48000
        pcm = np.frombuffer(stream.readframes(stream.getnframes()), "<i2")
    return rate, channels, pcm.reshape(-1, channels).mean(axis=1) / 32768


def point(row, event=False):
    keys = ("event_x", "event_y", "event_z") if event else ("x_cm", "y_cm", "z_cm")
    return np.array([float(row[key]) for key in keys])


def arc(samples):
    launch = next(r for r in samples if r["event"] == "PullStart")
    land = next(r for r in samples if r["event"] == "ArrivalArrest")
    start, stop = point(launch, True), point(land, True)
    span = stop - start
    offsets = np.array([point(row) - start for row in samples])
    along = offsets[:, :2] @ span[:2] / (span[:2] @ span[:2])
    return {"start_cm": start.tolist(), "end_cm": stop.tolist(),
            "observed_seconds": float(land["seconds"]) - float(launch["seconds"]),
            "rise_from_start_cm": max(offsets[:, 2]), "above_chord_cm": max(offsets[:, 2] - along * span[2])}


def match_cue(master, rate, name, pitch, expected):
    _, _, dry = sound(ROOT / "Saved/SourceArt" / (name + ".wav"))
    # Compare the first 100 ms of the known dry transient with the actual stereo downmix.
    source = np.interp(np.arange(0, len(dry), pitch), np.arange(len(dry)), dry)[:int(.10 * rate)]
    start = max(0, int((expected - .23) * rate))
    window = master[start:int((expected + .35) * rate)]
    cross = correlate(window, source, mode="valid", method="fft")
    i = int(np.argmax(cross))
    coefficient = cross[i] / (np.linalg.norm(source) * np.linalg.norm(window[i:i+len(source)]))
    assert coefficient > .28, (name, coefficient)
    return {"seconds_in_mix": (start + i) / rate, "correlation": coefficient}


def band_peak(master, rate, center, low, high):
    size = 2048
    i = int(center * rate) - size // 2
    spectrum = abs(np.fft.rfft(master[i:i+size] * np.hanning(size), 16384))
    hz = np.fft.rfftfreq(16384, 1 / rate)
    band = np.flatnonzero((hz > low) & (hz < high))
    peak = band[np.argmax(spectrum[band])]
    return hz[peak], 20 * np.log10(max(1e-10, spectrum[peak] * 4 / size))


def measure():
    old = trajectory(RUN / "007对照/NorthBridgeMainRoute.csv")
    now = trajectory(RUN / "P1GGrappleFeel.csv")
    mix_origin = float(next(r for r in now if r["input"] == "mixbegin")["seconds"])
    rate, channels, master = sound(OUT / "P1GGrappleMix.wav")
    report = {"mix": {"rate_hz": rate, "channels": channels, "seconds": len(master)/rate}, "anchors": {}}
    for name, target in ANCHORS.items():
        prior = arc([r for r in old if r["target"] == name])
        samples = [r for r in now if r["target"] == name]
        current = arc(samples)
        start, bite, end = [next(r for r in samples if r["event"] == event)
                            for event in ("PullStart", "PullBite", "ArrivalArrest")]
        full = [r for r in samples if .28 <= float(r["pull_fraction"]) <= .8]
        fire_index = now.index(start)
        fire_pitch = float(start["camera_pitch_deg"])
        snap = [float(r["camera_pitch_deg"]) for r in samples if .041 <= float(r["event_pull_clock_s"]) < .15]
        iron = name == "SpanHoist"
        base = 292 if iron else 449
        fired = match_cue(master, rate, "Hook" if iron else "Silk", 1., float(start["seconds"]) - mix_origin)
        landed = match_cue(master, rate, end["cue"], .96, float(end["seconds"]) - mix_origin)
        early = fired["seconds_in_mix"] + .145
        late = landed["seconds_in_mix"] - .047
        low_hz, _ = band_peak(master, rate, early, .90*base, 1.12*base)
        high_hz, high_db = band_peak(master, rate, late, 1.16*base, 1.38*base)
        _, tail_db = band_peak(master, rate, landed["seconds_in_mix"]+.071, 1.16*base, 1.38*base)
        d = report["anchors"][name] = dict(previous=prior, current=current,
            clock_s=float(end["event_pull_clock_s"]), bite_s=float(bite["event_pull_clock_s"]),
            fire_fov_change_deg=float(start["fov"])-float(now[fire_index-1]["fov"]),
            bite_pitch_from_fire_deg=min(snap)-fire_pitch,
            start_fov=float(start["fov"]), max_fov=max(float(r["fov"]) for r in samples),
            peak_cm_s=max(np.hypot(float(r["horizontal_cm_s"]), float(r["vertical_cm_s"])) for r in full),
            hand_forward_median_cm=np.median([float(r["hand_x_cm"])-31.4 for r in full]),
            chord_height_reduction_pct=100*(1-current["above_chord_cm"]/prior["above_chord_cm"]),
            rise_reduction_pct=100*(1-current["rise_from_start_cm"]/prior["rise_from_start_cm"]),
            center_error_cm=np.linalg.norm(point(end, True)[:2]-target[:2]),
            height_error_cm=abs(point(end, True)[2]-target[2]), arrival_mode=int(end["event_movement"]),
            residual_cm_s=np.hypot(float(end["event_horizontal_cm_s"]),float(end["event_vertical_cm_s"])),
            land_depth_cm=float(end["land_depth_cm"]), reel=bite["cue"], shot_audio=fired, landing_audio=landed,
            reel_pitch_start=min(float(r["reel_pitch"]) for r in samples), reel_pitch_end=float(end["reel_pitch"]),
            early_reel_hz=low_hz, late_reel_hz=high_hz, tail_at_71ms_db_change=tail_db-high_db)
        assert d["bite_s"] == .036 and d["arrival_mode"] == 1 and d["residual_cm_s"] == 0
        assert d["center_error_cm"] <= .05 and d["height_error_cm"] < 2 and d["land_depth_cm"] == 3.6
        assert d["reel"] == ("ReelIron" if iron else "ReelSilk")
        assert abs(d["peak_cm_s"] - (2350 if iron else 2150)) < 5
        assert d["hand_forward_median_cm"] >= 5 and 95.5 <= d["max_fov"] <= 96.5
        assert abs(d["fire_fov_change_deg"]) < 1.5
        assert d["reel_pitch_start"] == .96 and d["reel_pitch_end"] == 1.32
        assert high_hz > 1.15*low_hz and tail_db < high_db-6
        if name != "HomeBell":
            assert .50 <= d["clock_s"] <= .76
        if not iron:
            assert d["chord_height_reduction_pct"] > 50
    result = (RUN / "P1GGrappleFeel-result.txt").read_text(encoding="utf-8-sig")
    report["buffer_seconds"] = float(re.search(r"BUFFER preinput=([\d.]+)", result)[1])
    assert .09 <= report["buffer_seconds"] <= .14
    return report


if __name__ == "__main__":
    result = measure()
    (OUT / "抓索与主混音实测.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print("PASS", ", ".join(result["anchors"]))
