"""CSV becomes a Pano data module: a list of dictionaries, one per row.

The header row names the fields.  A cell that is an integer or a float
becomes a number, because a column of ids that stays text cannot be added
up; everything else stays a string, and an empty cell becomes `null`.
"""

from __future__ import annotations

import csv
import io

from .. import ir
from ..ir import PortError


def read(source, filename="<csv>"):
    try:
        rows = list(csv.reader(io.StringIO(source)))
    except csv.Error as error:
        raise PortError("the file is not CSV: %s" % error, construct="CSV",
                        source=filename)
    rows = [row for row in rows if row]
    if not rows:
        return [ir.let("rows", ir.list_([]), exported=True)]
    header = rows[0]
    records = []
    for row in rows[1:]:
        entries = []
        for name, cell in zip(header, row):
            entries.append((ir.str_(name), cell_value(cell)))
        records.append(ir.dict_(entries))
    return [ir.let("rows", ir.list_(records), exported=True)]


def cell_value(cell):
    if cell == "":
        return ir.null()
    try:
        return ir.int_(int(cell))
    except ValueError:
        pass
    try:
        return ir.float_(float(cell))
    except ValueError:
        return ir.str_(cell)
