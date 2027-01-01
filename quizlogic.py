"""Spellogica van de pubquiz.

Geen hardware en geen pygame in dit bestand, zodat het goed te testen is.
Knop-ids: 0..3 = spelers, 4 = quizmaster (= aantal spelers).
Alle tijden zijn seconden (time.monotonic()).
"""
import difflib
import json
import math
import random
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import List

INTRO, KEUZE, AFTELLEN, VRAAG, FOUT, GOED, ONTHULD, TUSSEN, EINDE = (
    "intro", "keuze", "aftellen", "vraag", "fout", "goed", "onthuld", "tussen", "einde")

_NUM = re.compile(r"^-?\d+$")
_NUM_ANY = re.compile(r"^-?\d+([.,]\d+)?$")


@dataclass
class Question:
    text: str
    answer: str
    category: str
    options: List[str] = field(default_factory=list)
    correct: int = 0


def load_items(path):
    with open(path, encoding="utf-8") as f:
        items = json.load(f)
    return [i for i in items if i.get("vraag") and i.get("antwoord")]


def _norm(s):
    return re.sub(r"\s+", " ", s.strip().lower())


def _near_numbers(v, rng, k):
    """k getallen in de buurt van v, met afwisselende afstanden."""
    av = abs(v)
    if 1000 <= v <= 2100:                       # jaartal
        offs = [1, 2, 3, 4, 5, 8, 10, 12, 15, 20, 25, 30, 50]
    elif av <= 12:
        offs = [1, 2, 3, 4, 5, 6]
    elif av <= 100:
        step = max(1, round(av * 0.1))
        offs = sorted({1, 2, 3, 5, 10, step, 2 * step, 3 * step, 4 * step})
    else:
        step = max(1, 10 ** (len(str(av)) - 2))
        offs = [m * step for m in (1, 2, 3, 4, 5, 6, 8, 10)] + [1, 2, 5]
    cands = []
    for o in offs:
        for c in (v + o, v - o):
            if c != v and not (v >= 0 and c < 0):
                cands.append((abs(c - v) * rng.uniform(0.6, 1.8), c))
    cands.sort()
    top = [c for _, c in cands[: max(2 * k, 6)]]
    rng.shuffle(top)
    return top[:k]


def _similarity_cost(a, correct, rng, used):
    """Lager = lijkt meer op het juiste antwoord (vorm, lengte, beginletters)."""
    wa, wc = a.split(), correct.split()
    cost = 0.0
    if wa and wc and wa[0].lower() == wc[0].lower():
        cost -= 3                               # bv. beide beginnen met "De"
    cost += abs(len(wa) - len(wc)) * 1.5
    cost += abs(len(a) - len(correct)) / max(4, len(correct)) * 3
    if a[:1].isupper() != correct[:1].isupper():
        cost += 2
    cost -= 4 * difflib.SequenceMatcher(None, a.lower(), correct.lower()).ratio()
    cost += used.get(a, 0) * 2                  # vermijd steeds dezelfde missers
    cost += rng.random() * 3                    # variatie tussen spellen
    return cost


def build_options(item, pool, n, rng, used=None):
    """Maak n antwoordopties: het juiste antwoord + n-1 foute die er op lijken.

    - getal of jaartal: getallen in de buurt (bv. 1945 -> 1943, 1948, 1939)
    - tekst met een getal erin ("9 weken"): het getal wordt aangepast
    - overig: antwoorden van andere vragen UIT DEZELFDE CATEGORIE, gekozen op
      overeenkomst in vorm, lengte en beginletters, met willekeurige variatie.
      Alleen als die categorie te weinig antwoorden heeft, wordt aangevuld
      met de meest gelijkende antwoorden uit andere categorieen.
    Heeft de vraag een eigen lijst 'opties', dan wordt die gebruikt.
    """
    used = used if used is not None else {}
    correct = item["antwoord"].strip()
    if item.get("opties"):
        opts = [o.strip() for o in item["opties"]]
        if correct not in opts:
            opts.append(correct)
        rng.shuffle(opts)
        return opts, opts.index(correct)

    seen = {_norm(correct)}
    wrong = []

    def add(a):
        if _norm(a) not in seen and len(wrong) < n - 1:
            seen.add(_norm(a))
            wrong.append(a)

    if _NUM.match(correct):
        for c in _near_numbers(int(correct), rng, n - 1):
            add(str(c))
    else:
        m = re.search(r"\d+", correct)
        if m and not _NUM_ANY.match(correct):    # "9 weken" -> "7 weken"
            for c in _near_numbers(int(m.group()), rng, n - 1):
                add(correct[: m.start()] + str(c) + correct[m.end():])

    is_num = bool(_NUM_ANY.match(correct))
    for same_cat in (True, False):               # eerst alleen de eigen categorie
        if len(wrong) >= n - 1:
            break
        cands = []
        for p in pool:
            a = p["antwoord"].strip()
            na = _norm(a)
            if (p.get("categorie") == item.get("categorie")) != same_cat:
                continue
            if na in seen or bool(_NUM_ANY.match(a)) != is_num:
                continue
            if na in _norm(correct) or _norm(correct) in na:
                continue                         # "kip" vs "de kip" = onduidelijk
            cands.append((_similarity_cost(a, correct, rng, used), a))
        cands.sort()
        ordered = [a for _, a in cands]
        near = ordered[: max(3 * (n - 1), 8)]     # de meest gelijkende kandidaten...
        rng.shuffle(near)                          # ...in willekeurige volgorde
        for a in near + ordered[len(near):]:
            add(a)

    opts = wrong + [correct]
    rng.shuffle(opts)
    return opts, opts.index(correct)


class QuizGame:
    def __init__(self, items, cfg, rng=None):
        self.items = items
        self.cfg = cfg
        self.rng = rng or random.Random()
        self.nplayers = len(cfg.BUTTON_PINS)
        self.qm = self.nplayers
        self.scores = [0] * self.nplayers
        self.state = INTRO
        self.down = {}          # btn -> {"t": tijd, "consumed": bool}
        self.round: List[Question] = []
        self.index = -1
        self.choice_idx = 0
        self._used = Counter()
        self.sounds = []
        self._clear_question()

    # ---- helpers ---------------------------------------------------------
    def _clear_question(self):
        self.buzzer = None
        self.cursor = None
        self.chosen = None
        self.locked = set()
        self.eliminated = set()
        self.timer_start = 0.0
        self.last_move = 0.0
        self._last_sec = None
        self.countdown_start = 0.0
        self._cd_sec = None
        self.message = ""

    def countdown_left(self, now):
        if self.state != AFTELLEN:
            return 0.0
        return max(0.0, getattr(self.cfg, "START_DELAY_SECONDS", 3) - (now - self.countdown_start))

    def pop_sounds(self):
        out, self.sounds = self.sounds, []
        return out

    @property
    def current(self):
        if 0 <= self.index < len(self.round):
            return self.round[self.index]
        return None

    def time_left(self, now):
        if self.state != VRAAG:
            return 0.0
        return max(0.0, self.cfg.TIMER_SECONDS - (now - self.timer_start))

    def _next_cursor(self, start):
        n = len(self.current.options)
        for step in range(1, n + 1):
            c = (start + step) % n
            if c not in self.eliminated:
                return c
        return start

    def hold_info(self, now):
        """(knop, fractie 0..1): voortgang van 'keuze wordt vastgezet' (speler)
        of van een lange druk van de quizmaster (overslaan)."""
        if self.state == KEUZE:
            d = self.down.get(self.qm)
            if d and not d["consumed"]:
                return self.qm, min(1.0, (now - d["t"]) / self.cfg.HOLD_SECONDS)
            return None
        if self.state != VRAAG:
            return None
        if self.buzzer is not None and self.cursor is not None:
            return self.buzzer, min(1.0, (now - self.last_move) / self.cfg.CONFIRM_SECONDS)
        d = self.down.get(self.qm)
        if d and not d["consumed"]:
            return self.qm, min(1.0, (now - d["t"]) / self.cfg.HOLD_SECONDS)
        return None

    # ---- spelverloop -----------------------------------------------------
    def _pool(self):
        pool = [i for i in self.items
                if not self.cfg.CATEGORIES or i.get("categorie") in self.cfg.CATEGORIES]
        return pool or list(self.items)

    def available(self):
        """Aantal beschikbare vragen (na categorie-filter)."""
        return len(self._pool())

    def choices(self):
        return list(getattr(self.cfg, "QUESTION_CHOICES", [30, 50, 100, 150]))

    def chosen_count(self):
        """Aantal vragen dat het spel daadwerkelijk krijgt bij de gemarkeerde keuze."""
        return min(self.choices()[self.choice_idx], self.available(),
                   getattr(self.cfg, "MAX_QUESTIONS", 150))

    def start_game(self, now, count=None):
        pool = self._pool()
        self.rng.shuffle(pool)
        self.round = []
        limit = min(count or self.cfg.NUM_QUESTIONS, getattr(self.cfg, "MAX_QUESTIONS", 150))
        for it in pool[:limit]:
            opts, ci = build_options(it, self.items, self.cfg.NUM_OPTIONS, self.rng, self._used)
            self._used.update(o for j, o in enumerate(opts) if j != ci)
            self.round.append(Question(it["vraag"], it["antwoord"].strip(),
                                       it.get("categorie", ""), opts, ci))
        self.scores = [0] * self.nplayers
        self.index = -1
        self.next_question(now)

    def next_question(self, now):
        self.index += 1
        if self.index >= len(self.round):
            self.state = EINDE
            self._clear_question()
            return
        self._clear_question()
        delay = getattr(self.cfg, "START_DELAY_SECONDS", 3)
        every = getattr(self.cfg, "DELAY_EVERY_QUESTION", True)
        if delay > 0 and (every or self.index == 0):
            self.countdown_start = now           # eerst aftellen, vraag nog verborgen
            self.state = AFTELLEN
        else:
            self.timer_start = now
            self.state = VRAAG

    def _after_question(self, now):
        """Na elke INTERIM_EVERY vragen eerst een tussenstand (niet na de laatste)."""
        done = self.index + 1
        every = getattr(self.cfg, "INTERIM_EVERY", 10)
        if every and done < len(self.round) and done % every == 0:
            self.state = TUSSEN
            self.sounds.append("goed")
        else:
            self.next_question(now)

    def ranking(self):
        """[(speler, score, plaats)] van hoog naar laag; gelijke scores delen een plaats."""
        order = sorted(range(self.nplayers), key=lambda p: (-self.scores[p], p))
        return [(p, self.scores[p], 1 + sum(1 for x in self.scores if x > self.scores[p]))
                for p in order]

    def winners_losers(self):
        """(winnaars, verliezers, gelijkspel). Bij gelijke scores meerdere namen."""
        hi, lo = max(self.scores), min(self.scores)
        if hi == lo:
            return [], [], True
        return ([p for p in range(self.nplayers) if self.scores[p] == hi],
                [p for p in range(self.nplayers) if self.scores[p] == lo], False)

    def _retry_or_reveal(self, now):
        """Opnieuw openen voor de spelers die nog niet geweest zijn."""
        if len(self.locked) < self.nplayers:
            self.buzzer = None
            self.cursor = None
            self.chosen = None
            self.timer_start = now
            self._last_sec = None
            self.state = VRAAG
            self.message = ""
        else:
            self.message = "Niemand had het goed"
            self.state = ONTHULD

    def _confirm(self, now, silent=False):
        q = self.current
        self.chosen = self.cursor
        if self.chosen == q.correct:
            self.scores[self.buzzer] += self.cfg.POINTS_CORRECT
            self.state = GOED
            if not silent:
                self.sounds.append("goed")
        else:
            if getattr(self.cfg, "ELIMINATE_WRONG", True):
                self.eliminated.add(self.chosen)
            self.locked.add(self.buzzer)
            self.message = "Fout antwoord"
            self.state = FOUT
            if not silent:
                self.sounds.append("fout")

    def _timeout(self, now):
        self.sounds.append("zoemer")
        if self.buzzer is None:
            self.message = "De tijd is om"
            self.state = ONTHULD
        elif self.cursor is not None:            # gekozen maar nog niet vastgezet
            self._confirm(now, silent=True)
        else:
            self.locked.add(self.buzzer)
            self.chosen = None
            self.message = "Te laat"
            self.state = FOUT

    def _qm_short(self, now):
        s = self.state
        if s == INTRO:                           # eerst: aantal vragen kiezen
            self.state = KEUZE
            self.choice_idx = min(getattr(self.cfg, "DEFAULT_CHOICE", 0),
                                  len(self.choices()) - 1)
        elif s == KEUZE:                         # korte druk = volgende keuze
            self.choice_idx = (self.choice_idx + 1) % len(self.choices())
            self.sounds.append("klik")
        elif s == VRAAG:
            if self.buzzer is not None:          # quizmaster: antwoord fout -> reset
                self.locked.add(self.buzzer)
                self.message = "Reset door quizmaster"
                self._retry_or_reveal(now)
        elif s == FOUT:
            self._retry_or_reveal(now)           # retry, alleen de anderen mogen
        elif s in (GOED, ONTHULD):
            self._after_question(now)
        elif s == TUSSEN:
            self.next_question(now)
        elif s == EINDE:
            self.state = INTRO

    def _skip(self, now):
        self.message = "Vraag overgeslagen"
        self.state = ONTHULD

    # ---- invoer ----------------------------------------------------------
    def press(self, btn, now):
        if btn in self.down:
            return
        d = {"t": now, "consumed": True}
        self.down[btn] = d
        if btn == self.qm:
            d["consumed"] = False
            return
        if self.state != VRAAG:
            return
        if self.buzzer is None:
            if btn in self.locked:
                return
            self.buzzer = btn                    # eerste drukker wint
            self.cursor = None                   # nog niets gekozen
            self.chosen = None
            self.sounds.append("buzz")
        elif btn == self.buzzer:                 # elke korte druk = volgend antwoord
            self.cursor = self._next_cursor(-1 if self.cursor is None else self.cursor)
            self.last_move = now
            self.sounds.append("klik")

    def release(self, btn, now):
        d = self.down.pop(btn, None)
        if d is None or d["consumed"]:
            return
        if btn == self.qm:
            self._qm_short(now)

    def tick(self, now):
        # quizmaster lang indrukken: vraag overslaan (vraag) of starten (keuze)
        d = self.down.get(self.qm)
        if d and not d["consumed"] and now - d["t"] >= self.cfg.HOLD_SECONDS:
            if self.state == VRAAG:              # lang indrukken = vraag overslaan
                d["consumed"] = True
                self._skip(now)
            elif self.state == KEUZE:            # lang indrukken = spel starten
                d["consumed"] = True
                self.start_game(now, self.choices()[self.choice_idx])
        if self.state == AFTELLEN:               # vraag verschijnt na de wachttijd
            left = self.countdown_left(now)
            if left <= 0:
                self.timer_start = now           # de 20 s lopen pas nu
                self._last_sec = None
                self.state = VRAAG
                self.sounds.append("start")
            else:
                sec = int(math.ceil(left))
                if sec != self._cd_sec:
                    self._cd_sec = sec
                    self.sounds.append("aftel")
            return
        if self.state != VRAAG:
            return
        # keuze staat vast als de speler even niet meer drukt
        if (self.buzzer is not None and self.cursor is not None
                and now - self.last_move >= self.cfg.CONFIRM_SECONDS):
            self._confirm(now)
            return
        left = self.cfg.TIMER_SECONDS - (now - self.timer_start)
        if left <= 0:
            self._timeout(now)
            return
        sec = int(math.ceil(left))
        if sec != self._last_sec:                # tik per seconde, sneller de laatste 5
            self._last_sec = sec
            self.sounds.append("tik_snel" if sec <= 5 else "tik")

    # ---- LED's -----------------------------------------------------------
    def leds(self, now):
        n = self.nplayers
        out = [False] * n
        fast = int(now * 6) % 2 == 0
        slow = int(now * 1.5) % 2 == 0
        if self.state in (INTRO, KEUZE):
            out[int(now * 4) % n] = True
        elif self.state == VRAAG:
            if self.buzzer is None:
                if self.locked:                  # retry: wie mag nog knippert
                    out = [(p not in self.locked) and slow for p in range(n)]
            else:
                out[self.buzzer] = True if self.time_left(now) > 5 else fast
        elif self.state == GOED:
            out[self.buzzer] = fast
        elif self.state in (TUSSEN, EINDE):
            best = max(self.scores)
            out = [s == best and fast for s in self.scores]
        return out
