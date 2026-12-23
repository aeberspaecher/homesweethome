#!/usr/bin/env python
"""Write ``docs/materialien.md``, the materials of the building file, from ``materials.csv``::

    python scripts/make_material_table.py          # write
    python scripts/make_material_table.py --check  # fail if out of date
"""

import argparse
import math
import sys
from pathlib import Path

from homesweethome.materials import default_db

PAGE = Path(__file__).resolve().parents[1]/"docs"/"materialien.md"


def _number(x):
    return f"{x:g}".replace(".", ",")


def _diffusion(m):
    if m.sd is not None:
        return f"s<sub>d</sub> = {_number(m.sd)} m"
    if math.isinf(m.mu_max):
        return "dampfdicht"
    return _number(m.mu_min) if m.mu_min == m.mu_max else f"{_number(m.mu_min)} bis {_number(m.mu_max)}"


def page():
    out = ["# Materialien", "",
           "Der **Schlüssel** in der ersten Spalte steht in den Schichten der Gebäudedatei ({doc}`gebaeudedatei`), zum Beispiel",
           "`[vollziegel, 0.365]`. Dazu kommt `luft` für eine ruhende Luftschicht. Die Werte sind typische Bemessungswerte. Für Nachweise gelten",
           "die Werte des verbauten Produkts. Die Quellen stehen in `homesweethome/data/materials.csv`; das Skript",
           "`scripts/make_material_table.py` schreibt daraus diese Seite.", "",
           "λ ist die Wärmeleitfähigkeit in W/(mK), ρ die Rohdichte in kg/m³, μ der Diffusionswiderstand. Bei Folien gilt",
           "stattdessen ein fester s<sub>d</sub>-Wert, egal wie dick sie sind.", ""]
    for category, materials in sorted(default_db().by_category().items()):
        out += [f"## {category}", "", "| Schlüssel | Material | λ | ρ | μ |", "|---|---|---|---|---|"]
        out += [f"| `{m.key}` | {m.name.replace('lambda', 'λ').replace('rho', 'ρ').replace('sd ', 's<sub>d</sub> ')} "
                f"| {_number(m.lambda_)} | {_number(m.rho)} | {_diffusion(m)} |" for m in materials]
        out.append("")
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    if p.parse_args().check:
        if not PAGE.exists() or PAGE.read_text(encoding="utf-8") != page():
            sys.exit(f"{PAGE} is out of date")
    else:
        PAGE.write_text(page(), encoding="utf-8")


if __name__ == "__main__":
    main()
