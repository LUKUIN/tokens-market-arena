"""Render TMA's original volatility warning in mono without external samples."""
from pathlib import Path
import math
import random
import struct
import wave

rate = 24000
duration = 2.4
rng = random.Random(20261215)
samples = []
air = 0
for i in range(int(duration * rate)):
    t = i / rate
    air = .87 * air + .13 * rng.uniform(-1, 1)
    # Wind up for the 160 ms landing, then let two uneven strikes die away.
    swell = min(1, t / .16) ** 2 * math.exp(-4.8 * max(0, t - .16))
    signal = swell * (1.6 * air + .23 * math.sin(math.tau * (104*t + 285*t*t)))
    for start, amplitude in [(.16, 1), (.62, .48)]:
        dt = t - start
        if dt < 0:
            continue
        phase = math.tau * (64*dt + 3.8 * (1 - math.exp(-32*dt)))
        strike = math.sin(phase) + .56*math.sin(2*phase) + .26*math.sin(3.03*phase)
        signal += amplitude * min(1, dt/.005) * (
            strike * math.exp(-6.4*dt) + 1.6*air*math.exp(-23*dt))
    # Slightly detuned falling notes, audible on small laptop speakers as well.
    x = max(0, t - .14)
    for hz in (123.47, 130.81, 185):
        a = math.tau * hz * (.72*x + .25*(1-math.exp(-1.7*x)))
        signal += .26 * min(1, x/.07) * math.exp(-1.55*x) * (
            math.sin(a) + .44*math.sin(2.01*a) + .18*math.sin(3*a))
    samples.append(math.tanh(signal)*min(1, (duration-t)/.35))

peak = max(map(abs, samples))
with wave.open(str(Path(__file__).resolve().parents[1]/'src'/'wave-alert.wav'), 'wb') as f:
    f.setparams((1, 2, rate, 0, 'NONE', 'NONE'))
    f.writeframes(b''.join(struct.pack('<h', int(sample/peak*18400)) for sample in samples))
