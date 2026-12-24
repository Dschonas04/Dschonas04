#!/usr/bin/env python3
"""Zeichnet die Karten für das Profil-README: Statistik, Sprachen, Serien
und ein paar Spielereien (Terminal, TNT).

Warum selbst und nicht github-readme-stats: der öffentliche Dienst dort
antwortet regelmäßig mit 503, und dann steht im Profil ein kaputtes Bild.
Hier läuft die Abfrage im eigenen Arbeitsablauf, das Ergebnis liegt als SVG im
Repository, und es kann nichts ausfallen, was nicht mir gehört.

Jede Karte entsteht zweimal, hell und dunkel: ein SVG im <img> bekommt die
Themenumschaltung von GitHub nicht mit, und eine Fassung, die auf beiden
Untergründen gerade noch geht, ist auf keinem gut. Das README wählt per
#gh-light-mode-only bzw. #gh-dark-mode-only aus.
"""
import datetime
import json
import os
import re
import urllib.request

BENUTZER = os.environ.get("BENUTZER", "Dschonas04")
TOKEN = os.environ["GITHUB_TOKEN"]

THEMEN = {
    "hell": {"akzent": "#c2410c", "schrift": "#57606a", "stark": "#24292f", "linie": "#d0d7de"},
    "dunkel": {"akzent": "#f97316", "schrift": "#9198a1", "stark": "#e6edf3", "linie": "#3d444d"},
}

ABFRAGE = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        name
        isPrivate
        stargazerCount
        languages(first: 12, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    followers { totalCount }
  }
}
"""


def graphql(abfrage, variablen):
    anfrage = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": abfrage, "variables": variablen}).encode(),
        headers={
            "Authorization": "Bearer " + TOKEN,
            "Content-Type": "application/json",
            "User-Agent": "karten.py",
        },
    )
    antwort = json.load(urllib.request.urlopen(anfrage))
    if "errors" in antwort:
        raise SystemExit(antwort["errors"])
    return antwort["data"]


def versionen(pfad):
    """Setzt im README die Versionen, die auf releases/latest verweisen."""
    text = open(pfad).read()
    muster = re.compile(r"\[v[^\]]*\]\(https://github\.com/" + re.escape(BENUTZER) + r"/([\w.-]+)/releases/latest\)")
    repos = sorted({m.group(1) for m in muster.finditer(text)})
    felder = " ".join(
        f"r{i}: repository(owner: $login, name: {json.dumps(r)}) {{ latestRelease {{ tagName }} }}"
        for i, r in enumerate(repos))
    if not repos:
        return []
    daten = graphql("query($login: String!) { " + felder + " }", {"login": BENUTZER})
    neu = {}
    for i, r in enumerate(repos):
        # Der Zusatz hinter + nennt nur die Minecraft-Version.
        if daten[f"r{i}"] and daten[f"r{i}"]["latestRelease"]:
            neu[r] = daten[f"r{i}"]["latestRelease"]["tagName"].split("+")[0]

    def ersetzen(m):
        r = m.group(1)
        return f"[{neu[r]}](https://github.com/{BENUTZER}/{r}/releases/latest)" if r in neu else m.group(0)

    ergebnis = muster.sub(ersetzen, text)
    if ergebnis != text:
        open(pfad, "w").write(ergebnis)
    return sorted(neu.items())


def zahl(n):
    """1234 -> 1.2k. Vierstellige Zahlen sprengen sonst die Spalte."""
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 1000 else str(n)


def kopf(breite, hoehe, titel, t):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{breite}" height="{hoehe}" '
        f'viewBox="0 0 {breite} {hoehe}" role="img" aria-label="{titel}">'
        f'<style>text{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}}</style>'
        f'<rect x="0.5" y="0.5" width="{breite - 1}" height="{hoehe - 1}" rx="7" '
        f'fill="none" stroke="{t["linie"]}"/>'
    )


def statistik_karte(daten, pfad, t):
    b = daten["contributionsCollection"]
    repos = daten["repositories"]["nodes"]
    zeilen = [
        ("Contributions, last year", b["contributionCalendar"]["totalContributions"]),
        ("Commits", b["totalCommitContributions"] + b["restrictedContributionsCount"]),
        ("Pull requests", b["totalPullRequestContributions"]),
        ("Issues", b["totalIssueContributions"]),
        ("Repositories", daten["repositories"]["totalCount"]),
        ("Stars earned", sum(r["stargazerCount"] for r in repos)),
    ]
    akzent, schrift, stark = t["akzent"], t["schrift"], t["stark"]
    # Gleich hoch wie die Nachbarkarte, damit die Reihe bündig ist.
    hoehe = 46 + 6 * 26 + 14
    teile = [kopf(420, hoehe, "GitHub statistics", t)]
    teile.append(f'<text x="22" y="30" font-size="14" font-weight="600" fill="{akzent}">Statistics</text>')
    y = 58
    for name, wert in zeilen:
        teile.append(f'<text x="22" y="{y}" font-size="12.5" fill="{schrift}">{name}</text>')
        teile.append(
            f'<text x="398" y="{y}" font-size="12.5" font-weight="600" '
            f'text-anchor="end" fill="{stark}">{zahl(wert)}</text>'
        )
        y += 26
    teile.append("</svg>")
    open(pfad, "w").write("".join(teile))
    return zeilen


def sprachen_karte(daten, pfad, t, anzahl=7):
    akzent, schrift, stark = t["akzent"], t["schrift"], t["stark"]
    groessen = {}
    farben = {}
    for repo in daten["repositories"]["nodes"]:
        for kante in repo["languages"]["edges"]:
            name = kante["node"]["name"]
            if name in ("Jinja", "Go Template", "Dockerfile", "Makefile"):
                continue
            groessen[name] = groessen.get(name, 0) + kante["size"]
            farben[name] = kante["node"]["color"] or schrift
    oben = sorted(groessen.items(), key=lambda p: -p[1])[:anzahl]
    gesamt = sum(g for _, g in oben) or 1

    breite, rand, balken = 420, 22, 12
    hoehe = 46 + balken + 16 + ((len(oben) + 1) // 2) * 22 + 12
    teile = [kopf(breite, hoehe, "Most used languages", t)]
    teile.append(f'<text x="{rand}" y="30" font-size="14" font-weight="600" fill="{akzent}">Languages</text>')

    # Ein Balken, in dem jede Sprache ihren Anteil bekommt.
    x = rand
    nutz = breite - 2 * rand
    teile.append(f'<clipPath id="r"><rect x="{rand}" y="44" width="{nutz}" height="{balken}" rx="6"/></clipPath>')
    teile.append('<g clip-path="url(#r)">')
    for name, groesse in oben:
        w = nutz * groesse / gesamt
        teile.append(f'<rect x="{x:.1f}" y="44" width="{w:.1f}" height="{balken}" fill="{farben[name]}"/>')
        x += w
    teile.append("</g>")

    y = 44 + balken + 26
    for i, (name, groesse) in enumerate(oben):
        spalte = rand if i % 2 == 0 else rand + nutz / 2
        anteil = 100 * groesse / gesamt
        teile.append(f'<circle cx="{spalte + 5}" cy="{y - 4}" r="5" fill="{farben[name]}"/>')
        teile.append(
            f'<text x="{spalte + 16}" y="{y}" font-size="12" fill="{schrift}">'
            f'{name} <tspan fill="{stark}" font-weight="600">{anteil:.1f}%</tspan></text>'
        )
        if i % 2 == 1:
            y += 22
    if len(oben) % 2 == 1:
        y += 22
    teile.append("</svg>")
    open(pfad, "w").write("".join(teile))
    return oben


def tage(daten):
    """Alle Tage des Kalenders als (Datum, Anzahl, Wochentag), alt nach neu."""
    l = []
    for w in daten["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for d in w["contributionDays"]:
            l.append((d["date"], d["contributionCount"], d["weekday"]))
    return l

def serien_karte(daten, pfad, t):
    import datetime
    l = tage(daten)
    heute = datetime.date.today().isoformat()
    # Aktuelle Serie: heute darf noch leer sein, der Tag ist nicht vorbei.
    aktuell = 0
    for datum, n, _ in reversed(l):
        if datum == heute and n == 0:
            continue
        if n == 0:
            break
        aktuell += 1
    laengste = lauf = 0
    for _, n, _ in l:
        lauf = lauf + 1 if n else 0
        laengste = max(laengste, lauf)
    bester = max(l, key=lambda x: x[1]) if l else ("", 0, 0)
    namen = ["Sundays", "Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays"]
    je = [0] * 7
    for _, n, wd in l:
        je[wd] += n
    aktive = sum(1 for _, n, _ in l if n)
    zeilen = [
        ("Current streak", f"{aktuell} days"),
        ("Longest streak", f"{laengste} days"),
        ("Active days", f"{aktive} of {len(l)}"),
        ("Best day", f"{bester[1]} on {datetime.date.fromisoformat(bester[0]).strftime('%d %b %Y') if bester[0] else '-'}"),
        ("Busiest on", namen[je.index(max(je))] if any(je) else "-"),
    ]
    akzent, schrift, stark = t["akzent"], t["schrift"], t["stark"]
    # Gleich hoch wie die Nachbarkarte, damit die Reihe bündig ist.
    hoehe = 46 + 6 * 26 + 14
    teile = [kopf(420, hoehe, "Streaks", t)]
    teile.append(f'<text x="22" y="30" font-size="14" font-weight="600" fill="{akzent}">Streaks</text>')
    # Eine kleine Flamme, die bei laufender Serie leuchtet.
    if aktuell:
        teile.append(
            f'<g transform="translate(386 14)"><path d="M6 0C8 5 12 6 12 11a6 6 0 0 1-12 0c0-3 2-4 3-7 1 3 2 3 3 3C6 5 5 3 6 0z" fill="{akzent}">'
            '<animate attributeName="opacity" values="1;.55;1" dur="1.6s" repeatCount="indefinite"/></path></g>'
        )
    y = 58
    for name, wert in zeilen:
        teile.append(f'<text x="22" y="{y}" font-size="12.5" fill="{schrift}">{name}</text>')
        teile.append(f'<text x="398" y="{y}" font-size="12.5" font-weight="600" text-anchor="end" fill="{stark}">{wert}</text>')
        y += 26
    teile.append("</svg>")
    open(pfad, "w").write("".join(teile))
    return zeilen


# ---------------------------------------------------------------------------
# Spielereien: Terminal und TNT. Alles reines SVG mit CSS-
# Animation, die GitHub im <img> abspielt, ohne Skript und ohne fremden Dienst.
# ---------------------------------------------------------------------------

MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"

SPRUECHE = [
    "It works on my homelab.",
    "There is no cloud, it's just my basement.",
    "99 little bugs in the code, take one down, patch it around, 117 little bugs in the code.",
    "sudo make me a sandwich",
    "Weeks of coding can save you hours of planning.",
    "It's not a bug, it's an undocumented feature.",
    "DNS: it's always DNS. Even when it isn't, it's DNS.",
    "git commit -m 'final' && git commit -m 'final final'",
    "A homelab is never finished, only temporarily stable.",
    "Backups are a myth until you need one.",
    "I don't always test my code, but when I do, I do it in production.",
    "rm -rf node_modules && npm install: the modern prayer.",
    "Real programmers count from 0.",
    "Ctrl+C, Ctrl+V: the backbone of software engineering.",
    "Have you tried turning the cluster off and on again?",
    "Go: if err != nil { return err } x 1000",
    "Kubernetes: because one container was too easy.",
    "My code doesn't have bugs, it has surprise features.",
    "TNT is just a very fast terraforming tool.",
    "The best error message is the one that never shows up.",
    "First, solve the problem. Then, write the code. Then, rewrite the code.",
    "Uptime is a lifestyle.",
    "Home is where the WiFi connects automatically.",
    "One does not simply exit vim.",
    "Ansible: because typing the same command on twelve hosts gets old.",
    "There are 10 kinds of people: those who understand binary and those who don't.",
    "Commit early, commit often, rebase never.",
    "The fan noise is a feature. It means it's working.",
]


def terminal_karte(pfad, t, heute):
    """Ein kleines Terminal, das sich beim Laden selbst tippt. Der Spruch
    unter `fortune` wechselt jeden Tag."""
    import datetime
    spruch = SPRUECHE[heute.toordinal() % len(SPRUECHE)]
    hell = t is THEMEN["hell"]
    grund = "#f6f8fa" if hell else "#0d1117"
    leiste = "#eaeef2" if hell else "#161b22"
    gruen = "#1a7f37" if hell else "#3fb950"
    zeilen = [
        ("$ ", "whoami", gruen),
        ("", "jonas: homelab builder, Go + React developer, photographer", t["stark"]),
        ("$ ", "uptime", gruen),
        ("", "self-hosted everything, clouds used: 0, coffee: yes", t["stark"]),
        ("$ ", "fortune", gruen),
        ("", spruch, t["akzent"]),
    ]
    breite, hoehe = 860, 70 + 24 * len(zeilen)
    teile = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{breite}" height="{hoehe}" viewBox="0 0 {breite} {hoehe}" role="img" aria-label="Terminal: {spruch}">',
        f"<style>text{{font-family:{MONO};font-size:13.5px}}"
        ".z{clip-path:inset(0 100% 0 0);animation:tipp var(--d) steps(var(--n)) forwards;animation-delay:var(--v)}"
        "@keyframes tipp{to{clip-path:inset(0 0 0 0)}}"
        ".k{animation:blink 1s step-end infinite}@keyframes blink{50%{opacity:0}}</style>",
        f'<rect x=".5" y=".5" width="{breite - 1}" height="{hoehe - 1}" rx="9" fill="{grund}" stroke="{t["linie"]}"/>',
        f'<path d="M.5 30V9.5a9 9 0 0 1 9-9h{breite - 19}a9 9 0 0 1 9 9V30z" fill="{leiste}"/>',
        '<circle cx="20" cy="15" r="5.5" fill="#ff5f57"/><circle cx="38" cy="15" r="5.5" fill="#febc2e"/><circle cx="56" cy="15" r="5.5" fill="#28c840"/>',
        f'<text x="{breite / 2}" y="19.5" text-anchor="middle" fill="{t["schrift"]}" style="font-size:12px">jonas@homelab: ~</text>',
    ]
    v = 0.3
    y = 56
    for vor, text, farbe in zeilen:
        voll = vor + text
        n = len(voll)
        dauer = 0.03 * n if vor else 0.012 * n
        teile.append(
            f'<g class="z" style="--n:{n};--d:{dauer:.2f}s;--v:{v:.2f}s"><text x="20" y="{y}" fill="{farbe}" xml:space="preserve">'
            f'{vor}<tspan fill="{t["stark"] if vor else farbe}">{text.replace("&", "&amp;").replace("<", "&lt;")}</tspan></text></g>'
        )
        v += dauer + (0.35 if vor else 0.5)
        y += 24
    teile.append(f'<text x="20" y="{y}" fill="{gruen}">$ <tspan class="k" fill="{t["stark"]}">█</tspan></text>')
    teile.append("</svg>")
    open(pfad, "w").write("".join(teile))
    return spruch


def tnt_karte(pfad, t):
    """Ein Block TNT mit brennender Lunte: er blinkt, schwillt an, knallt und
    steht danach wieder da. Endlosschleife von vier Sekunden."""
    breite, hoehe = 860, 150
    px = 6  # Pixelgröße des 16er-Blocks
    ox, oy = breite / 2 - 8 * px, 22
    rot, dunkel, weiss = "#d13b2a", "#8f2216", "#f2f2f2"
    teile = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{breite}" height="{hoehe}" viewBox="0 0 {breite} {hoehe}" role="img" aria-label="A TNT block exploding">',
        "<style>"
        ".b{transform-box:fill-box;transform-origin:center;animation:zuend 4s infinite}"
        "@keyframes zuend{0%,100%{transform:scale(1);opacity:1}10%,30%,50%,70%{filter:brightness(1)}"
        "20%,40%,60%,74%{filter:brightness(2.4)}78%{transform:scale(1.18);opacity:1}80%{transform:scale(1.25);opacity:0}"
        "92%{transform:scale(.6);opacity:0}100%{transform:scale(1);opacity:1}}"
        ".f{transform-box:fill-box;transform-origin:center;animation:feuer 4s infinite;opacity:0}"
        "@keyframes feuer{0%,78%{opacity:0;transform:scale(.2)}82%{opacity:1;transform:scale(1)}95%,100%{opacity:0;transform:scale(1.6)}}"
        ".s{animation:funke .25s steps(2) infinite}@keyframes funke{50%{opacity:.2}}"
        f"text{{font-family:{MONO}}}"
        "</style>",
        '<g class="b">',
    ]
    for zeile in range(16):
        for spalte in range(16):
            if 5 <= zeile <= 10:
                farbe = weiss
            else:
                farbe = rot if (spalte + zeile // 2) % 4 else dunkel
            teile.append(f'<rect x="{ox + spalte * px}" y="{oy + zeile * px}" width="{px}" height="{px}" fill="{farbe}"/>')
    teile.append(
        f'<text x="{ox + 8 * px}" y="{oy + 10.2 * px}" text-anchor="middle" font-size="{4.6 * px}" font-weight="700" fill="#222">TNT</text>'
    )
    teile.append(f'<rect x="{ox + 7.5 * px}" y="{oy - 2 * px}" width="{px}" height="{2 * px}" fill="#555"/>')
    teile.append(f'<circle class="s" cx="{ox + 8 * px}" cy="{oy - 2.4 * px}" r="{0.9 * px}" fill="#ffcc33"/>')
    teile.append("</g>")
    # Der Knall: Ringe und Splitter um die Mitte.
    mx, my = ox + 8 * px, oy + 8 * px
    teile.append(f'<g class="f"><circle cx="{mx}" cy="{my}" r="58" fill="#ffd166" opacity=".55"/>'
                 f'<circle cx="{mx}" cy="{my}" r="38" fill="#ff8c42"/><circle cx="{mx}" cy="{my}" r="20" fill="#fff3b0"/>')
    import math
    for i in range(12):
        w = i * math.pi / 6
        teile.append(f'<rect x="{mx + math.cos(w) * 70 - 5:.1f}" y="{my + math.sin(w) * 52 - 5:.1f}" width="10" height="10" '
                     f'fill="{["#d13b2a", "#f2f2f2", "#ff8c42"][i % 3]}"/>')
    teile.append(f'<text x="{mx}" y="{my + 8}" text-anchor="middle" font-size="26" font-weight="700" fill="#7a1d0f">BOOM</text></g>')
    teile.append("</svg>")
    open(pfad, "w").write("".join(teile))


# ---------------------------------------------------------------------------
# Git Wrapped: der Jahresrückblick. Ab dem 1. Dezember zeigt er das laufende
# Jahr, danach bleibt das fertige Jahr bis zum nächsten Dezember stehen.
# ---------------------------------------------------------------------------

WRAPPED_ABFRAGE = """
query($login: String!, $von: DateTime!, $bis: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $von, to: $bis) {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
      commitContributionsByRepository(maxRepositories: 100) {
        contributions { totalCount }
        repository { name isPrivate primaryLanguage { color } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes { createdAt }
    }
  }
}
"""


def wrapped_jahr(heute):
    return heute.year if heute.month == 12 else heute.year - 1


def wrapped_karte(daten, jahr, pfad, t):
    b = daten["contributionsCollection"]
    l = [x for x in tage(daten) if x[0].startswith(str(jahr))]
    monate, wochentage = [0] * 12, [0] * 7
    for datum, n, wd in l:
        monate[int(datum[5:7]) - 1] += n
        wochentage[wd] += n
    bester = max(l, key=lambda x: x[1])
    # Private Repositories nie mit Namen nennen; das Profil selbst zählt nicht,
    # dort schreibt vor allem der nächtliche Arbeitsablauf.
    repos = [
        (r["repository"]["name"], r["contributions"]["totalCount"],
         (r["repository"]["primaryLanguage"] or {}).get("color") or t["schrift"])
        for r in b["commitContributionsByRepository"]
        if not r["repository"]["isPrivate"] and r["repository"]["name"] != BENUTZER
    ]
    oben = sorted(repos, key=lambda r: -r[1])[:5]
    neu = sum(r["createdAt"].startswith(str(jahr)) for r in daten["repositories"]["nodes"])
    namen = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    tag = datetime.date.fromisoformat(bester[0])
    gesamt = b["contributionCalendar"]["totalContributions"]
    fakten = [
        ("Commits", f'{b["totalCommitContributions"] + b["restrictedContributionsCount"]:,}'),
        ("New public repositories", str(neu)),
        ("Best day", f"{tag.day} {tag:%B}, {bester[1]} contributions"),
        ("Favourite weekday", namen[wochentage.index(max(wochentage))]),
    ]

    akzent, schrift, stark = t["akzent"], t["schrift"], t["stark"]
    breite, hoehe = 860, 372
    teile = [kopf(breite, hoehe, f"Git Wrapped {jahr}: {gesamt} contributions", t)]
    teile.append(
        "<style>.m{transform-box:fill-box;transform-origin:bottom;animation:auf .7s ease-out backwards}"
        "@keyframes auf{from{transform:scaleY(0)}}"
        "@media(prefers-reduced-motion:reduce){.m{animation:none}}</style>"
    )

    def text(x, y, inhalt, groesse=12.5, farbe=schrift, fett=400, anker="start"):
        inhalt = inhalt.replace("&", "&amp;").replace("<", "&lt;")
        teile.append(f'<text x="{x}" y="{y}" font-size="{groesse}" font-weight="{fett}" '
                     f'text-anchor="{anker}" fill="{farbe}">{inhalt}</text>')

    text(28, 38, f"Git Wrapped {jahr}", 16, akzent, 600)
    text(28, 104, f"{gesamt:,}", 60, stark, 700)
    text(28, 128, "contributions this year" if jahr == datetime.date.today().year else f"contributions in {jahr}", 13.5)
    y = 58
    for name, wert in fakten:
        text(450, y, name)
        text(832, y, wert, 12.5, stark, 600, "end")
        y += 26

    # Monate links: ein Balken je Monat, der stärkste in der Akzentfarbe.
    text(28, 184, "By month", 13, stark, 600)
    grund, hoch, schritt = 332, 112, 32
    spitze = max(monate) or 1
    for i, n in enumerate(monate):
        h = max(2, hoch * n / spitze)
        x = 28 + i * schritt
        voll = 1 if n == spitze else .4
        teile.append(f'<rect class="m" style="animation-delay:{i * .05:.2f}s" x="{x}" y="{grund - h:.1f}" '
                     f'width="24" height="{h:.1f}" rx="3" fill="{akzent}" fill-opacity="{voll}"/>')
        text(x + 12, grund + 17, "JFMAMJJASOND"[i], 11, anker="middle")
        if n == spitze:
            text(x + 12, round(grund - h - 6, 1), str(n), 11, stark, 600, "middle")

    # Rechts die Repositories mit den meisten Commits.
    text(450, 184, "Most commits", 13, stark, 600)
    y = 214
    for name, n, farbe in oben:
        teile.append(f'<circle cx="455" cy="{y - 4}" r="5" fill="{farbe}"/>')
        text(468, y, name)
        w = 190 * n / oben[0][1]
        teile.append(f'<rect x="600" y="{y - 9}" width="{w:.1f}" height="9" rx="3" fill="{akzent}" fill-opacity=".4"/>')
        text(832, y, str(n), 12.5, stark, 600, "end")
        y += 30
    teile.append("</svg>")
    open(pfad, "w").write("".join(teile))
    return [("Gesamt", gesamt)] + fakten + [(n, c) for n, c, _ in oben]


if __name__ == "__main__":
    daten = graphql(ABFRAGE, {"login": BENUTZER})["user"]
    jahr = wrapped_jahr(datetime.date.today())
    rueckblick = graphql(WRAPPED_ABFRAGE, {
        "login": BENUTZER, "von": f"{jahr}-01-01T00:00:00Z", "bis": f"{jahr}-12-31T23:59:59Z",
    })["user"]
    for name, t in THEMEN.items():
        zeilen = statistik_karte(daten, f"karten/statistik-{name}.svg", t)
        sprachen = sprachen_karte(daten, f"karten/sprachen-{name}.svg", t)
        serien = serien_karte(daten, f"karten/serien-{name}.svg", t)
        spruch = terminal_karte(f"karten/terminal-{name}.svg", t, datetime.date.today())
        tnt_karte(f"karten/tnt-{name}.svg", t)
        wrapped = wrapped_karte(rueckblick, jahr, f"karten/wrapped-{name}.svg", t)
    print("Versionen:", ", ".join(f"{r} {v}" for r, v in versionen("README.md")))
    print("Statistik:", ", ".join(f"{n} {w}" for n, w in zeilen))
    print("Sprachen:", ", ".join(n for n, _ in sprachen))
    print("Spruch:", spruch)
    print("Serien:", ", ".join(f"{n} {w}" for n, w in serien))
    print(f"Wrapped {jahr}:", ", ".join(f"{n} {w}" for n, w in wrapped))
