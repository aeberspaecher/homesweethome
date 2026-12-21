"""Common style for the figures of the book (as in the optics book).

Every figure is a vector PDF typeset with LaTeX in the fonts of the book
(Palatino text and maths, Euler e and i), sized to the text block so that
it is included at 100 % and its lettering matches the captions. Images
(colour maps of fields) are embedded as rasters at 600 dpi.
"""
import pathlib

import matplotlib

matplotlib.use("pdf")
import matplotlib.pyplot as plt  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent.parent / "pdf"

# Text block of the book: A4, DIV=11, BCOR=8mm (see book.tex).
TEXTWIDTH = 5.78  # inches
FULL = TEXTWIDTH
HALF = 0.49 * TEXTWIDTH

# A small, colour-blind safe palette (Okabe-Ito order, darkened blue first).
BRICK = "#8C3B22"  # accent colour of the book
BLUE = "#1F4E79"
ORANGE = "#D55E00"
GREEN = "#009E73"
SKY = "#56B4E9"
PURPLE = "#8E5BA8"
YELLOW = "#E69F00"
GREY = "#7F7F7F"
CYCLE = [BLUE, ORANGE, GREEN, PURPLE, SKY, YELLOW, GREY]

# Layer colours by material category (kept for old scripts; prefer
# layer_colours, which gives every material of an assembly its own colour).
LAYER = {
    "Putz und Mörtel": "#E8DCC8", "Estrich und Beton": "#C9C9C9", "Mauerwerk": "#E3A88A",
    "Holz und Holzwerkstoffe": "#D9B77E", "Platten": "#EDEDED", "Dämmstoffe": "#F6E58D",
    "Bahnen und Folien": "#5C7CA8", "Metalle und Glas": "#9DB4C0", "Luft": "#FFFFFF",
}

def layer_colours(assembly):
    """One colour per layer, as in homesweethome.plotting (distinct per material)."""
    from homesweethome.plotting import _assembly_colours, _colour
    fills = _assembly_colours(assembly)
    return [fills.get(layer.parts[0][0].name, _colour(layer.parts[0][0])) for layer in assembly.layers]


PREAMBLE = r"""
\usepackage[T1]{fontenc}
\usepackage{newpxtext}
\usepackage[varbb]{newpxmath}
\usepackage{bm}
\usepackage[locale=DE]{siunitx}
\usepackage{icomma}
\DeclareMathAlphabet\matheuler{U}{eur}{m}{n}
\newcommand{\ee}{\matheuler{e}}
\newcommand{\ii}{\matheuler{i}}
\newcommand{\dd}{\mathrm{d}}
\renewcommand{\vec}[1]{\bm{#1}}
"""


def setup():
    plt.rcParams.update({
        "text.usetex": True,
        "text.latex.preamble": PREAMBLE,
        "font.family": "serif",
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 9,
        "legend.fontsize": 8,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "axes.linewidth": 0.6,
        "lines.linewidth": 1.2,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "legend.frameon": False,
        "axes.prop_cycle": matplotlib.cycler(color=CYCLE),
        "savefig.dpi": 600,
        "figure.dpi": 150,
        "image.interpolation": "none",
        "pdf.fonttype": 42,
    })


def comma_axes(*axes):
    """Decimal commas on the tick labels (German typesetting)."""
    from matplotlib.ticker import FuncFormatter

    def fmt(x, pos):
        text = f"{x:g}".replace(".", "{,}")
        return f"${text}$"
    for ax in axes:
        ax.xaxis.set_major_formatter(FuncFormatter(fmt))
        ax.yaxis.set_major_formatter(FuncFormatter(fmt))


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.pdf"
    fig.savefig(path, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("wrote", path)


setup()


def schematic_style():
    """Plain text rendering for hydraulic schematics.

    The labels of ``draw_network`` contain Unicode (arrows, degree signs) and
    are set without LaTeX, in P052, the URW clone of Palatino used by the book.
    """
    import glob
    from matplotlib import font_manager
    for f in glob.glob("/usr/share/fonts/opentype/urw-base35/P052-*.otf"):
        font_manager.fontManager.addfont(f)
    plt.rcParams.update({"text.usetex": False, "font.family": "serif",
                         "font.serif": ["P052", "TeX Gyre Pagella", "DejaVu Serif"],
                         "mathtext.fontset": "dejavuserif", "pdf.fonttype": 3,
                         "figure.subplot.left": 0.01, "figure.subplot.right": 0.99})
