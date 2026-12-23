# Notes for Claude

## Layout

- `homesweethome/`: the library (English code and docstrings, numpydoc style,
  module docstrings name the norms and literature).
- `notebooks/`: German notebooks, stored with outputs.
- `book/`: the German LaTeX booklet, set up like the optics book
  (`aeberspaecher/optics-book`); see `book/README.md`.
- `docs/gebaeudedatei.md`: reference of the building file for users; every new key, name or value
  of the format goes in there (tested).
- `docs/architektur.md`: architecture and module list.

## Refer to notebooks by number and name

Always name a notebook by its number **and** its name, never by the number
alone, everywhere: notebooks, docs, docstrings, commit messages, PRs, chat.
Example: "Notebook 110 (Tauwasser und Glaser-Verfahren)". The names live in
`notebooks/names.json`, the reading order in `notebooks/toc.json`.

Numbers have three digits: hundreds = part of the book, tens = topic, last
digit = place in the topic. A new notebook takes the next free number, gets
entries in `names.json` and `toc.json`, and is run before committing.
In the book, notebooks are cited only with `\notebook{NNN}`.

## Figures

People read pictures better than text. Every notebook, doc page or book
section about a heating system shows its hydraulic schematic, drawn with
`homesweethome.hvac.schematic.draw_network` (pipes coloured by water
temperature when the network is solved). Assemblies are always drawn with
`homesweethome.plotting`.

## Conventions

- Layers are listed from inside to outside; x = 0 at the inner surface.
- SI units; temperatures in degC; relative humidity as a fraction.
- Normative constants go into `homesweethome/constants.py` with their source.
- Tests check against hand calculations or analytic results (`python -m pytest`).
