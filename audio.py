"""Geluiden, in code gegenereerd (geen geluidsbestanden nodig).

Geluid komt via HDMI (scherm/tv met speakers) of de 3,5 mm-uitgang van de Pi;
kies de uitgang met `sudo raspi-config` > System Options > Audio.
"""
import array
import math

import pygame

RATE = 22050


def _wave(freq, dur, vol, shape="sine"):
    n = int(RATE * dur)
    out = array.array("h")
    for i in range(n):
        ph = (i * freq / RATE) % 1.0
        if shape == "square":
            v = 1.0 if ph < 0.5 else -1.0
        elif shape == "saw":
            v = 2.0 * ph - 1.0
        else:
            v = math.sin(2 * math.pi * ph)
        fade = min(1.0, i / 80.0, (n - i) / 200.0)      # tegen geklik aan begin/eind
        out.append(int(32767 * vol * v * fade))
    return out


def _seq(*parts):
    out = array.array("h")
    for p in parts:
        out.extend(p)
    return out


class Audio:
    def __init__(self, cfg):
        self.ok = False
        self.sounds = {}
        if not cfg.SOUND:
            return
        try:
            pygame.mixer.quit()                # opnieuw starten met onze eigen instellingen
            pygame.mixer.init(frequency=RATE, size=-16, channels=1, buffer=512)
            v = cfg.SOUND_VOLUME
            defs = {
                "tik":      _wave(900, 0.05, 0.35 * v),
                "tik_snel": _wave(1500, 0.07, 0.55 * v),
                "klik":     _wave(600, 0.04, 0.30 * v),
                "aftel":    _wave(700, 0.15, 0.50 * v),
                "start":    _wave(1100, 0.35, 0.60 * v),
                "buzz":     _wave(880, 0.18, 0.60 * v),
                "goed":     _seq(_wave(660, 0.12, 0.5 * v), _wave(880, 0.12, 0.5 * v),
                                 _wave(1320, 0.25, 0.5 * v)),
                "fout":     _wave(220, 0.45, 0.6 * v, "saw"),
                "zoemer":   _wave(140, 1.2, 0.8 * v, "square"),
            }
            for name, samples in defs.items():
                self.sounds[name] = pygame.mixer.Sound(buffer=samples.tobytes())
            self.ok = True
        except Exception as e:
            print("[audio] geen geluid beschikbaar (%s)" % e)

    def play(self, name):
        s = self.sounds.get(name)
        if s:
            s.play()
