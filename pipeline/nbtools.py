"""Tiny helper: build a Jupyter notebook from (kind, source) cells and execute it in place."""
import os, nbformat
from nbconvert.preprocessors import ExecutePreprocessor


def build(path, cells, execute=True, timeout=1800):
    nb = nbformat.v4.new_notebook()
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    for kind, src in cells:
        src = src.strip("\n")
        nb.cells.append(nbformat.v4.new_markdown_cell(src) if kind == "md" else nbformat.v4.new_code_cell(src))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if execute:
        ExecutePreprocessor(timeout=timeout, kernel_name="python3").preprocess(
            nb, {"metadata": {"path": os.path.dirname(path)}})
    nbformat.write(nb, path)
    print("wrote", path)
