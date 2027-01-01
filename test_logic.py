"""Draai met: python3 test_logic.py"""
import random
import unittest

from quizlogic import (QuizGame, build_options, INTRO, VRAAG, FOUT, GOED,
                       ONTHULD, TUSSEN, EINDE, KEUZE, AFTELLEN)

ITEMS = [
    {"categorie": "Geo", "vraag": "Hoofdstad van Frankrijk?", "antwoord": "Parijs"},
    {"categorie": "Geo", "vraag": "Hoofdstad van Italie?", "antwoord": "Rome"},
    {"categorie": "Geo", "vraag": "Hoofdstad van Spanje?", "antwoord": "Madrid"},
    {"categorie": "Geo", "vraag": "Hoofdstad van Duitsland?", "antwoord": "Berlijn"},
    {"categorie": "Geo", "vraag": "Hoofdstad van Belgie?", "antwoord": "Brussel"},
    {"categorie": "Alg", "vraag": "Poten van een spin?", "antwoord": "8"},
    {"categorie": "Alg", "vraag": "Minuten in een uur?", "antwoord": "60"},
    {"categorie": "Gesch", "vraag": "Einde WO2?", "antwoord": "1945"},
    {"categorie": "Dier", "vraag": "Dracht poes?", "antwoord": "9 weken"},
]


class Cfg:
    BUTTON_PINS = [1, 2, 3, 4]
    TIMER_SECONDS = 20
    HOLD_SECONDS = 2.0
    CONFIRM_SECONDS = 2.0
    NUM_QUESTIONS = 3
    NUM_OPTIONS = 4
    POINTS_CORRECT = 1
    CATEGORIES = []
    START_DELAY_SECONDS = 0      # in de meeste tests geen wachttijd


def new_game(cfg=Cfg):
    g = QuizGame(ITEMS, cfg, random.Random(1))
    g.start_game(0.0)
    return g


def tap(g, btn, t):
    g.press(btn, t)
    g.release(btn, t + 0.1)


def pick(g, player, target, t):
    """Korte drukken tot de markering op `target` staat; geeft nieuwe tijd terug."""
    while g.cursor != target:
        tap(g, player, t)
        t += 0.3
    return t


def pick_correct(g, player, t):
    return pick(g, player, g.current.correct, t)


def pick_wrong(g, player, t):
    q = g.current
    wrong = [i for i in range(len(q.options)) if i != q.correct and i not in g.eliminated][0]
    return pick(g, player, wrong, t)


def hold(g, btn, t, secs=2.1):
    g.press(btn, t)
    g.tick(t + secs)
    g.release(btn, t + secs + 0.05)


class LogicTests(unittest.TestCase):
    def test_correct_flow_without_holding(self):
        g = new_game()
        tap(g, 1, 1.0)                       # speler 2 is eerst
        self.assertEqual(g.buzzer, 1)
        self.assertIsNone(g.cursor)          # buzz kiest nog niets
        tap(g, 0, 1.2)                       # andere speler wordt genegeerd
        self.assertEqual(g.buzzer, 1)
        t = pick_correct(g, 1, 2.0)          # alleen korte drukken
        g.tick(t + 1.0)
        self.assertEqual(g.state, VRAAG)     # nog niet vast
        g.tick(t + 2.1)                      # 2 s niet gedrukt -> vast
        self.assertEqual(g.state, GOED)
        self.assertEqual(g.scores[1], 1)
        tap(g, 4, 10.0)
        self.assertEqual((g.state, g.index), (VRAAG, 1))
        self.assertIsNone(g.buzzer)

    def test_no_auto_pick_after_buzz(self):
        g = new_game()
        tap(g, 0, 1.0)
        g.tick(10.0)                         # lang nadenken: er gebeurt niets
        self.assertEqual(g.state, VRAAG)
        self.assertIsNone(g.cursor)

    def test_first_press_selects_A_then_cycles(self):
        g = new_game()
        tap(g, 0, 1.0)
        tap(g, 0, 2.0)
        self.assertEqual(g.cursor, 0)
        tap(g, 0, 2.5)
        self.assertEqual(g.cursor, 1)
        for i in range(3):
            tap(g, 0, 3.0 + i * 0.3)
        self.assertEqual(g.cursor, 0)        # na D weer A

    def test_each_press_restarts_confirm_wait(self):
        g = new_game()
        tap(g, 0, 1.0)
        tap(g, 0, 2.0)
        g.tick(3.5)
        tap(g, 0, 3.6)                       # nog net op tijd: volgend antwoord
        g.tick(5.0)
        self.assertEqual(g.state, VRAAG)
        g.tick(5.8)
        self.assertNotEqual(g.state, VRAAG)

    def test_wrong_then_retry_only_others(self):
        g = new_game()
        tap(g, 0, 1.0)
        t = pick_wrong(g, 0, 2.0)
        wrong = g.cursor
        g.tick(t + 2.1)
        self.assertEqual(g.state, FOUT)
        self.assertIn(wrong, g.eliminated)
        self.assertEqual(g.scores[0], 0)
        tap(g, 4, 20.0)                      # quizmaster: retry
        self.assertEqual(g.state, VRAAG)
        self.assertAlmostEqual(g.time_left(20.1), 20.0, places=1)
        tap(g, 0, 21.0)                      # speler 1 is geblokkeerd
        self.assertIsNone(g.buzzer)
        tap(g, 2, 21.5)                      # speler 3 mag wel
        self.assertEqual(g.buzzer, 2)
        tap(g, 2, 22.0)
        self.assertNotIn(g.cursor, g.eliminated)

    def test_everyone_wrong_reveals(self):
        class NoElim(Cfg):
            ELIMINATE_WRONG = False
        g = new_game(NoElim)
        t = 1.0
        for p in range(4):
            tap(g, p, t)
            t = pick_wrong(g, p, t + 1)
            g.tick(t + 2.1)
            t += 3
            self.assertEqual(g.state, FOUT)
            tap(g, 4, t)
            t += 1
        self.assertEqual(g.state, ONTHULD)
        tap(g, 4, t)
        self.assertEqual(g.index, 1)

    def test_timeout_nobody_buzzes(self):
        g = new_game()
        g.pop_sounds()
        g.tick(20.5)
        self.assertEqual(g.state, ONTHULD)
        self.assertIn("zoemer", g.pop_sounds())
        tap(g, 4, 25)
        self.assertEqual(g.state, VRAAG)

    def test_timeout_buzzer_without_choice_is_wrong(self):
        g = new_game()
        tap(g, 3, 5.0)
        g.tick(20.0)
        self.assertEqual(g.state, FOUT)
        self.assertIn(3, g.locked)

    def test_timeout_evaluates_current_choice(self):
        g = new_game()
        tap(g, 3, 5.0)
        pick_correct(g, 3, 18.5)             # laatste moment, nog niet vast
        g.tick(20.0)
        self.assertEqual(g.state, GOED)

    def test_quizmaster_reset_mid_question(self):
        g = new_game()
        tap(g, 0, 1.0)
        tap(g, 4, 3.0)
        self.assertEqual(g.state, VRAAG)
        self.assertIsNone(g.buzzer)
        self.assertIn(0, g.locked)

    def test_quizmaster_long_press_skips(self):
        g = new_game()
        hold(g, 4, 1.0)
        self.assertEqual(g.state, ONTHULD)

    def test_full_game_and_restart(self):
        g = new_game()
        t = 1.0
        for _ in range(Cfg.NUM_QUESTIONS):
            tap(g, 0, t)
            t = pick_correct(g, 0, t + 1)
            g.tick(t + 2.1)
            t += 5
            tap(g, 4, t)
            t += 1
        self.assertEqual(g.state, EINDE)
        self.assertEqual(g.scores[0], Cfg.NUM_QUESTIONS)
        tap(g, 4, t)
        self.assertEqual(g.state, INTRO)
        tap(g, 4, t + 1)                     # naar de keuze van het aantal vragen
        self.assertEqual(g.state, KEUZE)
        hold(g, 4, t + 2)                    # 2 s vasthouden = starten
        self.assertEqual(g.state, VRAAG)
        self.assertEqual(g.scores, [0, 0, 0, 0])

    def test_leds_show_first_presser(self):
        g = new_game()
        self.assertEqual(g.leds(1.0), [False] * 4)
        tap(g, 2, 1.0)
        self.assertEqual(g.leds(2.0), [False, False, True, False])

    def test_timer_ticks_each_second_and_faster_at_end(self):
        g = new_game()
        g.pop_sounds()
        seen = []
        t = 0.0
        while t < 20.0:
            t += 0.1
            g.tick(t)
            seen += g.pop_sounds()
        self.assertEqual(seen.count("tik"), 15)          # 20..6
        self.assertEqual(seen.count("tik_snel"), 5)      # 5..1
        self.assertEqual(seen[-1], "zoemer")


def play_round(g, player, t):
    """Laat `player` de huidige vraag goed beantwoorden en de quizmaster doorgaan."""
    tap(g, player, t)
    t = pick_correct(g, player, t + 1)
    g.tick(t + 2.1)
    t += 5
    tap(g, 4, t)
    return t + 1


class ScoreScreenTests(unittest.TestCase):
    def cfg(self, n, every, mx=50):
        class C(Cfg):
            NUM_QUESTIONS = n
            INTERIM_EVERY = every
            MAX_QUESTIONS = mx
        return C

    def test_interim_after_every_block_but_not_after_last(self):
        g = new_game(self.cfg(5, 2))
        t = 1.0
        states = []
        for _ in range(5):
            t = play_round(g, 0, t)
            states.append(g.state)
            if g.state == TUSSEN:
                tap(g, 4, t)
                t += 1
        self.assertEqual(states, [VRAAG, TUSSEN, VRAAG, TUSSEN, EINDE])

    def test_no_interim_when_last_question_is_multiple(self):
        g = new_game(self.cfg(4, 2))
        t = 1.0
        seen = []
        for _ in range(4):
            t = play_round(g, 0, t)
            seen.append(g.state)
            if g.state == TUSSEN:
                tap(g, 4, t)
                t += 1
        self.assertEqual(seen, [VRAAG, TUSSEN, VRAAG, EINDE])

    def test_interim_keeps_scores_and_continues(self):
        g = new_game(self.cfg(4, 2))
        t = play_round(g, 1, 1.0)
        t = play_round(g, 1, t)
        self.assertEqual(g.state, TUSSEN)
        self.assertEqual(g.scores, [0, 2, 0, 0])
        tap(g, 4, t)
        self.assertEqual((g.state, g.index), (VRAAG, 2))
        self.assertEqual(g.scores[1], 2)

    def test_max_50_questions(self):
        items = [{"categorie": "x", "vraag": "v%d?" % i, "antwoord": "a%d" % i}
                 for i in range(80)]
        class C(Cfg):
            NUM_QUESTIONS = 999
            MAX_QUESTIONS = 50
            INTERIM_EVERY = 10
        g = QuizGame(items, C, random.Random(0))
        g.start_game(0.0)
        self.assertEqual(len(g.round), 50)

    def test_ranking_winner_loser(self):
        g = new_game()
        g.scores = [3, 7, 7, 1]
        self.assertEqual([r[2] for r in g.ranking()], [1, 1, 3, 4])
        w, l, tie = g.winners_losers()
        self.assertEqual((w, l, tie), ([1, 2], [3], False))

    def test_all_equal_is_draw(self):
        g = new_game()
        g.scores = [2, 2, 2, 2]
        self.assertEqual(g.winners_losers(), ([], [], True))


class CountdownTests(unittest.TestCase):
    def make(self, every=True):
        class C(Cfg):
            START_DELAY_SECONDS = 3
            DELAY_EVERY_QUESTION = every
        g = QuizGame(ITEMS, C, random.Random(1))
        g.start_game(10.0)
        return g

    def test_question_hidden_for_3_seconds_then_timer_starts(self):
        g = self.make()
        self.assertEqual(g.state, AFTELLEN)
        g.tick(11.0)
        g.tick(12.9)
        self.assertEqual(g.state, AFTELLEN)
        g.tick(13.0)
        self.assertEqual(g.state, VRAAG)
        self.assertAlmostEqual(g.time_left(13.0), 20.0, places=1)   # timer start pas nu

    def test_buzzers_ignored_during_countdown(self):
        g = self.make()
        tap(g, 0, 11.0)
        self.assertIsNone(g.buzzer)
        g.tick(13.1)
        self.assertEqual(g.state, VRAAG)
        self.assertIsNone(g.buzzer)

    def test_countdown_sounds_three_beeps_then_start(self):
        g = self.make()
        seen = []
        t = 10.0
        while g.state == AFTELLEN:
            t += 0.1
            g.tick(t)
            seen += g.pop_sounds()
        self.assertEqual(seen, ["aftel", "aftel", "aftel", "start"])

    def test_countdown_before_every_next_question(self):
        g = self.make()
        g.tick(13.0)
        tap(g, 0, 14.0)
        pick_correct(g, 0, 15.0)
        g.tick(20.0)
        self.assertEqual(g.state, GOED)
        tap(g, 4, 21.0)                      # quizmaster: volgende vraag
        self.assertEqual(g.state, AFTELLEN)

    def test_only_first_question_when_configured(self):
        g = self.make(every=False)
        g.tick(13.0)
        tap(g, 0, 14.0)
        pick_correct(g, 0, 15.0)
        g.tick(20.0)
        tap(g, 4, 21.0)
        self.assertEqual(g.state, VRAAG)

    def test_retry_has_no_countdown(self):
        g = self.make()
        g.tick(13.0)
        tap(g, 0, 14.0)
        pick_wrong(g, 0, 15.0)
        g.tick(20.0)
        tap(g, 4, 21.0)
        self.assertEqual(g.state, VRAAG)


class ChoiceTests(unittest.TestCase):
    def setUp(self):
        self.items = [{"categorie": "c%d" % (i % 4), "vraag": "v%d?" % i, "antwoord": "a%d" % i}
                      for i in range(120)]

        class C(Cfg):
            QUESTION_CHOICES = [30, 50, 100, 150]
            DEFAULT_CHOICE = 1
            MAX_QUESTIONS = 150
            INTERIM_EVERY = 10
        self.C = C

    def start_choice(self, presses):
        g = QuizGame(self.items, self.C, random.Random(0))
        tap(g, 4, 1.0)                       # intro -> keuze
        self.assertEqual(g.state, KEUZE)
        t = 2.0
        for _ in range(presses):
            tap(g, 4, t)
            t += 0.5
        hold(g, 4, t)
        return g

    def test_default_is_50(self):
        g = self.start_choice(0)
        self.assertEqual((g.state, len(g.round)), (VRAAG, 50))

    def test_cycle_through_all_choices(self):
        seen = []
        for presses in range(4):
            g = self.start_choice(presses)
            seen.append(len(g.round))
        # 50 (standaard), 100, 120 van 150 (maar 120 beschikbaar), 30
        self.assertEqual(seen, [50, 100, 120, 30])

    def test_choice_wraps_and_short_press_does_not_start(self):
        g = QuizGame(self.items, self.C, random.Random(0))
        tap(g, 4, 1.0)
        tap(g, 4, 2.0)
        self.assertEqual((g.state, g.choice_idx), (KEUZE, 2))
        self.assertEqual(g.chosen_count(), 100)

    def test_choice_150_with_fewer_questions(self):
        g = QuizGame(self.items[:90], self.C, random.Random(0))
        tap(g, 4, 1.0)
        g.choice_idx = 3
        self.assertEqual(g.chosen_count(), 90)
        hold(g, 4, 2.0)
        self.assertEqual(len(g.round), 90)

    def test_interim_after_each_10_with_big_game(self):
        g = self.start_choice(0)
        t = 5.0
        for _ in range(10):
            t = play_round(g, 0, t)
        self.assertEqual(g.state, TUSSEN)


class CategoryTests(unittest.TestCase):
    def test_wrong_answers_come_from_same_category(self):
        items = []
        for c, names in {"Dieren": ["De kat", "De hond", "De koe", "De kip", "Het paard", "De geit"],
                         "Steden": ["Leiden", "Delft", "Zwolle", "Breda", "Gouda", "Tiel"]}.items():
            items += [{"categorie": c, "vraag": "%s %d?" % (c, i), "antwoord": a}
                      for i, a in enumerate(names)]
        for seed in range(40):
            for it in items:
                opts, ci = build_options(it, items, 4, random.Random(seed))
                cat_answers = {i["antwoord"] for i in items if i["categorie"] == it["categorie"]}
                self.assertTrue(set(opts) <= cat_answers, (it["antwoord"], opts))
                self.assertEqual(len(set(opts)), 4)

    def test_fallback_when_category_too_small(self):
        items = [{"categorie": "Klein", "vraag": "?", "antwoord": "Alfa"},
                 {"categorie": "Klein", "vraag": "?", "antwoord": "Beta"},
                 {"categorie": "Groot", "vraag": "?", "antwoord": "Gamma"},
                 {"categorie": "Groot", "vraag": "?", "antwoord": "Delta"},
                 {"categorie": "Groot", "vraag": "?", "antwoord": "Sigma"}]
        opts, ci = build_options(items[0], items, 4, random.Random(1))
        self.assertEqual(len(opts), 4)
        self.assertIn("Beta", opts)          # eerst uit de eigen categorie
        self.assertEqual(opts[ci], "Alfa")

    def test_numbers_stay_near_even_with_category_rule(self):
        items = [{"categorie": "A", "vraag": "?", "antwoord": "1945"},
                 {"categorie": "A", "vraag": "?", "antwoord": "Rome"}]
        opts, ci = build_options(items[0], items, 4, random.Random(1))
        self.assertTrue(all(abs(int(o) - 1945) <= 50 for o in opts), opts)


class OptionTests(unittest.TestCase):
    def test_text_options_unique(self):
        opts, ci = build_options(ITEMS[0], ITEMS, 4, random.Random(3))
        self.assertEqual(len(set(opts)), 4)
        self.assertEqual(opts[ci], "Parijs")

    def test_number_options_are_close(self):
        for seed in range(20):
            opts, ci = build_options(ITEMS[5], ITEMS, 4, random.Random(seed))  # 8
            nums = [int(o) for o in opts]
            self.assertEqual(len(set(nums)), 4)
            self.assertTrue(all(0 <= n <= 14 for n in nums), nums)

    def test_year_options_are_close(self):
        for seed in range(20):
            opts, ci = build_options(ITEMS[7], ITEMS, 4, random.Random(seed))  # 1945
            nums = [int(o) for o in opts]
            self.assertEqual(opts[ci], "1945")
            self.assertTrue(all(abs(n - 1945) <= 50 for n in nums), nums)

    def test_number_in_text_is_varied(self):
        opts, ci = build_options(ITEMS[8], ITEMS, 4, random.Random(2))     # 9 weken
        self.assertEqual(opts[ci], "9 weken")
        self.assertTrue(all(o.endswith(" weken") for o in opts), opts)
        self.assertEqual(len(set(opts)), 4)

    def test_variation_between_games(self):
        sets = set()
        for seed in range(30):
            opts, ci = build_options(ITEMS[0], ITEMS, 4, random.Random(seed))
            sets.add(frozenset(opts))
        self.assertGreater(len(sets), 3)

    def test_custom_options_used(self):
        it = {"categorie": "x", "vraag": "?", "antwoord": "B", "opties": ["A", "C", "D"]}
        opts, ci = build_options(it, ITEMS, 4, random.Random(0))
        self.assertEqual(sorted(opts), ["A", "B", "C", "D"])
        self.assertEqual(opts[ci], "B")


if __name__ == "__main__":
    unittest.main(verbosity=1)
