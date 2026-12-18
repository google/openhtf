"""Sphinx configuration for the OpenHTF documentation."""

import pathlib
import sys
import tomllib

project = "OpenHTF"
author = "The OpenHTF Authors"
copyright = "The OpenHTF Authors"
# Lets codeautolink resolve `from examples import ...` in example code.
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

_pyproject = pathlib.Path(__file__).parent.parent / "pyproject.toml"
release = tomllib.loads(_pyproject.read_text())["project"]["version"]
version = ".".join(release.split(".")[:2])

extensions = [
    "myst_parser",
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "sphinx_copybutton",
    "sphinx_codeautolink",
    "sphinx_design",
]

myst_enable_extensions = ["colon_fence", "dollarmath"]

suppress_warnings = ["myst.xref_missing"]  # CONTRIBUTING.md links to repo files

exclude_patterns = ["_build"]

html_theme = "sphinx_rtd_theme"

autosummary_generate = True
autodoc_member_order = "bysource"

# Optional dependencies and generated protobuf code are not needed to build the docs.
autodoc_mock_imports = ["usb1", "M2Crypto", "serial", "xlrd"]

intersphinx_mapping = {"python": ("https://docs.python.org/3", None)}

napoleon_use_ivar = True  # avoids duplicate entries for documented attributes

# Link names in Python code blocks to the API reference.
codeautolink_autodoc_inject = False
codeautolink_warn_on_missing_inventory = False
codeautolink_warn_on_failed_resolve = False

# Copy shell commands without the "$ " prompt or the output below them.
copybutton_prompt_text = r"\$ "
copybutton_prompt_is_regexp = True
