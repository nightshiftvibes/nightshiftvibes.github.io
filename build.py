#!/usr/bin/env python3
"""Builds the nightshiftvibes site into _site/ (Python standard library only).

Run locally:   python3 build.py
In CI:         python3 build.py --dates --publish
--dates fetches the date of the last commit of each app repository from the GitHub API
at build time and writes it into the pages. Visitors' browsers never contact GitHub.
--publish stops the build while placeholders like <Anschrift> or [LATER: ...] are left in the pages.
Private data always stops the build: see check_private().
"""
import hashlib
import html
import json
import re
import shutil
import sys
import urllib.request
from datetime import date
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "_site"
ORIGIN = "Made at night in Hamburg, shared with the world."
CONTACT = "contact@nightshiftvibes.de"
GH = "https://github.com/nightshiftvibes"
# Date of the privacy texts in legal/apps/. Change it with every change to them.
PRIVACY_DATE = "2026-12-25"

# Set "public" to True once the app repository is public; until then no links to it are shown.
# "store" is the address in the App Store; without it the page says "Coming soon".
APPS = [
    {"slug": "ebbwatt", "name": "Ebbwatt", "public": False,
     "en": "Trip log for plug-in hybrids: fuel, electric share and cost per trip.",
     "de": "Fahrtenprotokoll für Plug-in-Hybride: Sprit, Stromanteil und Kosten pro Fahrt.",
     "en_long": "Ebbwatt connects to your plug-in hybrid through a Bluetooth OBD adapter. For each trip, see how much fuel you used, how far you drove on electricity and what the trip cost.",
     "de_long": "Ebbwatt liest deinen Plug-in-Hybrid über einen Bluetooth-OBD-Adapter aus. Für jede Fahrt siehst du, wie viel Sprit du verbraucht hast, wie weit du elektrisch gefahren bist und was die Fahrt gekostet hat.",
     "en_privacy": "Trips and locations stay on your iPhone. Exports go only where you send them. Map views come from Apple Maps.",
     "de_privacy": "Fahrten und Orte bleiben auf deinem iPhone. Exporte gehen nur dorthin, wo du sie hinschickst. Die Kartenansichten kommen von Apple Karten.",
     # Pictures of the running app in shots/<slug>/<language>-<name>.jpg, without device and status bar, 640 x 1308.
     "shots": [("1-drive", "Drive screen: average fuel use, distance, share with the engine off and cost so far",
                "Fahransicht: Durchschnittsverbrauch, Strecke, Anteil ohne Motor und bisherige Kosten"),
               ("2-trip", "A single trip: battery level over time, distance and powertrain",
                "Eine einzelne Fahrt: Akkustand im Verlauf, Strecke und Antrieb"),
               ("3-month", "A month: trips, driving time, energy, cost and distance per day",
                "Ein Monat: Fahrten, Fahrzeit, Energie, Kosten und Strecke pro Tag")],
     "en_care": "Please do not send locations, vehicle identification numbers (VIN), exported files or other personal data unless I ask for them.",
     "de_care": "Bitte schick keine Standorte, Fahrgestellnummern, exportierten Dateien oder andere persönliche Daten mit, solange ich nicht danach frage."},
    {"slug": "luxbrake", "name": "Luxbrake", "public": True,
     "store": "https://apps.apple.com/app/id6850844095",
     "en": "Find the right ND filter and exposure settings for your drone videos.",
     "de": "Finde den passenden ND-Filter und die Belichtung für deine Drohnenvideos.",
     "en_long": "Measure the light with your iPhone camera and choose your drone. Luxbrake tells you which ND filter to put on and which settings to use.",
     "de_long": "Miss das Licht mit der Kamera deines iPhones und wähle deine Drohne. Luxbrake sagt dir, welchen ND-Filter du aufsetzt und welche Einstellungen passen.",
     "en_privacy": "The camera is used only to measure the light, no images are saved. Filters, profiles and settings stay on your iPhone unless you back them up or share them yourself.",
     "de_privacy": "Die Kamera dient nur zum Messen des Lichts, es werden keine Bilder gespeichert. Filter, Profile und Einstellungen bleiben auf deinem iPhone, außer du sicherst oder teilst sie selbst.",
     "shots": [("1-meter", "Light meter: point the iPhone at the scene and see filter, shutter speed and ISO",
                "Lichtmesser: iPhone auf die Szene halten und Filter, Verschlusszeit und ISO ablesen"),
               ("2-compromise", "If the ideal filter is missing, the app picks the best one you own and says what that means for the video",
                "Fehlt der ideale Filter, wählt die App den besten vorhandenen und sagt, was das für das Video heißt"),
               ("3-drone", "Or enter the values from the flight app",
                "Oder die Werte aus der Flug-App eintragen")]},
    {"slug": "schwungwerk", "name": "Schwungwerk", "public": False,
     "en": "Golf on iPhone and Apple Watch: distances, shot tracking and round analysis.",
     "de": "Golf auf iPhone und Apple Watch: Entfernungen, Schläge erfassen und Runden auswerten.",
     "en_long": "Play golf with your iPhone and Apple Watch. Use OpenStreetMap course maps offline, measure distances, log shots and mark the flag. Afterwards you see where you gain or lose strokes.",
     "de_long": "Spiel Golf mit iPhone und Apple Watch. Nutze Platzkarten von OpenStreetMap offline, miss Entfernungen, erfasse Schläge und markiere die Fahne. Danach siehst du, wo du Schläge gewinnst oder verlierst.",
     "en_privacy": "Your rounds stay on your iPhone and Apple Watch.",
     "de_privacy": "Deine Runden bleiben auf deinem iPhone und deiner Apple Watch."},
]

T = {
    "en": {"lang": "English", "other": "de", "other_label": "Deutsch", "prefix": "",
           "tagline": "Small, honest apps for iPhone and Apple Watch.",
           "intro": "I build these apps at night for myself and share them for free as open source.",
           "promise_h": "My promise for every app",
           "promise": ["Your data stays on your device unless you choose to send it somewhere.",
                       "No account, no tracking, no ads.",
                       "No Google, no Meta, no data brokers.",
                       "Every line of code is open and honest."],
           "when": "The source code of each app becomes public when the app is released.",
           "apps_h": "Apps", "teaser_h": "More to come", "teaser": "The next app is still on the night shift.",
           "soon": "Coming soon", "in_store": "On the App Store", "download": "Download on the App Store", "updated": "Last code change",
           "about_h": "What it does", "shots": "Pictures of the app", "larger": "Larger", "close": "Close", "privacy_h": "Privacy", "support_h": "Support",
           "support": "Questions, bugs or ideas? Write to me:",
           "care": "Please do not send locations, exported files or other personal data unless I ask for them.",
           "public": "You can also open a public issue. Please leave out personal details there.",
           "code": "Source code", "issues": "GitHub Issues", "as_of": "Last updated",
           "more": "Who is responsible, Apple’s role, email and your rights:", "policy": "Privacy policy",
           "privacy": "Privacy", "later": "The source code will be linked here when the app is released.",
           "legal_note": "The German version is binding.",
           "licence": "Code under Apache 2.0. App names and icons © nightshiftvibes.de, all rights reserved."},
    "de": {"lang": "Deutsch", "other": "en", "other_label": "English", "prefix": "de/",
           "tagline": "Kleine, ehrliche Apps für iPhone und Apple Watch.",
           "intro": "Ich entwickle diese Apps nachts für mich und teile sie kostenlos als Open Source.",
           "promise_h": "Mein Versprechen für jede App",
           "promise": ["Deine Daten bleiben auf deinem Gerät, außer du schickst sie selbst woanders hin.",
                       "Kein Konto, kein Tracking, keine Werbung.",
                       "Kein Google, kein Meta, keine Datenhändler.",
                       "Jede Zeile Code ist offen und ehrlich."],
           "when": "Der Quellcode jeder App wird öffentlich, wenn sie erscheint.",
           "apps_h": "Apps", "teaser_h": "Demnächst mehr", "teaser": "Die nächste App ist noch in der Nachtschicht.",
           "soon": "Bald verfügbar", "in_store": "Im App Store", "download": "Laden im App Store", "updated": "Letzte Codeänderung",
           "about_h": "Was die App macht", "shots": "Bilder der App", "larger": "Größer", "close": "Schließen", "privacy_h": "Datenschutz", "support_h": "Support",
           "support": "Fragen, Fehler oder Ideen? Schreib mir:",
           "care": "Bitte schick keine Standorte, exportierten Dateien oder andere persönliche Daten mit, solange ich nicht danach frage.",
           "public": "Du kannst auch ein öffentliches Issue eröffnen. Bitte lass dort persönliche Daten weg.",
           "code": "Quellcode", "issues": "GitHub Issues", "as_of": "Stand",
           "more": "Verantwortlicher, Rolle von Apple, E-Mail und deine Rechte:", "policy": "Datenschutzerklärung",
           "privacy": "Datenschutz", "later": "Der Quellcode ist hier verlinkt, sobald die App erscheint.",
           "legal_note": "",
           "licence": "Code unter Apache 2.0. App-Namen und Icons © nightshiftvibes.de, alle Rechte vorbehalten."},
}

# Pages that exist in both languages: (en path, de path)
PAIRS = {"index": ("index.html", "de/index.html"),
         "privacy": ("privacy.html", "de/datenschutz.html")}
for a in APPS:
    PAIRS[a["slug"]] = (f"apps/{a['slug']}.html", f"de/apps/{a['slug']}.html")

e = html.escape


def rel(from_path, to_path):
    depth = from_path.count("/")
    return "../" * depth + to_path


def page(lang, key, title, body, head=""):
    """head: icon and name of an app; the page then keeps its header in view while scrolling."""
    t = T[lang]
    here = PAIRS[key][0 if lang == "en" else 1]
    there = PAIRS[key][1 if lang == "en" else 0]
    home = PAIRS["index"][0 if lang == "en" else 1]
    nav = (f'<a href="{GH}">GitHub</a>'
           f'<a href="{rel(here, there)}" hreflang="{t["other"]}" lang="{t["other"]}">{t["other_label"]}</a>')
    # The privacy page names the person responsible, so search engines should leave it out.
    robots = '<meta name="robots" content="noindex, noarchive">\n' if key == "privacy" else ""
    return f"""<!DOCTYPE html>
<html lang="{lang}"{' class="app-page"' if head else ''}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
{robots}<meta name="description" content="{e(t['tagline'])}">
<link rel="stylesheet" href="{rel(here, 'style.css')}?v={STYLE_VERSION}">
<link rel="icon" href="{rel(here, 'icons/nightshift.svg')}">
<link rel="alternate" hreflang="{t['other']}" href="{rel(here, there)}">
</head>
<body><div class="wrap">
<header><a class="brand" href="{rel(here, home)}"><img src="{rel(here, 'icons/nightshift.svg')}" width="32" height="32" alt="">nightshiftvibes</a><nav>{nav}</nav>{head}</header>
<main>{body}</main>
<footer>
<a href="{rel(here, PAIRS['privacy'][0 if lang == 'en' else 1])}">{t['privacy']}</a>
<a href="mailto:{CONTACT}">{CONTACT}</a>
<a href="{GH}">GitHub</a>
<div>{e(t['licence'])}</div>
<div class="origin" lang="en">{ORIGIN}</div>
</footer>
</div></body></html>
"""


# Browsers keep style.css for a while. A new address after each change makes them load it again.
STYLE_VERSION = hashlib.sha256((ROOT / "style.css").read_bytes()).hexdigest()[:8]


def last_commit(repo):
    url = f"https://api.github.com/repos/nightshiftvibes/{repo}/commits?per_page=1"
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            stamp = json.load(response)[0]["commit"]["committer"]["date"]
            return date.fromisoformat(stamp[:10]).isoformat()
    except Exception as error:
        print(f"Date unavailable for {repo}: {error}", file=sys.stderr)
        return None


def metadata(t, stamp, app, badge=None):
    """badge: path of Apple's badge. It is a link, so tiles, which are links themselves, get a text instead."""
    change = (f'<span>{t["updated"]}: <time datetime="{stamp}">{stamp}</time></span>'
              if stamp else "")
    if app.get("store") and badge:
        # Apple's rules: unchanged artwork, at least 40 px high on screens.
        state = (f'<a class="store" href="{app["store"]}">'
                 f'<img src="{badge}" width="120" height="40" alt="{t["download"]}"></a>')
    else:
        state = f'<span class="badge">{t["in_store"] if app.get("store") else t["soon"]}</span>'
    return f'<div class="meta">{state}{change}</div>'


class LinkCheck(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if not value:
                continue
            if tag == "a" and name == "href" and value.startswith(("https://", "mailto:")):
                continue
            if re.search(r"(?:https?:)?//", value, re.I):
                raise ValueError(f"{self.path}: external resource {value}")
            if name in ("href", "src"):
                url = urlsplit(value)
                target = (self.path.parent / unquote(url.path)).resolve()
                if target.is_dir():
                    target /= "index.html"
                if url.scheme or not target.is_relative_to(OUT.resolve()) or not target.is_file():
                    raise ValueError(f"{self.path}: invalid link {value}")


def check_site():
    for path in OUT.rglob("*.html"):
        checker = LinkCheck(path)
        checker.feed(path.read_text(encoding="utf-8"))
        checker.close()
    # The stylesheet is self-contained, including all gradients.
    css = (OUT / "style.css").read_text(encoding="utf-8")
    if re.search(r"@import|url\s*\(|//", css, re.I):
        raise ValueError("Unexpected resource in style.css")


def check_private():
    """Stops on private data. Messages name the file only, never the data itself.

    private-terms.txt (git-ignored, one term per line) lists names or streets that must
    never appear. It exists only on the maintainer's machine, so run the build before pushing.
    """
    for path in OUT.rglob("*.html"):
        text = html.unescape(path.read_text(encoding="utf-8"))
        if re.search(r"\b\d{5}\b", text):
            raise ValueError(f"{path.relative_to(OUT)}: looks like a postal code")
        if set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text)) - {CONTACT}:
            raise ValueError(f"{path.relative_to(OUT)}: unexpected e-mail address")
    terms_file = ROOT / "private-terms.txt"
    if not terms_file.exists():
        print("Note: no private-terms.txt, names were not checked", file=sys.stderr)
        return
    terms = [t.strip().lower() for t in terms_file.read_text(encoding="utf-8").splitlines() if t.strip()]
    for path in ROOT.rglob("*"):
        if path.is_file() and ".git" not in path.relative_to(ROOT).parts and path != terms_file:
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            if any(term in text for term in terms):
                raise ValueError(f"{path.relative_to(ROOT)}: contains a private term")


def check_placeholders(publish):
    found = [str(p.relative_to(OUT)) for p in sorted(OUT.rglob("*.html"))
             if re.search(r"&lt;[^&]*&gt;|\[(?:LATER|USER)\b", p.read_text(encoding="utf-8"))]
    if found and publish:
        raise ValueError("Placeholders left, not publishing: " + ", ".join(found))
    if found:
        print("Draft, placeholders left in: " + ", ".join(found), file=sys.stderr)


def build(with_dates, publish=False):
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "de/apps").mkdir(parents=True)
    (OUT / "apps").mkdir()
    shutil.copy(ROOT / "style.css", OUT)
    shutil.copytree(ROOT / "icons", OUT / "icons")
    shutil.copytree(ROOT / "shots", OUT / "shots")
    (OUT / ".nojekyll").write_text("")
    dates = {a["slug"]: (last_commit(a["slug"]) if with_dates and a["public"] else None) for a in APPS}

    for lang in ("en", "de"):
        t = T[lang]
        i = 0 if lang == "en" else 1
        here = PAIRS["index"][i]
        tiles = ""
        for a in APPS:
            tiles += (f'<a class="app" href="{rel(here, PAIRS[a["slug"]][i])}">'
                      f'<img src="{rel(here, "icons/" + a["slug"] + ".svg")}" alt="">'
                      f'<h3>{a["name"]}</h3><p>{e(a[lang])}</p>{metadata(t, dates[a["slug"]], a)}</a>')
        # A covered card for an unannounced app. It is not a link and names nothing.
        tiles += ('<div class="teaser"><div class="covered" aria-hidden="true"><i></i><b></b><b></b></div>'
                  f'<h3>{e(t["teaser_h"])}</h3><p>{e(t["teaser"])}</p></div>')
        when = "" if all(a["public"] for a in APPS) else f'<p class="when">{e(t["when"])}</p>'
        promise = "".join(f"<li>{e(p)}</li>" for p in t["promise"])
        body = (f'<section class="hero"><div><h1>{e(t["tagline"])}</h1><p>{e(t["intro"])}</p></div>'
                f'<img src="{rel(here, "icons/harbor.svg")}" width="600" height="340" alt=""></section>'
                f'<section class="promise"><h2>{e(t["promise_h"])}</h2><ul>{promise}</ul>{when}</section>'
                f'<h2 class="section">{t["apps_h"]}</h2><div class="apps">{tiles}</div>')
        (OUT / here).write_text(page(lang, "index", "nightshiftvibes", body), encoding="utf-8")

        for a in APPS:
            p = PAIRS[a["slug"]][i]
            d = dates[a["slug"]]
            repo = f'{GH}/{a["slug"]}'
            # The full text appears once the app session has confirmed it; required before release.
            source = ROOT / "legal/apps" / f'{a["slug"]}.{lang}.html'
            if a["public"] and not source.exists():
                raise ValueError(f"Missing privacy text: {source.name}")
            details = source.read_text(encoding="utf-8") if source.exists() else ""
            stand = ".".join(reversed(PRIVACY_DATE.split("-"))) if lang == "de" else PRIVACY_DATE
            policy = (f'<p>{e(t["more"])} <a href="{rel(p, PAIRS["privacy"][i])}">{t["policy"]}</a></p>'
                      f'<p>{t["as_of"]}: <time datetime="{PRIVACY_DATE}">{stand}</time></p>')
            support = (f'<p>{e(t["support"])} <a href="mailto:{CONTACT}">{CONTACT}</a></p>'
                       f'<p>{e(a.get(lang + "_care", t["care"]))}</p>')
            if a["public"]:
                support += (f'<p>{e(t["public"])}</p><a href="{repo}/issues">{t["issues"]}</a> · '
                            f'<a href="{repo}">{t["code"]}</a>')
            else:
                support += f'<p>{e(t["later"])}</p>'
            head = (f'<div class="head"><img src="{rel(p, "icons/" + a["slug"] + ".svg")}" alt="">'
                    f'<div><h1>{a["name"]}</h1>{metadata(t, d, a, rel(p, f"icons/app-store-{lang}.svg"))}</div></div>')
            # Small pictures that open large. The popover attribute does this without JavaScript.
            small, large = "", ""
            for s in a.get("shots", []):
                img = (f'<img src="{rel(p, "shots/" + a["slug"] + "/" + lang + "-" + s[0] + ".jpg")}" '
                       f'width="640" height="1308" alt="{e(s[1 + i])}">')
                small += f'<button type="button" popovertarget="shot-{s[0]}" title="{t["larger"]}">{img}</button>'
                large += (f'<div class="large" id="shot-{s[0]}" popover><button type="button" popovertarget="shot-{s[0]}" '
                          f'popovertargetaction="hide" title="{t["close"]}">{img}</button></div>')
            shots = f'<div class="shots" role="group" aria-label="{t["shots"]}">{small}</div>{large}' if small else ""
            body = (f'<article><h2>{t["about_h"]}</h2><p>{e(a[lang + "_long"])}</p>{shots}'
                    f'<h2 id="support">{t["support_h"]}</h2>{support}'
                    f'<h2 id="privacy">{t["privacy_h"]}</h2><p>{e(a[lang + "_privacy"])}</p>'
                    f'{details}{policy}</article>')
            (OUT / p).write_text(page(lang, a["slug"], f'{a["name"]} – nightshiftvibes', body, head), encoding="utf-8")

        for key in ("privacy",):
            p = PAIRS[key][i]
            src = ROOT / "legal" / f"{key}.{lang}.html"
            note = f'<p class="draft">{e(t["legal_note"])}</p>' if t["legal_note"] else ""
            body = f'<article><h1>{t[key]}</h1>{note}{src.read_text(encoding="utf-8")}</article>'
            (OUT / p).write_text(page(lang, key, f'{t[key]} – nightshiftvibes', body), encoding="utf-8")

    check_site()
    check_private()
    check_placeholders(publish)


if __name__ == "__main__":
    build("--dates" in sys.argv, "--publish" in sys.argv)
    print(f"Built {sum(1 for _ in OUT.rglob('*.html'))} pages into {OUT.name}/")
