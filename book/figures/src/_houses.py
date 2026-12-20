"""Example house before and after renovation, shared by the figures of Part III."""
from homesweethome.building import construction, example

haus = example("einfamilienhaus_1965")
NEU = {
    "fenster": construction("fenster", {"window": {"width": 1.2, "height": 1.3, "glazing": "dreifach",
                                                   "frame": "kunststoff", "spacer": "warme_kante"}}),
    "tuer": construction("tuer", {"U": 1.3}),
    "oberste_decke": construction("oberste_decke", {"heat_flow": "up", "outside": "unheated",
                                  "layers": [["gipskarton", 0.0125], ["mineralwolle_035", 0.24]]}),
    "aussenwand": construction("aussenwand", {"layers": [["kalkputz", 0.015], ["hlz_1400", 0.30],
                               ["eps_035", 0.14], ["kunstharzputz", 0.005]]}),
}
saniert = haus.with_constructions(NEU, n50=2.0, delta_U_tb=0.05)
