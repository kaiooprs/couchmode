"""Generate the keyboard's Soft Resonance typing sound, without changing other WAVs."""
from generate_sounds import OUTPUT, generate


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    generate("type", 0.065, [
        (523.25, 0.000, 0.065, 1.0, 0.004, 0.0),
        (783.99, 0.003, 0.037, 0.085, 0.005, 0.0),
    ], peak=0.16, depth=0.018)


if __name__ == "__main__":
    main()
