"""Instellingen voor de Raspberry Pi pubquiz.

Alle pinnummers hieronder zijn BCM/GPIO-nummers (NIET de fysieke pinnummers).
De fysieke pin staat er als commentaar bij.
"""

# --- GPIO ---------------------------------------------------------------
# Spelers 1 t/m 4, in volgorde.
BUTTON_PINS = [17, 22, 24, 5]    # fysieke pinnen 11, 15, 18, 29
LED_PINS    = [27, 23, 25, 6]    # fysieke pinnen 13, 16, 22, 31
QUIZMASTER_PIN = 13              # fysieke pin 33

# Knoppen schakelen naar GND (interne pull-up aan). Zet op False als je
# knoppen naar 3,3 V schakelen met een externe pull-down.
PULL_UP = True

# --- Spel ---------------------------------------------------------------
PLAYER_NAMES = ["Rood", "Groen", "Blauw", "Geel"]
PLAYER_COLORS = [(220, 53, 69), (40, 167, 69), (52, 120, 246), (245, 190, 25)]

TIMER_SECONDS = 20       # tijd per vraag (ook na een retry opnieuw 20 s)
CONFIRM_SECONDS = 2.0    # zo lang niet meer drukken = gekozen antwoord staat vast
HOLD_SECONDS = 2.0       # quizmaster: zo lang vasthouden tijdens een vraag = overslaan
QUESTION_CHOICES = [30, 50, 100, 150]   # keuze voor de quizmaster aan het begin
DEFAULT_CHOICE = 1       # welke optie eerst is gemarkeerd (0 = eerste, 1 = tweede, ...)
NUM_QUESTIONS = 50       # alleen gebruikt als er geen keuze gemaakt wordt (tests)
MAX_QUESTIONS = 150      # harde bovengrens
INTERIM_EVERY = 10       # tussenstand na elke zoveel vragen
NUM_OPTIONS = 4          # antwoordkeuzes per vraag (A, B, C, D)
START_DELAY_SECONDS = 3  # wachttijd (met aftellen) voordat een vraag getoond wordt; 0 = uit
DELAY_EVERY_QUESTION = True   # False = alleen voor de eerste vraag van het spel
POINTS_CORRECT = 1
ELIMINATE_WRONG = True   # fout gekozen optie vervalt voor de volgende spelers
CATEGORIES = []          # leeg = alle categorieen, bijv. ["Dieren", "Sport"]

# --- Scherm -------------------------------------------------------------
FULLSCREEN = True
WINDOW_SIZE = (1280, 720)    # alleen gebruikt met --window
FPS = 30

# --- Geluid (via HDMI of de 3,5 mm-aansluiting) ---------------------------
SOUND = True
SOUND_VOLUME = 0.6       # 0.0 - 1.0
