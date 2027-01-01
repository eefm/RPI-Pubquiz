# Raspberry Pi Pubquiz

Quiz voor 4 spelers + quizmaster, met knoppen en LED's op de GPIO-pinnen en de vragen op een HDMI-scherm.
Getest op logica-niveau (zie `test_logic.py`); bedoeld voor Raspberry Pi 3 B (werkt ook op Zero en 2, zie onderaan).

## Wat je nodig hebt

| Onderdeel | Aantal | Opmerking |
|---|---|---|
| Raspberry Pi 3 B + voeding 5 V / 2,5 A + microSD | 1 | Raspberry Pi OS **met bureaublad** (Bookworm of Bullseye) |
| HDMI-scherm + kabel | 1 | |
| Drukknoppen (normally open) | 5 | 4 spelers + 1 quizmaster |
| LED (3 of 5 mm, of de LED in de arcadeknop) | 4 | een per spelersknop |
| Weerstand 330 ohm (220-470 ok) | 4 | in serie met elke LED |
| Draad / breadboard / dupont-kabels | | |

## Bedrading

Zie ook `bedrading.svg`. Alle nummers zijn **BCM (GPIO)**-nummers, met tussen haakjes de **fysieke pin** op de 40-pins header.

| Functie | GPIO | Fysieke pin |
|---|---|---|
| Speler 1 knop (Rood) | GPIO17 | 11 |
| Speler 1 LED | GPIO27 | 13 |
| Speler 2 knop (Groen) | GPIO22 | 15 |
| Speler 2 LED | GPIO23 | 16 |
| Speler 3 knop (Blauw) | GPIO24 | 18 |
| Speler 3 LED | GPIO25 | 22 |
| Speler 4 knop (Geel) | GPIO5 | 29 |
| Speler 4 LED | GPIO6 | 31 |
| Quizmaster knop | GPIO13 | 33 |
| GND (gezamenlijk) | - | 6, 9, 14, 20, 25, 30, 34 of 39 |

```
Knop:   GPIO-pin ----[ knop ]---- GND          (interne pull-up, geen weerstand nodig)

LED:    GPIO-pin ----[330 ohm]----[LED +  > -]---- GND
                                   (lange poot = +, aan de weerstandskant)
```

Tips:
- Maak 1 gezamenlijke GND-rail (breadboard of een doorgelust draadje) en verbind die met een GND-pin. Alle knoppen en alle LED-kathodes (-) gaan daarheen.
- De knoppen hoeven niet op polariteit; de LED wel.
- **Arcadeknoppen met ingebouwde LED** zijn vaak 12 V-types. Die mag je **niet** rechtstreeks op een GPIO zetten. Koop dan de 3,3 V/5 V-uitvoering, of schakel de LED met een transistor (BC547/2N2222: GPIO via 1 kohm naar de basis, emitter naar GND, LED + weerstand tussen de voeding van de LED en de collector).
- Een GPIO mag maximaal ca. 16 mA leveren; met 330 ohm op 3,3 V loopt er ca. 4 mA door een rode LED, dat is veilig.

## Installatie

1. Zet Raspberry Pi OS (met bureaublad) op de SD-kaart, start de Pi, maak internetverbinding.
2. Kopieer de map `pubquiz` naar de Pi (bijv. naar `/home/pi/pubquiz`).
3. Open een terminal in die map en draai:
   ```bash
   bash install.sh
   ```
   Dit installeert pygame/gpiozero, haalt de vragen op van deonlinepubquiz.nl (naar `vragen.json`), zet de schermbeveiliging uit en zet de quiz in de autostart.
4. Test met `python3 pubquiz.py`. Bij het starten lopen de 4 LED's even na elkaar aan: zo zie je meteen of de bedrading klopt.
5. `sudo reboot`: de quiz start voortaan vanzelf.

Zonder internet op de Pi (bijv. Pi Zero zonder wifi): draai `python3 fetch_vragen.py` op een pc en kopieer `vragen.json` naar de map. Zonder `vragen.json` gebruikt het programma `vragen_voorbeeld.json` (14 eigen voorbeeldvragen).

### Testen zonder knoppen (op een pc)

```bash
python3 pubquiz.py --window --keyboard
```
Toetsen **1-4** = spelers, **spatie/enter** = quizmaster, **Esc** = stoppen.

## Zo werkt het spel

Elke vraag begint met een **aftelling van 3 seconden** ("Maak je klaar!", 3-2-1 met drie pieptonen): de vraag is dan nog verborgen en de knoppen doen niets, zodat niemand kan voorschieten. Daarna verschijnen de vraag en de antwoorden A-D en gaat een timer van **20 seconden** lopen. De aftelling komt na de startknop van de quizmaster en na elke "volgende vraag", niet bij een retry (de vraag staat dan al in beeld). Tijd en gedrag aanpassen kan met `START_DELAY_SECONDS` (0 = uit) en `DELAY_EVERY_QUESTION` (False = alleen voor de eerste vraag) in `config.py`.

1. **Eerste drukker**: wie als eerste op zijn knop drukt mag antwoorden. Zijn LED gaat branden, de rand van het scherm krijgt zijn kleur, de andere knoppen doen niets meer. Er is dan nog niets gekozen.
2. **Kiezen met korte drukken**: elke korte druk op dezelfde knop kiest het volgende antwoord (eerste druk = A, dan B, C, D, weer A, ...). Je hoeft niets vast te houden.
3. **Keuze staat vast** zodra je **2 seconden niet meer drukt** (balk "Keuze wordt vastgezet..."). Wil je toch een ander antwoord, druk dan binnen die 2 seconden nog een keer.
4. **Goed**: +1 punt, LED knippert. De quizmaster drukt op zijn knop voor de volgende vraag.
5. **Fout of tijd om**: is de timer om terwijl je al een antwoord markeerde, dan telt die markering. Heb je nog niets gekozen, dan ben je te laat. In beide gevallen ben je af voor deze vraag en gaat je LED uit. De quizmaster drukt op zijn knop = **retry**: de timer start opnieuw op 20 s en **alleen de andere spelers** mogen antwoorden (hun LED's knipperen langzaam). Een fout gekozen antwoord vervalt voor de rest. Het goede antwoord blijft verborgen tot de vraag klaar is.
6. Niemand meer over, of niemand drukt binnen 20 s: het goede antwoord verschijnt, de quizmaster drukt voor de volgende vraag.
7. **Aantal vragen**: aan het begin kiest de quizmaster 30, 50, 100 of 150 vragen (kort drukken = volgende keuze, 2 seconden vasthouden = starten; standaard staat 50 gemarkeerd). Zijn er minder vragen beschikbaar dan gekozen, dan speel je alle beschikbare vragen; het scherm meldt dat. Na elke **10 vragen** verschijnt een **tussenstand** met de ranglijst; de quizmaster drukt op zijn knop om verder te gaan. Na de laatste vraag volgt geen tussenstand maar direct de eindstand.
8. De **eindstand** toont de ranglijst met de **winnaar** en de **verliezer**. Bij gelijke hoogste of laagste scores worden meerdere namen getoond ("Winnaars: Rood en Blauw"); hebben alle spelers evenveel punten, dan staat er "Gelijkspel". Quizmaster-knop = nieuw spel.

### Geluid

- Tijdens de 20 seconden klinkt elke seconde een tik; de laatste 5 seconden zijn de tikken hoger en sneller.
- Is de tijd om, dan klinkt een **zoemer**.
- Verder: een piep als iemand buzzt, een klikje bij elke keuze, een vrolijk toontje bij goed en een lage toon bij fout.
- De tonen worden in code gemaakt (geen bestanden). Het geluid komt via HDMI (monitor/tv met speakers) of de 3,5 mm-uitgang; kies de uitgang met `sudo raspi-config` > System Options > Audio. Volume en aan/uit: `SOUND_VOLUME` en `SOUND` in `config.py`.

### De quizmaster-knop

| Situatie | Korte druk | 2 s vasthouden |
|---|---|---|
| Startscherm | Naar de keuze van het aantal vragen | - |
| Keuze aantal vragen | Volgende keuze (30, 50, 100, 150) | Spel starten |
| Speler heeft gebuzzerd, keuze staat nog niet vast | Reset: speler is af, anderen mogen (bijv. bij een verkeerd antwoord dat hardop gezegd wordt) | Vraag overslaan |
| Net een fout antwoord | Retry voor de anderen | - |
| Goed antwoord / antwoord getoond | Volgende vraag (of de tussenstand na elke 10 vragen) | - |
| Tussenstand | Verder met de volgende vraag | - |
| Eindstand | Terug naar start | - |

## Instellingen (`config.py`)

Pinnen, spelersnamen en -kleuren, tijd per vraag (`TIMER_SECONDS`), wachttijd voor het vastzetten van een keuze (`CONFIRM_SECONDS`), vasthoudtijd van de quizmaster om over te slaan (`HOLD_SECONDS`), geluid (`SOUND`, `SOUND_VOLUME`), wachttijd voor de vraag (`START_DELAY_SECONDS`), keuzes voor het aantal vragen (`QUESTION_CHOICES`, standaard `DEFAULT_CHOICE`, maximaal `MAX_QUESTIONS` = 150), tussenstand-interval (`INTERIM_EVERY` = 10), punten, categorieen (`CATEGORIES = ["Dieren", "Sport"]`) en `ELIMINATE_WRONG`.

Let op: met 4 antwoorden en 4 spelers blijft voor de vierde speler na 3 fouten nog maar 1 optie over (de goede). Zet `ELIMINATE_WRONG = False` als je dat niet wilt.

## Hoe komen de antwoordkeuzes tot stand?

De vragen op de site zijn **open vragen met 1 antwoord**. Het programma maakt er meerkeuzevragen van met foute opties die op het juiste antwoord lijken:

- **Getal of jaartal**: getallen in de buurt, met wisselende afstand (8 -> 6, 9, 11; 1945 -> 1942, 1948, 1935).
- **Tekst met een getal** (bijv. "9 weken"): alleen het getal verandert ("7 weken", "12 weken").
- **Overige antwoorden**: kandidaten uit de **andere vragen van dezelfde categorie**, gerangschikt op gelijkenis in vorm (zelfde beginwoord als "De"/"Een"/"In"), aantal woorden, lengte en beginletters. Heeft een categorie te weinig antwoorden, dan wordt pas aangevuld uit andere categorieen. Uit de meest gelijkende kandidaten wordt willekeurig gekozen, en een fout antwoord dat al vaak gebruikt is, wordt minder snel nog eens gekozen. Elk spel krijgt dus andere opties.

Het blijft automatisch werk: soms is een foute optie toevallig ook (deels) juist. Wil je volledige controle, zet bij een vraag in `vragen.json` zelf een lijst `"opties": [...]` die het goede antwoord bevat.

## Hoeveel vragen zijn er?

De gratis pagina's van De Online Pubquiz bevatten samen **9 categorieen met elk 10 vragen, dus circa 90 vragen**. Daarmee kun je 30 of 50 vragen spelen, maar bij de keuze 100 of 150 krijg je alle ~90 beschikbare vragen. Wil je echt 100 of 150 verschillende vragen, voeg dan eigen vragen toe aan `vragen.json` (zelfde opbouw: `categorie`, `vraag`, `antwoord`). Ze worden op dezelfde manier meerkeuze gemaakt; zet per categorie minstens 6 vragen, zodat de foute antwoorden uit dezelfde categorie komen.

## Probleemoplossing

- **Geen geluid**: kies de audio-uitgang in `raspi-config` (HDMI of 3,5 mm) en controleer `SOUND = True`; start je het programma in een terminal, dan staat er een melding "[audio] ..." als het geluid niet start.
- **Geen LED/knop reageert**: controleer GND en de BCM-nummers in `config.py`; draai `python3 pubquiz.py --window` en kijk of er een melding "GPIO niet beschikbaar" verschijnt.
- **`fetch_vragen.py` vindt 0 vragen**: de site is dan anders opgebouwd; draai `python3 fetch_vragen.py --debug`.
- **Zwarte randen / beeld past niet**: zet in `raspi-config` (Display) overscan uit of pas de resolutie aan.
- **Stoppen**: sluit een toetsenbord aan en druk Esc, of `sudo reboot` via SSH.

## Pi Zero en Pi 2

Dezelfde code werkt; het scherm draait op 30 fps (`FPS` in `config.py` is te verlagen). Op een Pi Zero (v1) kan Raspberry Pi OS met bureaublad traag zijn: gebruik dan eventueel `FPS = 20`.

## Bestanden

`pubquiz.py` (scherm + hoofdlus) - `quizlogic.py` (spelregels) - `hardware.py` (GPIO) - `audio.py` (tonen en zoemer) - `config.py` - `fetch_vragen.py` (vragen ophalen) - `install.sh` - `test_logic.py` - `vragen_voorbeeld.json` - `bedrading.svg`
