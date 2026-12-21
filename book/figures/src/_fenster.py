"""The five window generations of Notebook 130 (Fenster), shared by the window figures."""
from homesweethome.windows import FRAMES, GLAZINGS, SPACERS, Window

FENSTER = {
    "1965: Einfachglas, Holz": Window(1.23, 1.48, GLAZINGS["einfach"], FRAMES["holz_alt"], psi_g=SPACERS["keiner"]),
    "1985: Isolierglas, Holz": Window(1.23, 1.48, GLAZINGS["zweifach_luft"], FRAMES["holz_alt"],
                                      psi_g=SPACERS["aluminium"]),
    "2000: 2-fach WSG, Kunststoff": Window(1.23, 1.48, GLAZINGS["zweifach"], FRAMES["kunststoff_alt"],
                                           psi_g=SPACERS["aluminium"]),
    "heute: 3-fach, Kunststoff": Window(1.23, 1.48, GLAZINGS["dreifach"], FRAMES["kunststoff"],
                                        psi_g=SPACERS["warme_kante"]),
    "Passivhaus": Window(1.23, 1.48, GLAZINGS["dreifach_passiv"], FRAMES["passivhaus"],
                         psi_g=SPACERS["warme_kante"]),
}
