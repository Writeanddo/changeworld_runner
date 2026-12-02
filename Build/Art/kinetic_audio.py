"""Build the traversal bed and the dry contact layer used by the first-person mix."""
from pathlib import Path
import json
import sys
import wave
import zlib

import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "Saved" / "SourceArt"
RATE = 48000


def band_noise(rng, count, low, high):
    frequencies = np.fft.rfftfreq(count, 1 / RATE)
    shape = (1 - np.exp(-(frequencies / low) ** 2)) * np.exp(-(frequencies / high) ** 2)
    samples = np.fft.irfft(np.fft.rfft(rng.normal(size=count)) * shape, n=count)
    return samples / np.std(samples)


def write_wav(path, samples):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as output:
        output.setparams((1 if samples.ndim == 1 else samples.shape[1], 2, RATE, 0, "NONE", ""))
        output.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def traversal_bed():
    rng = np.random.default_rng(43187)
    out = ROOT / "Kinetic"
    n = RATE * 4
    t = np.arange(n) / RATE
    centre = .067 * band_noise(rng, n, 120, 1270)
    ears = [centre + .048 * band_noise(rng, n, 450, 3950) * (.78 + .22 * np.sin(2*np.pi*t/4 + phase))
            for phase in (0, 1.3)]
    write_wav(out / "Slipstream.wav", np.stack(ears, axis=1))
    for metal in (True, False):
        t = np.arange(int(RATE * .46)) / RATE
        env = (1-np.exp(-t/.008)) * np.exp(-t/.137) * np.minimum(1, (t[-1]-t)/.07)
        friction = band_noise(rng, len(t), 340 if metal else 160, 5100 if metal else 2500)
        ring = .12*np.sin(2*np.pi*(815*t-68*t*t)) if metal else .065*np.sin(2*np.pi*133*t)
        write_wav(out / ("SkidMetal.wav" if metal else "SkidStone.wav"), env * (.19*friction + ring))


# Each mode is (frequency in Hz, amplitude, decay time in seconds).
SURFACES = {
    "Iron": ((413, .19, .063), (1091, .12, .079), (2483, .10, .045), (4297, .055, .029)),
    "Stone": ((263, .23, .028), (634, .15, .023), (1321, .07, .016), (2089, .035, .012)),
    "Wood": ((178, .34, .052), (362, .17, .042), (687, .13, .028), (1121, .07, .021)),
}


class Impact:
    def __init__(self, name, seconds):
        self.t = np.arange(round(RATE*seconds)) / RATE
        self.y = np.zeros_like(self.t)
        self.rng = np.random.default_rng(zlib.crc32(name.encode("ascii")))

    def noise(self, start, rise, decay, low, high, gain):
        u = np.maximum(0, self.t - start)
        env = -np.expm1(-u/rise) * np.exp(-u/decay)
        self.y += gain * env * band_noise(self.rng, len(u), low, high)

    def modes(self, start, modes, tune=1.0, gain=1.0):
        u = np.maximum(0, self.t - start)
        attack = -np.expm1(-u/.00055)
        for hz, amp, decay in modes:
            self.y += gain * amp * attack * np.sin(2*np.pi*hz*tune*u) * np.exp(-u/decay)

    def heel(self, hz, gain, decay):
        t = self.t
        phase = 2*np.pi*(hz*t + 28*.014*(-np.expm1(-t/.014)))
        self.y += gain*np.sin(phase)*(-np.expm1(-t/.0006))*np.exp(-t/decay)

    def finish(self, path, peak):
        self.y *= np.clip((self.t[-1] - self.t) / .014, 0, 1)
        write_wav(path, self.y * (peak / np.max(np.abs(self.y))))


def shoe(name, surface, heavy=False, second=False):
    sound = Impact(name, .31 if heavy else .21)
    tune = .969 if second else 1.018
    sound.heel((62 if heavy else 78)*tune, .79 if heavy else .56, .055 if heavy else .035)
    brightness = {"Iron": 7900, "Stone": 3700, "Wood": 4900}[surface]
    sound.noise(0, .00045, .0026, 750, brightness, .91 if heavy else .78)
    sound.modes(0, SURFACES[surface], tune, 1.15 if heavy else .92)
    toe = (.030 if heavy else .041) + (.007 if second else 0)
    sound.noise(toe, .0017, .012, 270, brightness*.56, .16)
    sound.modes(toe, SURFACES[surface], tune*1.07, .26)
    if surface == "Stone":
        for at in (.010, .023, toe+.018):
            sound.noise(at, .00055, .0036, 1600, 5900, .10)
    elif surface == "Iron":
        sound.noise(.013, .0028, .016, 2400, 7800, .07)  # damp sole shearing a wet plate
    return sound


def gesture(name):
    s = Impact(name, {"Silk": .34, "Shift": .29, "Wave": .30}.get(name, .24))
    if name == "JumpKick":
        s.noise(0, .00055, .0024, 620, 5700, .91)
        s.heel(81, .57, .030)
        s.modes(0, ((239, .22, .022), (613, .09, .017), (1447, .06, .019)))
        s.noise(.014, .004, .019, 820, 4700, .20)
    elif name == "WallSlap":
        s.noise(0, .0006, .0027, 910, 6900, .84)
        s.heel(92, .46, .025)
        s.modes(0, ((321, .30, .022), (729, .14, .027), (1729, .07, .020)))
        s.noise(.010, .0012, .008, 330, 2100, .17)
    elif name == "VaultHand":
        s.noise(0, .00065, .0028, 530, 4100, .67)
        s.heel(94, .33, .021)
        s.modes(0, ((334, .13, .023), (781, .07, .017)))
        s.noise(.009, .004, .031, 580, 2500, .18)
    elif name == "Metal":
        # The countered spider, hound and valve replay this at their world position.
        s.noise(0, .00046, .0023, 1800, 9300, .83)
        s.heel(89, .37, .024)
        s.modes(0, ((627, .22, .034), (1797, .19, .039), (3511, .085, .022)))
        s.noise(.014, .0006, .003, 1300, 6200, .23)
    elif name == "Hook":
        s.noise(0, .00037, .0022, 1850, 10800, 1.10)
        s.heel(77, .54, .042)
        teeth = ((812, .22, .025), (1747, .14, .036), (4319, .095, .026))
        s.modes(0, teeth)
        for at, gain in ((.009, .42), (.020, .29), (.034, .17)):
            s.modes(at, teeth, 1+at*2, gain)
            s.noise(at, .0004, .0024, 1200, 7200, gain*.46)
        s.noise(.018, .003, .031, 1700, 6800, .13)
    elif name == "Silk":
        s.noise(0, .0005, .0024, 1950, 8600, .95)
        s.heel(85, .48, .033)
        string = [(287*n*np.sqrt(1+.0007*n*n), .34*np.sin(np.pi*n*.22)/n**1.35, .112/(1+.18*n))
                  for n in range(1, 12)]
        s.modes(0, string)
        s.modes(.012, string, 1.012, .29)
        s.noise(.008, .003, .038, 2900, 7600, .13)
    elif name == "Shift":
        s.noise(0, .0004, .0024, 1370, 9300, .94)
        s.heel(88, .32, .024)
        shell = ((914, .29, .037), (2259, .15, .056), (4471, .055, .032))
        s.modes(0, shell)
        s.noise(.009, .0026, .016, 2100, 6100, .18)
        s.modes(.033, ((1327, .21, .053), (3061, .11, .041)), gain=.82)
        s.noise(.033, .0005, .0024, 1600, 6900, .33)
    elif name == "Wave":
        s.noise(0, .00065, .0031, 700, 5600, 1.12)
        s.heel(57, .91, .067)
        s.modes(0, ((137, .32, .048), (275, .13, .033)))
        s.noise(.006, .003, .047, 210, 2200, .31)
        s.noise(.027, .005, .032, 1700, 5300, .14)
    else:  # capacitor discharge or contact at the struck surface
        strike = name == "Strike"
        s.noise(0, .00038, .0027, 880 if strike else 1700, 7500 if strike else 10900, 1.18)
        s.heel(64 if strike else 59, .90, .053)
        s.modes(0, SURFACES["Iron"] if strike else ((179, .19, .043), (912, .12, .024), (2827, .10, .032)))
        for at, gain in ((.007, .31), (.016, .23), (.029, .12)):
            s.noise(at, .00045, .0025, 960 if strike else 2600, 8000, gain)
    return s


def render_contacts(output=ROOT):
    clips = {}
    for material in SURFACES:
        for foot in (1, 2):
            name = f"Step{material}{foot}"
            clips[name] = (shoe(name, material, second=foot==2), .69)
    for material in ("Iron", "Stone"):
        name = "Land" + material
        clips[name] = (shoe(name, material, heavy=True), .86)
    for name, peak in (("WallSlap", .79), ("VaultHand", .61), ("JumpKick", .77), ("Hook", .86),
                       ("Silk", .79), ("Shift", .79), ("Pulse", .89), ("Wave", .87), ("Strike", .83), ("Metal", .68)):
        clips[name] = (gesture(name), peak)
    for name, (sound, peak) in clips.items():
        sound.finish(output / (name + ".wav"), peak)
    (output / "ContactClips.json").write_text(json.dumps(list(clips), indent=2), encoding="utf-8")


def render_reels():
    # Integer cycles over two seconds let the mixer loop the bed at any playback rate.
    t = np.arange(2 * RATE) / RATE
    phase = 2 * np.pi * t
    rng = np.random.default_rng(8047)
    friction = band_noise(rng, len(t), 820, 5400)
    teeth = (.5 + .5 * np.cos(phase * 35)) ** 3
    iron = (.32 * np.sin(phase * 292 + .25 * np.sin(phase * 35))
            + .12 * np.sin(phase * 584) + .065 * np.sin(phase * 1168)
            + (.033 + .073 * teeth) * friction + .06 * np.sin(phase * 70))
    bow = .86 + .14 * np.cos(phase * 7)
    silk = (bow * (.29 * np.sin(phase * 449 + .16 * np.sin(phase * 8))
                   + .115 * np.sin(phase * 898) + .052 * np.sin(phase * 1347))
            + .069 * band_noise(rng, len(t), 1480, 6250))
    for name, bed in (("ReelIron", iron), ("ReelSilk", silk)):
        write_wav(ROOT / (name + ".wav"), bed)


if __name__ == "__main__":
    if "--reels" in sys.argv:
        render_reels()
    else:
        if "--contacts" not in sys.argv:
            traversal_bed()
        render_contacts()
        render_reels()
