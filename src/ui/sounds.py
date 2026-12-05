import os
import time
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

try:
    from pygame import mixer
except ImportError:
    mixer = None


class SoundManager:

    def __init__(self, volume=0.50):

        self.volume = volume

        self.enabled = (
            os.environ.get("COUCHMODE_SOUND", "1") != "0"
            and mixer is not None
        )

        self.directory = (
            Path(__file__).resolve().parents[2]
            / "assets"
            / "sounds"
        )

        self.sounds = {}
        self.ready = False
        self.next_retry = 0.0

        if self.enabled:
            self.initialize()

    def initialize(self):

        if self.ready:
            return True

        if not self.enabled:
            return False

        if time.monotonic() < self.next_retry:
            return False

        try:

            mixer.init(
                frequency=48000,
                size=-16,
                channels=2,
                buffer=512
            )

            mixer.set_num_channels(4)

            for name in (
                "open",
                "navigate",
                "select",
                "close",
                "type"
            ):

                path = self.directory / f"{name}.wav"

                if path.is_file():

                    sound = mixer.Sound(str(path))
                    sound.set_volume(
                        self.volume * 0.70
                        if name == "type"
                        else self.volume
                    )

                    self.sounds[name] = sound

            self.ready = True

            print("Audio engine ready.", flush=True)

        except Exception as error:

            self.ready = False
            self.sounds.clear()
            mixer.quit()

            self.next_retry = time.monotonic() + 2

            print(
                f"Audio initialization failed: {error}",
                flush=True
            )

        return self.ready

    def play(self, name):

        if not self.initialize():
            return

        sound = self.sounds.get(name)

        if sound is None:
            return

        channels = {
            "open": 0,
            "close": 0,
            "navigate": 1,
            "select": 2,
            "type": 3
        }

        if name not in channels:
            return

        try:

            channel = mixer.Channel(channels[name])

            channel.play(sound)

        except Exception as error:

            print(
                f"Sound playback failed: {error}",
                flush=True
            )

    def stop_all(self):

        if self.ready and mixer.get_init():
            mixer.stop()
