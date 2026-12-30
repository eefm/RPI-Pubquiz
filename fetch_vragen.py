#!/usr/bin/env python3
"""Haalt de gratis quizvragen van https://deonlinepubquiz.nl/gratis-quizvragen/
op en schrijft ze naar vragen.json (naast dit script).

Gebruik:  python3 fetch_vragen.py            (alle categorieen)
          python3 fetch_vragen.py --debug    (toont per categorie de eerste vragen)

De vragen blijven eigendom van De Online Pubquiz; gebruik ze voor eigen,
privegebruik en wees vriendelijk voor de site (er zit 1 seconde wachttijd
tussen de verzoeken).
"""
import argparse
import json
import os
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

BASE = "https://deonlinepubquiz.nl/"
CATEGORIES = {
    "Landen & Geografie": "landen-geografie-quizvragen/",
    "Disney": "disney-quizvragen/",
    "Geschiedenis": "geschiedenis-quizvragen/",
    "Sport": "sport-quizvragen/",
    "Dieren": "dieren-quizvragen/",
    "Muziek": "muziek-quizvragen/",
    "Harry Potter": "harry-potter-quizvragen/",
    "Algemene kennis": "algemene-kennis/",
    "Film & TV": "film-en-tv-trivia/",
}
HEADERS = {"User-Agent": "Mozilla/5.0 (Raspberry Pi pubquiz; privegebruik)"}
STOP = ("Reactie verzenden", "Reactie annuleren", "Het e-mailadres", "Reacties")
NUM = re.compile(r"^\s*(\d{1,2})\.\s+")


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


def find_answers_heading(soup):
    for tag in soup.find_all(re.compile(r"^h[1-6]$")):
        if tag.get_text(strip=True).lower().startswith("antwoorden"):
            return tag
    return None


def parse_elements(head):
    """Methode 1: de antwoorden staan als vet/cursief: vraag, antwoord, vraag, ..."""
    blocks = []
    for el in head.find_all_next(["strong", "b", "em"]):
        if el.find_parent(["strong", "b", "em"]):
            continue                              # alleen de buitenste
        t = clean(el.get_text(" "))
        if t:
            blocks.append(t)
    out, q, a = [], None, []
    for t in blocks:
        if NUM.match(t):
            if q and a:
                out.append((q, clean(" ".join(a))))
            q, a = NUM.sub("", t), []
        elif q is not None:
            a.append(t)
    if q and a:
        out.append((q, clean(" ".join(a))))
    return out


def parse_text(head):
    """Methode 2 (terugval): platte tekst na 'Antwoorden', opgesplitst op 1. 2. 3. ..."""
    parts = []
    for s in head.find_all_next(string=True):
        if s.parent.name in ("script", "style", "noscript"):
            continue
        parts.append(str(s))
    text = clean(" ".join(parts))
    for stop in STOP:
        i = text.find(stop)
        if i != -1:
            text = text[:i]
    out, pos, n = [], 0, 1
    marks = []
    while True:
        m = re.compile(r"(?<!\d)%d\.\s" % n).search(text, pos)
        if not m:
            break
        marks.append((m.start(), m.end()))
        pos, n = m.end(), n + 1
    for i, (s, e) in enumerate(marks):
        chunk = text[e: marks[i + 1][0] if i + 1 < len(marks) else len(text)].strip()
        k = chunk.find("?")
        if k != -1 and chunk[k + 1:].strip():
            out.append((clean(chunk[: k + 1]), clean(chunk[k + 1:])))
    return out


def parse_page(html):
    soup = BeautifulSoup(html, "html.parser")
    head = find_answers_heading(soup)
    if head is None:
        return []
    pairs = parse_elements(head)
    if len(pairs) < 3:
        pairs = parse_text(head)
    return [(q, a) for q, a in pairs if q and a and len(a) < 120]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  "vragen.json"))
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()

    items, seen = [], set()
    for cat, path in CATEGORIES.items():
        url = BASE + path
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            pairs = parse_page(r.text)
        except Exception as e:
            print("  [!] %-20s mislukt: %s" % (cat, e))
            continue
        n = 0
        for q, a in pairs:
            key = (cat, q.lower())
            if key in seen:
                continue
            seen.add(key)
            items.append({"categorie": cat, "vraag": q, "antwoord": a})
            n += 1
        print("  %-20s %3d vragen%s" % (cat, n, "" if n else "   <-- niets gevonden, paginaopbouw gewijzigd?"))
        if args.debug:
            for q, a in pairs[:3]:
                print("      V: %s\n      A: %s" % (q, a))
        time.sleep(1)

    if not items:
        sys.exit("Geen vragen opgehaald: bestaande vragen.json blijft ongemoeid.")
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
    print("Totaal %d vragen opgeslagen in %s" % (len(items), args.out))


if __name__ == "__main__":
    main()
