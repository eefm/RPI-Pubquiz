#!/usr/bin/env python3
"""Pubquiz voor de Raspberry Pi.

Start:  python3 pubquiz.py
Test op een pc zonder knoppen:  python3 pubquiz.py --window --keyboard
  toetsen 1-4 = spelers, spatie of enter = quizmaster, Esc = stoppen
"""
import argparse
import os
import queue
import sys
import time

import pygame

import config
from audio import Audio
from hardware import Hardware
from quizlogic import (QuizGame, load_items, INTRO, KEUZE, AFTELLEN, VRAAG, FOUT,
                       GOED, ONTHULD, TUSSEN, EINDE)

BASE = os.path.dirname(os.path.abspath(__file__))
BG = (15, 23, 42)
PANEL = (30, 41, 59)
DIM = (24, 30, 42)
WHITE = (241, 245, 249)
GREY = (125, 135, 150)
DARK = (10, 14, 25)
GREEN = (34, 160, 90)
RED = (210, 50, 60)
AMBER = (245, 190, 25)

KEYS = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3,
        pygame.K_SPACE: 4, pygame.K_RETURN: 4, pygame.K_KP_ENTER: 4}


def wrap(text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if font.size(t)[0] <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


class UI:
    def __init__(self, screen):
        self.s = screen
        self.W, self.H = screen.get_size()
        self.u = self.H / 720.0
        self._fonts = {}

    def font(self, size):
        size = max(10, int(size * self.u))
        if size not in self._fonts:
            self._fonts[size] = pygame.font.Font(None, size)
        return self._fonts[size]

    def text(self, txt, size, color, x, y, align="center"):
        surf = self.font(size).render(txt, True, color)
        r = surf.get_rect()
        if align == "center":
            r.center = (x, y)
        elif align == "left":
            r.midleft = (x, y)
        else:
            r.midright = (x, y)
        self.s.blit(surf, r)
        return r

    def fit(self, txt, maxw, maxh, big, small):
        size = big
        while True:
            f = self.font(size)
            lines = wrap(txt, f, maxw)
            if len(lines) * f.get_linesize() <= maxh or size <= small:
                return f, lines
            size -= 4

    def paragraph(self, txt, area, big, small, color, center_v=True):
        f, lines = self.fit(txt, area.w, area.h, big, small)
        lh = f.get_linesize()
        y = area.y + (area.h - lh * len(lines)) // 2 if center_v else area.y
        for ln in lines:
            surf = f.render(ln, True, color)
            self.s.blit(surf, surf.get_rect(midtop=(area.centerx, y)))
            y += lh

    # ---- schermen -------------------------------------------------------
    def draw(self, game, now):
        self.s.fill(BG)
        if game.state == INTRO:
            self.intro()
        elif game.state == KEUZE:
            self.choose(game, now)
        elif game.state == AFTELLEN:
            self.countdown(game, now)
        elif game.state in (TUSSEN, EINDE):
            self.standings(game)
        else:
            self.question(game, now)
        self.scoreboard(game)
        if game.state == VRAAG and game.buzzer is not None:
            pygame.draw.rect(self.s, config.PLAYER_COLORS[game.buzzer],
                             (0, 0, self.W, self.H), int(10 * self.u))

    def intro(self):
        W, H = self.W, self.H
        self.text("PUBQUIZ", 170, WHITE, W // 2, 0.20 * H)
        self.text("Quizmaster: druk op de knop om te starten", 46, AMBER, W // 2, 0.38 * H)
        rules = [
            "De eerste die op zijn knop drukt mag antwoorden (zijn LED gaat branden)",
            "Kort drukken = volgende antwoord   |   %g s niet meer drukken = keuze staat vast"
            % config.CONFIRM_SECONDS,
            "Je hebt %d seconden per vraag" % config.TIMER_SECONDS,
            "Fout? Dan mogen alleen de anderen het opnieuw proberen",
        ]
        for i, r in enumerate(rules):
            self.text(r, 34, GREY, W // 2, (0.52 + i * 0.075) * H)

    def countdown(self, game, now):
        """Wachttijd voor de vraag: de vraag zelf is nog verborgen."""
        W, H = self.W, self.H
        self.text("Vraag %d/%d" % (game.index + 1, len(game.round)), 40, GREY, W // 2, 0.14 * H)
        self.text("Maak je klaar!", 90, WHITE, W // 2, 0.30 * H)
        self.text("%d" % (game.countdown_left(now) + 0.999), 330, AMBER, W // 2, 0.58 * H)
        self.text("Straks: wie het eerst drukt mag antwoorden", 32, GREY, W // 2, 0.83 * H)

    def choose(self, game, now):
        """Quizmaster kiest het aantal vragen."""
        W, H, u = self.W, self.H, self.u
        self.text("Hoeveel vragen?", 100, WHITE, W // 2, 0.14 * H)
        opts = game.choices()
        gap = int(24 * u)
        bw = int(0.19 * W)
        total = bw * len(opts) + gap * (len(opts) - 1)
        x0 = (W - total) // 2
        for i, n in enumerate(opts):
            r = pygame.Rect(x0 + i * (bw + gap), int(0.27 * H), bw, int(0.24 * H))
            sel = i == game.choice_idx
            pygame.draw.rect(self.s, AMBER if sel else PANEL, r, border_radius=int(18 * u))
            self.text(str(n), 120, DARK if sel else WHITE, r.centerx, r.centery)
        n_play = game.chosen_count()
        if n_play < opts[game.choice_idx]:
            note = "Er zijn maar %d vragen beschikbaar: je krijgt ze allemaal" % n_play
        else:
            note = "%d vragen beschikbaar" % game.available()
        self.text(note, 34, GREY, W // 2, 0.59 * H)
        self.text("Quizmaster: kort drukken = volgende keuze   |   %g s vasthouden = starten"
                  % config.HOLD_SECONDS, 34, AMBER, W // 2, 0.68 * H)
        hi = game.hold_info(now)
        if hi and hi[1] > 0.12:
            hb = pygame.Rect(int(0.3 * W), int(0.74 * H), int(0.4 * W), int(0.03 * H))
            pygame.draw.rect(self.s, PANEL, hb, border_radius=int(6 * u))
            hf = hb.copy()
            hf.w = int(hb.w * hi[1])
            pygame.draw.rect(self.s, AMBER, hf, border_radius=int(6 * u))
            self.text("Spel starten...", 26, GREY, W // 2, hb.bottom + 16 * u)

    def standings(self, game):
        """Tussenstand (na elke 10 vragen) en eindstand met winnaar en verliezer."""
        W, H, u = self.W, self.H, self.u
        final = game.state == EINDE
        names = lambda ps: " en ".join(config.PLAYER_NAMES[p] for p in ps)
        if final:
            self.text("EINDSTAND", 100, WHITE, W // 2, 0.10 * H)
        else:
            self.text("TUSSENSTAND", 100, WHITE, W // 2, 0.09 * H)
            self.text("na %d van de %d vragen" % (game.index + 1, len(game.round)),
                      36, GREY, W // 2, 0.17 * H)
        winners, losers, tie = game.winners_losers()
        top = 0.22 if not final else 0.19
        for row, (p, score, place) in enumerate(game.ranking()):
            y = (top + row * 0.12) * H
            r = pygame.Rect(int(0.2 * W), int(y), int(0.6 * W), int(0.10 * H))
            pygame.draw.rect(self.s, config.PLAYER_COLORS[p], r, border_radius=int(14 * u))
            self.text("%d. %s" % (place, config.PLAYER_NAMES[p]), 50, DARK,
                      r.x + 24 * u, r.centery, "left")
            if final and not tie and p in winners:
                self.text("WINNAAR", 34, DARK, r.centerx + 60 * u, r.centery)
            elif final and not tie and p in losers:
                self.text("VERLIEZER", 34, DARK, r.centerx + 60 * u, r.centery)
            self.text(str(score), 58, DARK, r.right - 28 * u, r.centery, "right")
        if final:
            if tie:
                self.text("Gelijkspel: iedereen heeft %d punten" % game.scores[0],
                          48, AMBER, W // 2, 0.755 * H)
            else:
                self.text("%s: %s" % ("Winnaars" if len(winners) > 1 else "Winnaar", names(winners)),
                          48, GREEN, W // 2, 0.755 * H)
                self.text("%s: %s" % ("Verliezers" if len(losers) > 1 else "Verliezer", names(losers)),
                          48, RED, W // 2, 0.82 * H)
            self.text("Quizmaster: druk op de knop voor een nieuw spel", 30, AMBER, W // 2, 0.865 * H)
        else:
            self.text("Quizmaster: druk op de knop voor de volgende vraag", 36, AMBER, W // 2, 0.83 * H)

    def question(self, game, now):
        W, H, u = self.W, self.H, self.u
        q = game.current
        m = int(34 * u)
        self.text(q.category, 28, GREY, m, 0.05 * H, "left")
        self.text("Vraag %d/%d" % (game.index + 1, len(game.round)), 28, GREY,
                  W - m, 0.05 * H, "right")
        self.paragraph(q.text, pygame.Rect(m, int(0.09 * H), W - 2 * m, int(0.20 * H)),
                       68, 30, WHITE)
        self.options(game, pygame.Rect(m, int(0.31 * H), W - 2 * m, int(0.35 * H)))

        st = game.state
        name = lambda p: config.PLAYER_NAMES[p]
        cy = 0.715 * H
        if st == VRAAG:
            left = game.time_left(now)
            frac = left / config.TIMER_SECONDS
            col = GREEN if left > 10 else (AMBER if left > 5 else RED)
            bar = pygame.Rect(m, int(0.69 * H), W - 2 * m - int(120 * u), int(0.05 * H))
            pygame.draw.rect(self.s, PANEL, bar, border_radius=int(8 * u))
            fill = bar.copy()
            fill.w = int(bar.w * frac)
            if fill.w > 0:
                pygame.draw.rect(self.s, col, fill, border_radius=int(8 * u))
            self.text("%d" % (left + 0.999), 70, col, W - m - 50 * u, cy, "center")
            if game.buzzer is None:
                msg = "Wie weet het? Druk op je knop!"
                if game.locked:
                    msg += "   (geblokkeerd: %s)" % ", ".join(name(p) for p in sorted(game.locked))
                self.text(msg, 40, WHITE, W // 2, 0.79 * H)
            else:
                if game.cursor is None:
                    msg = "%s: druk kort op je knop om een antwoord te kiezen" % name(game.buzzer)
                else:
                    msg = "%s kiest %s - blijf drukken voor een ander antwoord" % (
                        name(game.buzzer), chr(65 + game.cursor))
                self.text(msg, 36, config.PLAYER_COLORS[game.buzzer], W // 2, 0.79 * H)
            hi = game.hold_info(now)
            if hi and hi[1] > 0.12:
                btn, f = hi
                hb = pygame.Rect(int(0.3 * W), int(0.83 * H), int(0.4 * W), int(0.03 * H))
                pygame.draw.rect(self.s, PANEL, hb, border_radius=int(6 * u))
                hf = hb.copy()
                hf.w = int(hb.w * f)
                pygame.draw.rect(self.s, AMBER, hf, border_radius=int(6 * u))
                self.text("Keuze wordt vastgezet..." if btn == game.buzzer else "Vraag overslaan...",
                          26, GREY, W // 2, hb.bottom + 16 * u)
        elif st == GOED:
            self.text("GOED!", 96, GREEN, W // 2, 0.71 * H)
            self.text("+%d punt voor %s" % (config.POINTS_CORRECT, name(game.buzzer)),
                      38, WHITE, W // 2, 0.79 * H)
            self.text("Quizmaster: druk op de knop voor de volgende vraag", 32, AMBER, W // 2, 0.845 * H)
        elif st == FOUT:
            self.text("FOUT!" if game.message == "Fout antwoord" else "TE LAAT!",
                      96, RED, W // 2, 0.71 * H)
            self.text("%s is af voor deze vraag" % name(game.buzzer), 38, WHITE, W // 2, 0.79 * H)
            if len(game.locked) < game.nplayers:
                tip = "Quizmaster: druk op de knop voor retry - alleen de anderen mogen antwoorden"
            else:
                tip = "Quizmaster: druk op de knop om het goede antwoord te tonen"
            self.text(tip, 32, AMBER, W // 2, 0.845 * H)
        elif st == ONTHULD:
            self.text(game.message.upper() + "!", 80, RED, W // 2, 0.71 * H)
            self.text("Antwoord: %s" % q.answer, 42, WHITE, W // 2, 0.79 * H)
            self.text("Quizmaster: druk op de knop voor de volgende vraag", 32, AMBER, W // 2, 0.845 * H)

    def options(self, game, area):
        q = game.current
        u = self.u
        n = len(q.options)
        cols = 2
        rows = (n + 1) // 2
        gap = int(16 * u)
        bw = (area.w - gap * (cols - 1)) // cols
        bh = (area.h - gap * (rows - 1)) // rows
        reveal = game.state in (GOED, ONTHULD)
        for i, opt in enumerate(q.options):
            r = pygame.Rect(area.x + (i % cols) * (bw + gap),
                            area.y + (i // cols) * (bh + gap), bw, bh)
            fill, tcol = PANEL, WHITE
            if i in game.eliminated:
                fill, tcol = DIM, GREY
            if game.state == VRAAG and game.buzzer is not None and i == game.cursor:
                fill, tcol = config.PLAYER_COLORS[game.buzzer], DARK
            if game.state == FOUT and i == game.chosen:
                fill, tcol = RED, WHITE
            if reveal and i == q.correct:
                fill, tcol = GREEN, WHITE
            pygame.draw.rect(self.s, fill, r, border_radius=int(14 * u))
            rad = int(min(26 * u, bh * 0.32))
            c = (r.x + rad + int(16 * u), r.centery)
            pygame.draw.circle(self.s, DARK if fill != PANEL else BG, c, rad)
            self.text(chr(65 + i), 40, WHITE, c[0], c[1])
            inner = pygame.Rect(c[0] + rad + int(14 * u), r.y + int(6 * u),
                                r.w - (c[0] - r.x) - rad - int(30 * u), r.h - int(12 * u))
            f, lines = self.fit(opt, inner.w, inner.h, 44, 22)
            lh = f.get_linesize()
            y = inner.y + (inner.h - lh * len(lines)) // 2
            for ln in lines:
                surf = f.render(ln, True, tcol)
                self.s.blit(surf, surf.get_rect(midleft=(inner.x, y + lh // 2)))
                if i in game.eliminated and game.state != GOED:
                    pygame.draw.line(self.s, tcol, (inner.x, y + lh // 2),
                                     (inner.x + surf.get_width(), y + lh // 2), max(2, int(3 * u)))
                y += lh

    def scoreboard(self, game):
        W, H, u = self.W, self.H, self.u
        n = game.nplayers
        gap = int(14 * u)
        m = int(34 * u)
        cw = (W - 2 * m - gap * (n - 1)) // n
        y = int(0.895 * H)
        h = int(0.085 * H)
        for p in range(n):
            r = pygame.Rect(m + p * (cw + gap), y, cw, h)
            col = config.PLAYER_COLORS[p]
            out = game.state in (VRAAG, FOUT) and p in game.locked
            pygame.draw.rect(self.s, DIM if out else col, r, border_radius=int(12 * u))
            if game.state in (VRAAG, FOUT, GOED) and p == game.buzzer:
                pygame.draw.rect(self.s, WHITE, r, max(3, int(5 * u)), border_radius=int(12 * u))
            tc = GREY if out else DARK
            self.text(config.PLAYER_NAMES[p], 34, tc, r.x + 18 * u, r.centery, "left")
            self.text(str(game.scores[p]), 48, tc, r.right - 20 * u, r.centery, "right")


def find_questions(explicit=None):
    if explicit:
        return explicit
    for name in ("vragen.json", "vragen_voorbeeld.json"):
        p = os.path.join(BASE, name)
        if os.path.exists(p):
            return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", action="store_true", help="in een venster i.p.v. fullscreen")
    ap.add_argument("--keyboard", action="store_true", help="GPIO niet gebruiken")
    ap.add_argument("--vragen", help="pad naar een eigen vragen.json")
    args = ap.parse_args()

    path = find_questions(args.vragen)
    if not path:
        sys.exit("Geen vragenbestand gevonden. Draai eerst: python3 fetch_vragen.py")
    items = load_items(path)
    if len(items) < config.NUM_OPTIONS:
        sys.exit("Te weinig vragen in %s" % path)
    print("%d vragen geladen uit %s" % (len(items), path))

    pygame.init()
    windowed = args.window or not config.FULLSCREEN
    if windowed:
        screen = pygame.display.set_mode(config.WINDOW_SIZE)
    else:
        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        pygame.mouse.set_visible(False)
    pygame.display.set_caption("Pubquiz")

    hw = Hardware(config, use_gpio=not args.keyboard)
    hw.led_test()
    audio = Audio(config)
    game = QuizGame(items, config)
    ui = UI(screen)
    clock = pygame.time.Clock()
    running = True
    try:
        while running:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running = False
                elif e.type == pygame.KEYDOWN:
                    if e.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif e.key in KEYS:
                        hw.push("press", KEYS[e.key])
                elif e.type == pygame.KEYUP and e.key in KEYS:
                    hw.push("release", KEYS[e.key])
            while True:                      # knop-events in volgorde van binnenkomst
                try:
                    t, kind, btn = hw.q.get_nowait()
                except queue.Empty:
                    break
                (game.press if kind == "press" else game.release)(btn, t)
            now = time.monotonic()
            game.tick(now)
            for snd in game.pop_sounds():
                audio.play(snd)
            hw.set_leds(game.leds(now))
            ui.draw(game, now)
            pygame.display.flip()
            clock.tick(config.FPS)
    finally:
        hw.set_leds([False] * game.nplayers)
        hw.close()
        pygame.quit()


if __name__ == "__main__":
    main()
