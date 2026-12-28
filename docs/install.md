# Installation

homesweethome ist ein reines Python-Paket (NumPy und SciPy), ein Compiler wird
nicht gebraucht. Es ist noch nicht auf PyPI; installiert wird aus dem
Repository in eine virtuelle Umgebung.

**1. Voraussetzungen:** Python 3.10 oder neuer und git.

**2. Herunterladen und installieren**

```bash
git clone https://github.com/aeberspaecher/homesweethome.git
cd homesweethome
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
python -m pip install -e ".[notebooks]"
```

**3. Notebooks starten**

```bash
jupyter lab notebooks
```

## Extras

| Extra | installiert | wofür |
|---|---|---|
| `plot` | matplotlib | Plots (`homesweethome.plotting`) |
| `yaml` | PyYAML | Gebäudebeschreibungen in YAML |
| `notebooks` | matplotlib, JupyterLab, ipywidgets, PyYAML | die Notebooks |
| `fast` | wasmtime | Feuchterechnungen über Jahre deutlich schneller, gleiche Ergebnisse |
| `test` | pytest u. a. | `python -m pytest` |
| `docs` | Sphinx, Furo, numpydoc, myst-nb | diese Dokumentation |
