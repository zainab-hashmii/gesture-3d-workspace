"""Offline soundtrack and one-shot celebration cues."""

from pathlib import Path
import pygame as pg


class StudioAudio:
    def __init__(self, enabled=True):
        self.available = self.enabled = False
        self.celebrating = False
        if not pg.mixer.get_init() or pg.mixer.get_num_channels() < 3:
            return
        root = Path(__file__).resolve().parents[1] / "assets" / "audio"
        try:
            self.loop = pg.mixer.Sound(str(root / "lakeside.wav"))
            self.chime = pg.mixer.Sound(str(root / "sparkle.wav"))
            self.voices = [pg.mixer.Sound(str(root / f"win{i}.wav")) for i in range(3)]
        except (OSError, pg.error) as exc:
            print(f"Sound unavailable: {exc}")
            return
        self.music, self.effects, self.speech = (pg.mixer.Channel(i) for i in range(3))
        self.available = True
        if enabled:
            self.toggle()

    @property
    def label(self):
        if not self.available:
            return "No audio"
        return "Sound on   M" if self.enabled else "Sound off   M"

    def toggle(self):
        if not self.available:
            return
        self.enabled = not self.enabled
        if self.enabled:
            self.music.set_volume(0.24)
            self.music.play(self.loop, loops=-1, fade_ms=650)
        else:
            self.music.stop()
            self.end_celebration()

    def celebrate(self, index):
        if not self.enabled:
            return
        self.celebrating = True
        self.music.set_volume(0.06)
        self.effects.set_volume(0.26)
        self.effects.play(self.chime)
        self.speech.play(self.voices[index % len(self.voices)])

    def end_celebration(self):
        self.effects.stop()
        self.speech.stop()
        self.celebrating = False

    def update(self, phase):
        if not self.enabled:
            return
        if self.celebrating and (
            phase != "Results" or not (self.speech.get_busy() or self.effects.get_busy())
        ):
            self.end_celebration()
        volume = 0.06 if self.celebrating else 0.12 if phase in ("Preview", "Paused") else 0.24
        self.music.set_volume(volume)
