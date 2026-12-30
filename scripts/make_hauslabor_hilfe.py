#!/usr/bin/env python
"""Write what the help of the Hauslabor page takes from the library and the docs, so that it needs neither beside it.

- ``hilfe_daten.js``: the reference of the building file (from ``docs/gebaeudedatei.md``, without the parts about Python and
  without notebooks), the materials, the default U-values by construction period and the computed tables of the background topics.
- ``bild_*.svg``: diagrams of the background topics, computed with the library.
- ``bild_datei_*.png``: the figures of ``docs/gebaeudedatei.md``.

::

    python scripts/make_hauslabor_hilfe.py          # write
    python scripts/make_hauslabor_hilfe.py --check  # fail if hilfe_daten.js or a copied figure is out of date
"""

import argparse
import html
import json
import re
import sys
from pathlib import Path

import numpy as np
from make_material_table import _diffusion, _number

from homesweethome import moisture
from homesweethome.assembly import Assembly, Layer
from homesweethome.constants import (F_RSI_MIN, MOULD_PHI_CRIT, MOULD_THETA_E, MOULD_THETA_I, R_SI_MOISTURE, RADIATOR_EXPONENT)
from homesweethome.hvac.floor import FloorBuildup
from homesweethome.hvac.heat_pump import HeatPump, distance_for_level
from homesweethome.materials import default_db
from homesweethome.typology import AGE_CLASSES, load_default_u

DOCS = Path(__file__).resolve().parents[1]/"docs"
OUT = DOCS/"_extra"/"hauslabor"
WARM, COLD, INK, GREY = "#B5532F", "#1F6FB5", "#1D1A17", "#8A817A"
#: heading in gebaeudedatei.md -> id and title of the topic; sections that are not listed are left out
SECTIONS = {
    "Die kleinste Datei": ("datei-start", "Die kleinste Gebäudedatei"),
    "Wie die Teile zusammenhängen": ("datei-namen", "Wie die Teile der Gebäudedatei zusammenhängen"),
    "Haus und Standort": ("datei-haus", "Gebäudedatei: Haus und Standort"),
    "Aufbauten (`assemblies`)": ("datei-aufbauten", "Gebäudedatei: Aufbauten und Fenster"),
    "Räume (`rooms`)": ("datei-raeume", "Gebäudedatei: Räume"),
    "Flächen eines Raums (`elements`)": ("datei-flaechen", "Gebäudedatei: Flächen eines Raums"),
    "Heizflächen (`emitters`)": ("datei-heizflaechen", "Gebäudedatei: Heizkörper und Heizflächen"),
    "Heizkreise (`heating`)": ("datei-heizkreise", "Gebäudedatei: Heizkreise und Stränge"),
    "Wärmepumpe: eine eigene Datei": ("datei-waermepumpe", "Datei einer eigenen Wärmepumpe"),
    "Prüfen und häufige Fehler": ("datei-fehler", "Fehler in der Gebäudedatei finden"),
    "Ein vollständiges Beispiel": ("datei-beispiel", "Gebäudedatei: ein vollständiges Beispiel"),
}


def slug(heading):
    """Anchor of a heading as in the links of gebaeudedatei.md."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


# ---- Markdown of gebaeudedatei.md -> HTML of the help -----------------------------------------------------------
NOTEBOOK = r"Notebook \d{3} \((?:[^()]|\([^()]*\))*\)"


def without_outside(text):
    """`text` without its references to notebooks and without the sentences about Python."""
    text = re.sub(rf",? siehe {NOTEBOOK}", "", text)
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ*`„])", text)
    return " ".join(s for s in sentences if not re.search(rf"{NOTEBOOK}|Python|Building\.check|homesweethome\.|\{{download\}}", s))


def inline(text, anchors):
    """Bold, code, links and images of one paragraph."""
    kept = []

    def keep(s):
        kept.append(s)
        return f"\0{len(kept) - 1}\0"

    def link(m):
        label, target = inline(m[1], anchors), m[2]
        if target.startswith("#"):
            topic = anchors[target[1:]]
            return keep(f'<a href="#hilfe={topic}" data-hilfe="{topic}">{label}</a>')
        return keep(label)                                      # places outside of the help are named, not linked

    text = text.replace("{doc}`materialien`", "[Materialien und Kennwerte](#materialien)")

    text = re.sub(r"`([^`]+)`", lambda m: keep(f"<code>{html.escape(m[1], quote=False)}</code>"), text)
    text = re.sub(r"\[((?:[^\[\]])+)\]\(([^)]+)\)", link, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    while "\0" in text:
        text = re.sub(r"\0(\d+)\0", lambda m: kept[int(m[1])], text)
    return text


def to_html(md, anchors):
    """The Markdown that gebaeudedatei.md uses: headings, paragraphs, lists, tables, code and images."""
    out, lines, k = [], md.splitlines(), 0
    while k < len(lines):
        line = lines[k]
        if line.startswith("```"):
            end = next(j for j in range(k + 1, len(lines)) if lines[j].startswith("```"))
            code = lines[k + 1:end]
            if "literalinclude" in line:
                code = (DOCS/line.split()[-1]).read_text(encoding="utf-8").rstrip().splitlines()
            if "python" not in line:
                out.append("<pre>" + html.escape("\n".join(code), quote=False) + "</pre>")
            k = end + 1
        elif not line.strip():
            k += 1
        elif line.startswith("#"):
            out.append(f"<h4>{inline(line.lstrip('# '), anchors)}</h4>")
            k += 1
        elif m := re.fullmatch(r"!\[(.*)\]\(figures/gebaeudedatei_(\w+)\.png\)", line):
            out.append(f'<img class="h-schema" loading="lazy" src="bild_datei_{m[2]}.png" alt="{html.escape(m[1])}">')
            k += 1
        elif m := re.fullmatch(r"!\[(.*)\]\(figures/(\w+)\.png\)", line):
            out.append(f'<img class="h-schema" loading="lazy" src="bild_datei_{m[2]}.png" alt="{html.escape(m[1])}">')
            k += 1
        elif line.startswith("|"):
            end = next((j for j in range(k, len(lines)) if not lines[j].startswith("|")), len(lines))
            rows = [[inline(without_outside(c.strip()), anchors) for c in r.strip().strip("|").split("|")] for r in lines[k:end]]
            out.append(table(rows[0], rows[2:]))
            k = end
        elif re.match(r"(- |\d\. )", line):
            tag, items = ("ul" if line.startswith("- ") else "ol"), []
            while k < len(lines) and lines[k].strip():
                if re.match(r"(- |\d\. )", lines[k]):
                    items.append(re.sub(r"^(- |\d\. )", "", lines[k]))
                else:
                    items[-1] += " " + lines[k].strip()
                k += 1
            items = [inline(t, anchors) for t in map(without_outside, items) if t]
            out.append(f"<{tag}>" + "".join(f"<li>{t}</li>" for t in items) + f"</{tag}>")
        else:
            end = k
            while end < len(lines) and lines[end].strip() and not re.match(r"[|#]|```|!\[", lines[end]):
                end += 1
            text = without_outside(" ".join(x.strip() for x in lines[k:end]))
            if text:
                out.append(f"<p>{inline(text, anchors)}</p>")
            k = end
    # a heading whose text is gone
    return re.sub(r"<h4>[^<]*</h4>(?=<h4>|$)", "", "".join(out))


def file_topics():
    """Topics of the building file: id, title and HTML."""
    page = (DOCS/"gebaeudedatei.md").read_text(encoding="utf-8")
    parts = re.split(r"^## (.+)$", page, flags=re.M)[1:]
    parts = dict(zip(parts[::2], parts[1::2], strict=True))
    if set(parts) != set(SECTIONS):
        sys.exit(f"SECTIONS and the headings of gebaeudedatei.md differ: {set(parts) ^ set(SECTIONS)}")
    anchors = {"materialien": "materialien"}
    for h, body in parts.items():
        for head in [h, *re.findall(r"^### (.+)$", body, re.M)]:
            anchors[slug(head)] = SECTIONS[h][0]
    return [{"id": SECTIONS[h][0], "t": SECTIONS[h][1], "b": to_html(body, anchors)} for h, body in parts.items()]


# ---- tables --------------------------------------------------------------------------------------------------------
def table(head, rows):
    cells = "".join(f"<th>{c}</th>" for c in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="h-tab" tabindex="0"><table><thead><tr>{cells}</tr></thead><tbody>{body}</tbody></table></div>'


def de(x, k=1):
    return f"{x:.{k}f}".replace(".", ",").replace("-", "−")


def materials():
    out = []
    for category, items in sorted(default_db().by_category().items()):
        names = [re.sub(r"(\d)\.(\d)", r"\1,\2", m.name) for m in items]
        rows = [[f"{name.replace('lambda', 'λ').replace('rho', 'ρ').replace('sd ', 's<sub>d</sub> ')}<br><code>{m.key}</code>",
                 _number(m.lambda_), _number(m.rho), _diffusion(m)] for m, name in zip(items, names, strict=True)]
        out.append(f"<h4>{category}</h4>" + table(["Material und Schlüssel", "λ", "ρ", "μ"], rows))
    return "".join(out)


def default_u():
    group = {"dach": "Dach", "oberste_decke": "Oberste Geschossdecke", "aussenwand": "Außenwand", "kellerdecke": "Kellerdecke",
             "boden": "Boden gegen Erdreich", "fenster": "Fenster", "tuer": "Tür"}
    out, seen = "", {}
    for row in load_default_u().values():
        seen.setdefault(row["group"], []).append([row["name"], *("–" if v is None else de(v, 2 if v < 1 else 1) for v in row["values"])])
    for g, rows in seen.items():
        out += f"<h4>{group.get(g, g)}</h4>" + table(["Bauart", *(a[0] for a in AGE_CLASSES)], rows)
    return out


def _u_insulated(cm, U0=1.4, lam=0.035):
    return 1/(1/U0 + cm/100/lam)


def _log_mean(v, r, i=20.0):
    return (v - r)/np.log((v - i)/(r - i))


def _output(v, r):
    """Output of a radiator relative to the rating at 75/65/20 degC."""
    return (_log_mean(v, r)/_log_mean(75, 65))**RADIATOR_EXPONENT["plattenheizkoerper"]


def _max_humidity(theta_si):
    return MOULD_PHI_CRIT*moisture.saturation_pressure(theta_si)/moisture.saturation_pressure(MOULD_THETA_I)


def tables():
    out = {}
    out["daemmung"] = table(["Dämmung", "U-Wert", "Verlust im Jahr"],
                            [[f"{d} cm" if d else "keine", de(_u_insulated(d), 2), f"{93*_u_insulated(d):.0f} kWh/m²"] for d in (0, 4, 8, 12, 16, 20, 24)])
    p = moisture.saturation_pressure
    out["taupunkt"] = table(["Raumluft", "Taupunkt", "Schimmel möglich unter"],
                            [[f"{t} °C, {round(100*r)} %", f"{de(float(moisture.dew_point(r*p(t))))} °C", f"{de(float(moisture.mould_surface_temperature(t, r)))} °C"]
                             for t, r in ((20, .4), (20, .5), (20, .6), (20, .7), (22, .5), (18, .6), (16, .7), (24, .6))])
    rows = []
    for U, what in ((2.0, "dünne alte Wand"), (1.4, "Altbau, Ziegel"), (1.0, "um 1980"), (0.5, "um 1995"), (0.24, "gut gedämmt")):
        f = 1 - R_SI_MOISTURE*U
        si = MOULD_THETA_E + f*(MOULD_THETA_I - MOULD_THETA_E)
        rows.append([f"{de(U, 2 if U < .5 else 1)}<br>{what}", de(f, 2) + ("" if f >= F_RSI_MIN else ", zu klein"), f"{de(si)} °C", f"{100*float(_max_humidity(si)):.0f} %"])
    out["schimmel"] = table(["U-Wert", "f<sub>Rsi</sub>", "Oberfläche", "Raumfeuchte höchstens"], rows)
    out["heizkoerper"] = table(["Vorlauf / Rücklauf", "Leistung", "1.000 W Normleistung werden zu"],
                               [[f"{v} / {r} °C", f"{100*_output(v, r):.0f} %", f"{round(1000*_output(v, r), -1):,.0f} W".replace(",", ".")]
                                for v, r in ((75, 65), (70, 55), (65, 55), (55, 45), (50, 40), (45, 38), (40, 33), (35, 30))])
    hp = HeatPump(phi_nominal=8000)
    out["cop"] = table(["Vorlauf", "−7 °C draußen", "2 °C", "7 °C"],
                       [[f"{v} °C", *(de(float(hp.cop(v, t))) for t in (-7, 2, 7))] for v in (35, 45, 55, 65)])
    out["boden"] = table(["Belag", "Rohre alle 10 cm", "alle 15 cm", "alle 20 cm"],
                         [[name, *(f"{20 + FloorBuildup(covering=c, spacing=s).excess(50.0) + 2.5:.0f} °C" for s in (.10, .15, .20))]
                          for c, name in (("fliesen", "Fliesen"), ("vinyl", "Vinyl"), ("laminat", "Laminat"), ("parkett", "Parkett"), ("teppich", "Teppich"))])
    out["schall"] = table(["Schallleistung nachts", "frei stehend", "vor einer Wand", "in einer Ecke"],
                          [[f"{L} dB(A)", *(f"{de(float(distance_for_level(L, 40, w)))} m" for w in ("frei", "Wand", "Ecke"))] for L in (50, 55, 60)])
    return out


# ---- diagrams ------------------------------------------------------------------------------------------------------
def _axes(plt, xlabel, ylabel, size=(6.0, 3.6)):
    fig, ax = plt.subplots(figsize=size)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GREY)
    ax.grid(color="#E4DBD1", lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    return fig, ax


def _save(plt, fig, name):
    fig.savefig(OUT/f"bild_{name}.svg", bbox_inches="tight", metadata={"Date": None})
    plt.close(fig)


def diagrams():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from homesweethome.plotting import plot_temperature

    plt.rcParams.update({"font.size": 13, "svg.hashsalt": "hauslabor", "text.color": INK, "axes.labelcolor": INK,
                         "xtick.color": INK, "ytick.color": INK, "lines.linewidth": 2.2})
    db = default_db()
    old = [Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365), Layer(db["kalkzementputz"], 0.02)]
    new = old + [Layer(db["eps_035"], 0.14), Layer(db["kalkzementputz"], 0.007)]
    fig, axes = plt.subplots(2, 1, figsize=(6.2, 8.4))
    for ax, layers, title in zip(axes, (old, new), ("Ziegelwand, ungedämmt", "Mit 14 cm Dämmung außen"), strict=True):
        a = Assembly(layers)
        plot_temperature(ax, a)
        ax.set_title("")
        ax.set_title(f"{title}, U = {de(a.U, 2)} W/(m²K)", fontsize=13, loc="left")
    fig.tight_layout()
    _save(plt, fig, "wand")

    fig, ax = _axes(plt, "Dicke der Dämmung in cm", "U-Wert in W/(m²K)")
    d = np.linspace(0, 30, 200)
    ax.plot(d, _u_insulated(d), color=WARM)
    for x in (0, 4, 8, 16, 24):
        ax.plot(x, _u_insulated(x), "o", color=WARM, ms=8, mec="white", mew=1.5)
        ax.annotate(de(_u_insulated(x), 2), (x, _u_insulated(x)), (7, 7), textcoords="offset points")
    ax.set(xlim=(0, 30), ylim=(0, 1.6))
    ax.set_yticks([0, 0.4, 0.8, 1.2, 1.6], ["0", "0,4", "0,8", "1,2", "1,6"])
    _save(plt, fig, "daemmdicke")

    fig, ax = _axes(plt, "Temperatur der Oberfläche innen in °C", "Raumfeuchte bei 20 °C in %")
    t = np.linspace(4, 19, 200)
    limit = 100*_max_humidity(t)
    ax.plot(t, limit, color=WARM)
    ax.fill_between(t, limit, 85, color=WARM, alpha=0.14, lw=0)
    ax.text(6.0, 68, "Schimmel möglich", fontsize=13)
    ax.text(14.2, 33, "trocken genug", fontsize=13)
    x = float(moisture.mould_surface_temperature(MOULD_THETA_I, 0.5))
    ax.plot(x, 50, "o", color=WARM, ms=9, mec="white", mew=1.5)
    ax.annotate(f"50 % und {de(x)} °C", (x, 50), (12, -14), textcoords="offset points")
    ax.set(xlim=(4, 19), ylim=(20, 85))
    _save(plt, fig, "schimmel")

    fig, ax = _axes(plt, "Vorlauf in °C", "Leistung in %")
    v = np.linspace(30, 75, 200)
    ax.plot(v, 100*_output(v, 20 + (v - 20)*45/55), color=WARM)
    for x in (35, 45, 55, 65, 75):
        y = 100*float(_output(x, 20 + (x - 20)*45/55))
        ax.plot(x, y, "o", color=WARM, ms=8, mec="white", mew=1.5)
        ax.annotate(f"{y:.0f} %", (x, y), (-8, 8), textcoords="offset points", ha="right")
    ax.set(xlim=(30, 77), ylim=(0, 115))
    _save(plt, fig, "heizkoerper")

    hp = HeatPump(phi_nominal=8000)
    fig, ax = _axes(plt, "Außentemperatur in °C", "Leistung in kW")
    te = np.linspace(-14, 15, 300)
    need, can = 10*(20 - te)/32*np.clip((15 - te)/5, 0, 1), np.array([float(hp.capacity(x, 45.0)) for x in te])/1000
    k = int(np.argmax(can > need))
    ax.plot(te, need, color=WARM)
    ax.plot(te, can, color=COLD)
    ax.fill_between(te[:k + 1], can[:k + 1], need[:k + 1], color=WARM, alpha=0.18, lw=0)
    ax.plot(te[k], need[k], "o", color=INK, ms=9, mec="white", mew=1.5)
    ax.annotate(f"Bivalenzpunkt, {te[k]:.0f} °C".replace("-", "−"), (te[k], need[k]), (32, -5), textcoords="offset points")
    ax.text(-13.6, need[4] + 0.7, "Bedarf des Hauses")
    ax.text(14.5, 11.6, "Wärmepumpe, größte Leistung", ha="right")
    ax.annotate("Heizstab", (-11.5, (np.interp(-11.5, te, need) + np.interp(-11.5, te, can))/2), (-13.4, 2.6),
                arrowprops={"arrowstyle": "-", "color": GREY})
    ax.set(xlim=(-14, 15), ylim=(0, 12.5))
    _save(plt, fig, "bivalenz")

    fig, ax = _axes(plt, "Außentemperatur in °C", "Vorlauf in °C")
    te = np.array([-12.0, 15.0])
    for top, colour, name, at in ((70, WARM, "Altbau, kleine Heizkörper", (-3, 60)),
                                  (50, COLD, "gedämmt oder größere Heizkörper", (-11.5, 30))):
        ax.plot(te, [top, 25], color=colour)
        ax.text(*at, name)
    ax.set(xlim=(-12, 15.5), ylim=(20, 75))
    _save(plt, fig, "heizkurve")


def data_js():
    data = {"datei": file_topics(), "materialien": materials(), "uwerte": default_u(), "tab": tables()}
    return ("// Written by scripts/make_hauslabor_hilfe.py from docs/gebaeudedatei.md, the material list and the library; do not edit.\n"
            f"window.HILFE_DATEN = {json.dumps(data, ensure_ascii=False, indent=0)};\n")


def figures():
    """Copies of the figures of gebaeudedatei.md: target -> source."""
    used = re.findall(r"\(figures/(\w+)\.png\)", (DOCS/"gebaeudedatei.md").read_text(encoding="utf-8"))
    return {OUT/f"bild_datei_{n.removeprefix('gebaeudedatei_')}.png": DOCS/"figures"/f"{n}.png" for n in used}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--check", action="store_true")
    target = OUT/"hilfe_daten.js"
    if p.parse_args().check:
        stale = [] if target.exists() and target.read_text(encoding="utf-8") == data_js() else [target]
        stale += [t for t, s in figures().items() if not t.exists() or t.read_bytes() != s.read_bytes()]
        if stale:
            sys.exit(f"out of date: {', '.join(t.name for t in stale)}")
        return
    target.write_text(data_js(), encoding="utf-8")
    for t, s in figures().items():
        t.write_bytes(s.read_bytes())
    diagrams()


if __name__ == "__main__":
    main()
