"""Build TMA's short electronic warning. Standard library only, no sampled material."""
from pathlib import Path
import math
import random
import struct
import wave

rate = 24000
samples = [0.] * int(1.55 * rate)
rng = random.Random(20261215)
for start, frequency in [(0, 493.88), (.23, 392), (.49, 293.66)]:
    noise = 0
    for i in range(rate):
        t = i/rate
        phase = math.tau * frequency * t + 2.6 * (1 - math.exp(-26*t))
        bright = math.sin(phase + .7*math.sin(2.01*phase)) + .26*math.sin(3.02*phase)
        noise = .75*noise + .25*rng.uniform(-1, 1)
        pulse = math.sin(math.tau*71*t + 9*(1-math.exp(-33*t))) + noise
        samples[int(start*rate) + i] += min(1, t/.009) * min(1, (1-t)/.1) * (
            .6*bright*math.exp(-7*t) + pulse*math.exp(-17*t))
peak = max(map(abs, samples))
with wave.open(str(Path(__file__).resolve().parents[1]/'src'/'wave-alert.wav'), 'wb') as f:
    f.setparams((1, 2, rate, 0, 'NONE', 'NONE'))
    f.writeframes(b''.join(struct.pack('<h', int(sample/peak*18400)) for sample in samples))
