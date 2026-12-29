import ast
import json
from pathlib import Path

NOTEBOOK = Path(__file__).parents[1] / "kaggle" / "run_models.ipynb"


def test_notebook_cells_are_valid_and_carry_no_output():
    cells = [c for c in json.loads(NOTEBOOK.read_text())["cells"] if c["cell_type"] == "code"]
    assert len(cells) == 7
    for cell in cells:
        assert cell["outputs"] == []
        ast.parse("".join(line for line in cell["source"] if not line.startswith("!")))
