# Build "Ein Rundgang durch die Bauphysik".
#   make          figures (if their scripts changed) and the PDF
#   make figures  only the figures
#   make clean    remove LaTeX by-products
# The figures use the homesweethome package of this repository
# (pip install -e .. from this folder).
PY ?= python3
FIG_SRC := $(wildcard figures/src/fig_*.py)
FIG_PDF := $(patsubst figures/src/fig_%.py,figures/pdf/%.pdf,$(FIG_SRC))

all: bauphysik.pdf

figures: $(FIG_PDF)

figures/pdf/%.pdf: figures/src/fig_%.py figures/src/bookstyle.py
	cd figures/src && $(PY) fig_$*.py

tex/notebooks.tex tex/notebook_table.tex: ../notebooks/names.json ../notebooks/toc.json scripts/make_notebook_names.py chapters/*.tex
	$(PY) scripts/make_notebook_names.py

bauphysik.pdf: book.tex index.yaml tex/*.tex tex/*.sty frontmatter/*.tex chapters/*.tex bib/*.bib $(FIG_PDF) tex/notebooks.tex tex/notebook_table.tex
	TEXINPUTS=./tex//: latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build book.tex
	cp build/book.pdf bauphysik.pdf

clean:
	rm -rf build

.PHONY: all figures clean
