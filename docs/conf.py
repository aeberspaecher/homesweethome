"""Sphinx configuration for the homesweethome documentation.

Build with

    pip install -e ".[docs]"
    sphinx-build -b html docs docs/_build/html

The notebooks are rendered with their stored outputs (they are not executed
during the build). They live in notebooks/ at the top of the repository and
are copied into docs/notebooks/ on every build.
"""

import os
import shutil
import zipfile
from importlib.metadata import version as _version
from pathlib import Path

DOCS = Path(__file__).parent
ROOT = DOCS.parent

# Sphinx only reads sources below docs/, so copy the notebooks in.
_nb_target = DOCS/"notebooks"
shutil.rmtree(_nb_target, ignore_errors=True)
shutil.copytree(ROOT/"notebooks", _nb_target,
                ignore=shutil.ignore_patterns(".ipynb_checkpoints", "*.json"))

# The Hausregler runs the library in the browser (Pyodide): pack the package
# and the example buildings next to the page (not in git, see .gitignore).
_py_target = DOCS/"_extra"/"hausregler"/"py"
shutil.rmtree(_py_target, ignore_errors=True)
_py_target.mkdir(parents=True)
with zipfile.ZipFile(_py_target/"homesweethome.zip", "w", zipfile.ZIP_DEFLATED) as _z:
    for _f in sorted((ROOT/"homesweethome").rglob("*")):
        if _f.is_file() and "__pycache__" not in _f.parts:
            _z.write(_f, _f.relative_to(ROOT).as_posix())
for _f in (ROOT/"homesweethome"/"data"/"buildings").glob("*.yaml"):
    shutil.copy(_f, _py_target/_f.name)

project = "homesweethome"
author = "Alexander Eberspächer"
copyright = "2026, Alexander Eberspächer"
release = _version("homesweethome")
version = release
language = "de"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.intersphinx",
    "sphinx.ext.mathjax",
    "sphinx.ext.viewcode",
    "numpydoc",
    "myst_nb",
    "sphinx_copybutton",
]

exclude_patterns = ["_build", "**.ipynb_checkpoints"]
templates_path = ["_templates"]

# `name` in docstrings links to the Python object of that name.
default_role = "py:obj"

# API reference: one page per module, generated from api/index.rst.
autosummary_generate = True
autodoc_default_options = {"members": True, "show-inheritance": True}
autodoc_member_order = "bysource"
numpydoc_show_class_members = False
numpydoc_xref_param_type = False

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "numpy": ("https://numpy.org/doc/stable", None),
    "scipy": ("https://docs.scipy.org/doc/scipy", None),
}
if os.environ.get("HSH_OFFLINE"):     # building without network access
    intersphinx_mapping = {}

# Notebooks and Markdown pages.
nb_execution_mode = "off"
myst_enable_extensions = ["dollarmath", "amsmath", "deflist"]
myst_heading_anchors = 3
suppress_warnings = ["myst.header"]

html_theme = "furo"
# Static pages copied as they are, e.g. the Hausregler (docs/_extra/hausregler/).
html_extra_path = ["_extra"]
html_title = f"homesweethome {release}"
html_theme_options = {
    "source_repository": "https://github.com/aeberspaecher/homesweethome",
    "source_branch": "main",
    "source_directory": "docs/",
}
