"""CouchMode Sound Design v3.3: Soft Resonance — Gentle depth. Standard library only."""
import math
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 48000
OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "sounds"


def tone(buffer, frequency, start, duration, gain, attack, pan=0.0, tail=0.0):
    offset = round(start * SAMPLE_RATE)
    original_count = round(duration * SAMPLE_RATE)
    count = round((duration + tail) * SAMPLE_RATE)
    left_gain = math.cos((pan + 1) * math.pi / 4)
    right_gain = math.sin((pan + 1) * math.pi / 4)
    for i in range(count):
        t = i / SAMPLE_RATE
        progress = i / max(1, original_count - 1)
        if tail:
            # Preserve the attack and early decay, then stretch only the tail.
            # The rational time map joins with a continuous slope.
            pivot = 0.45 * (original_count - 1)
            if i > pivot:
                old_span = original_count - 1 - pivot
                new_span = count - 1 - pivot
                u = (i - pivot) / new_span
                k = new_span / old_span
                mapped = k * u / (1 + (k - 1) * u)
                progress = (pivot + old_span * mapped) / (original_count - 1)
        progress = min(1.0, progress)
        a = min(t / attack, 1.0)
        # Rounded attack and gentle decay, ending at zero.
        envelope = (0.5 - 0.5 * math.cos(math.pi * a)) * (1 - progress) ** 1.7
        phase = 2 * math.pi * frequency * t
        # Fixed pitch and very quiet overtones for a soft mallet-like timbre.
        sample = gain * envelope * (
            math.sin(phase)
            + 0.065 * math.sin(2 * phase) * math.exp(-8 * progress)
            + 0.018 * math.sin(3 * phase) * math.exp(-12 * progress)
        )
        index = offset + i
        if index < len(buffer):
            buffer[index][0] += sample * left_gain
            buffer[index][1] += sample * right_gain


def add_depth(buffer, amount):
    # Quiet, low-passed stereo reflections; no pitch modulation or new notes.
    # The dry signal retains its timing, and the reflections fade to zero.
    delay_a = round(0.023 * SAMPLE_RATE)
    delay_b = round(0.037 * SAMPLE_RATE)
    fade_count = round(0.025 * SAMPLE_RATE)
    filtered = []
    left = right = 0.0
    alpha = 1 - math.exp(-2 * math.pi * 1300 / SAMPLE_RATE)
    for l, r in buffer:
        left += alpha * (l - left)
        right += alpha * (r - right)
        filtered.append((left, right))
    for i, frame in enumerate(buffer):
        fade = min(1.0, (len(buffer) - 1 - i) / fade_count)
        fade = 0.5 - 0.5 * math.cos(math.pi * fade)
        if i >= delay_a:
            l, r = filtered[i - delay_a]
            frame[0] += amount * fade * r
            frame[1] += amount * fade * l
        if i >= delay_b:
            l, r = filtered[i - delay_b]
            frame[0] += amount * 0.45 * fade * l
            frame[1] += amount * 0.45 * fade * r


def generate(name, duration, notes, peak, depth):
    buffer = [[0.0, 0.0] for _ in range(round(duration * SAMPLE_RATE))]
    for note in notes:
        tone(buffer, *note)
    add_depth(buffer, depth)
    maximum = max((abs(v) for frame in buffer for v in frame), default=0.0)
    scale = peak / maximum if maximum else 0.0
    frames = bytearray()
    for left, right in buffer:
        frames.extend(struct.pack("<hh", round(left * scale * 32767), round(right * scale * 32767)))
    path = OUTPUT / f"{name}.wav"
    with wave.open(str(path), "wb") as file:
        file.setnchannels(2)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        file.writeframes(frames)
    print(f"Generated: {path.name} ({duration * 1000:.0f} ms)")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # Each note: frequency, start, duration, gain, attack, pan, optional tail.
    # Opening: the original rising fifth, with a quiet octave tail.
    generate("open", 0.850, [
        (440.00, 0.000, 0.310, 0.82, 0.045, -0.12),
        (659.25, 0.085, 0.335, 0.58, 0.040,  0.12, 0.430),
        (880.00, 0.155, 0.265, 0.12, 0.040,  0.00, 0.430),
    ], peak=0.38, depth=0.055)

    # Navigation: one stable note, warm and deliberately understated.
    generate("navigate", 0.125, [
        (659.25, 0.000, 0.090, 1.00, 0.009, 0.00, 0.035),
    ], peak=0.20, depth=0.025)

    # Selection: two gentle, distinct notes with a shared tail.
    generate("select", 0.305, [
        (659.25, 0.000, 0.145, 0.80, 0.014, -0.08),
        (880.00, 0.055, 0.145, 0.50, 0.018,  0.08, 0.105),
    ], peak=0.34, depth=0.040)

    # Closing: a quiet resolving chord, not a reversed opening.
    generate("close", 0.680, [
        (523.25, 0.000, 0.270, 0.50, 0.027, -0.10),
        (392.00, 0.035, 0.305, 0.75, 0.035,  0.10, 0.220),
        (261.63, 0.070, 0.270, 0.20, 0.045,  0.00, 0.340),
    ], peak=0.30, depth=0.050)


if __name__ == "__main__":
    main()
