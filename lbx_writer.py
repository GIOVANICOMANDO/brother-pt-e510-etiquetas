from __future__ import annotations

import copy
import io
import secrets
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

from label_data import LabelEntry, validate_entries


PT_NS = "http://schemas.brother.info/ptouch/2007/lbx/main"
DC_NS = "http://purl.org/dc/elements/1.1/"
DCTERMS_NS = "http://purl.org/dc/terms/"
MODULE_WIDTHS_PT = {
    1: 17.5 * 2.8346,
    2: 35.6 * 2.8346,
    3: 53.8 * 2.8346,
    4: 71.2 * 2.8346,
}
TABLE_X = 5.6
TABLE_Y = 3.2
MARGIN = 1.7
TOP_HEIGHT = 29.3
BOTTOM_HEIGHT = 5.8
ROW_HEIGHTS = (32.0, 8.5)


def _local(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _find(root: ET.Element, local_name: str) -> ET.Element:
    matches = [element for element in root.iter() if _local(element) == local_name]
    if len(matches) != 1:
        raise ValueError(f"O modelo deve conter exatamente um elemento <{local_name}>.")
    return matches[0]


def _pt(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".") + "pt"


def _wrap_words(text: str, max_chars: int) -> tuple[str, bool]:
    lines: list[str] = []
    overlong_word = False
    for source_line in text.split("\n"):
        words = source_line.split()
        if not words:
            lines.append("")
            continue
        current = ""
        for word in words:
            if len(word) > max_chars:
                overlong_word = True
            proposed = f"{current} {word}".strip()
            if current and len(proposed) > max_chars:
                lines.append(current)
                current = word
            else:
                current = proposed
        lines.append(current)
    return "\n".join(lines), overlong_word


def _format_upper(text: str, kind: str, width_pt: float) -> tuple[str, float, list[str]]:
    text = text.replace(" / ", "\n")
    if not text:
        return "", 8.0 if kind == "GRANDE" else 7.0, []

    warnings: list[str] = []
    if kind == "DESC":
        for size in (7.0, 6.0, 5.0):
            max_chars = max(1, int(width_pt / (size * 0.55)))
            wrapped, overlong = _wrap_words(text, max_chars)
            max_lines = max(1, int(TOP_HEIGHT / (size * 1.2)))
            if not overlong and len(wrapped.split("\n")) <= max_lines:
                return wrapped, size, warnings
        warnings.append(
            "Texto DESC possivelmente excede a área interna mesmo a 5 pt; "
            "confira no P-touch Editor."
        )
        return wrapped, 5.0, warnings

    size = 8.0
    max_chars = max(1, int(width_pt / (size * 0.55)))
    wrapped, overlong = _wrap_words(text, max_chars)
    if overlong or len(wrapped.split("\n")) > int(TOP_HEIGHT / (size * 1.2)):
        warnings.append("Texto superior possivelmente excede a área interna; confira.")
    return wrapped, size, warnings


def _format_lower(text: str, width_pt: float) -> tuple[str, list[str]]:
    if not text:
        return "", []
    max_chars = max(1, int(width_pt / (4.5 * 0.55)))
    wrapped, overlong = _wrap_words(text, max_chars)
    if overlong or len(wrapped.split("\n")) > 1:
        return wrapped, ["Texto inferior possivelmente excede a largura da etiqueta; confira."]
    return wrapped, []


def _set_font(text_object: ET.Element, size: float) -> None:
    for element in text_object.iter():
        name = _local(element)
        if name == "textStyle":
            element.set("orgPoint", _pt(size))
        elif name == "fontExt":
            element.set("size", _pt(size))


def _set_content(
    text_object: ET.Element,
    value: str,
    font_size: float,
    object_name: str,
    object_id: str,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    data = next((element for element in text_object.iter() if _local(element) == "data"), None)
    if data is None:
        raise ValueError("O objeto de texto do modelo não contém <data>.")

    string_template = next(
        (element for element in text_object if _local(element) == "stringItem"), None
    )
    for child in list(text_object):
        if _local(child) == "stringItem":
            text_object.remove(child)
    data.text = value or None
    if value:
        if string_template is None:
            raise ValueError("O modelo não contém <stringItem> para texto preenchido.")
        string_item = copy.deepcopy(string_template)
        string_item.set("charLen", str(len(value)))
        text_object.append(string_item)

    style = next(
        (element for element in text_object if _local(element) == "objectStyle"), None
    )
    if style is None:
        raise ValueError("O objeto de texto do modelo não contém <objectStyle>.")
    style.set("x", _pt(x))
    style.set("y", _pt(y))
    style.set("width", _pt(width))
    style.set("height", _pt(height))

    expanded = next(
        (element for element in text_object.iter() if _local(element) == "expanded"), None
    )
    if expanded is None:
        raise ValueError("O objeto de texto do modelo não contém <expanded>.")
    expanded.set("objectName", object_name)
    expanded.set("objectID", object_id)
    _set_font(text_object, font_size)


def _new_id(existing: set[str]) -> str:
    while True:
        candidate = secrets.token_hex(3)[:5]
        if candidate not in existing:
            existing.add(candidate)
            return candidate


def _replace_cell_text(cell: ET.Element, text_object: ET.Element) -> None:
    indexes = [index for index, child in enumerate(cell) if _local(child) == "text"]
    insert_at = indexes[0] if indexes else 0
    for child in list(cell):
        if _local(child) == "text":
            cell.remove(child)
    cell.insert(insert_at, text_object)


def _serialize_xml(root: ET.Element, source: bytes) -> bytes:
    namespaces: dict[str, str] = {}
    for _, pair in ET.iterparse(io.BytesIO(source), events=("start-ns",)):
        prefix, uri = pair
        namespaces.setdefault(uri, prefix)
    for uri, prefix in namespaces.items():
        try:
            ET.register_namespace(prefix, uri)
        except ValueError:
            continue
    return ET.tostring(
        root, encoding="utf-8", xml_declaration=True, short_empty_elements=False
    )


def generate_lbx(
    template_path: str | Path, entries: list[LabelEntry], rail: int
) -> tuple[bytes, list[str]]:
    rail_entries = [entry for entry in entries if entry.rail == rail]
    if not rail_entries:
        raise ValueError(f"Não há etiquetas para o trilho {rail}.")
    errors = validate_entries(rail_entries)
    if errors:
        raise ValueError("\n".join(errors))
    if any(entry.modules not in MODULE_WIDTHS_PT for entry in rail_entries):
        raise ValueError("A quantidade de módulos deve estar entre 1 e 4.")

    with zipfile.ZipFile(template_path, "r") as source_zip:
        names = source_zip.namelist()
        if names.count("label.xml") != 1 or names.count("prop.xml") != 1:
            raise ValueError("O modelo deve conter label.xml e prop.xml na raiz do ZIP.")
        label_source = source_zip.read("label.xml")
        prop_source = source_zip.read("prop.xml")

    try:
        root = ET.fromstring(label_source)
        properties = ET.fromstring(prop_source)
    except ET.ParseError as exc:
        raise ValueError(f"XML inválido no modelo: {exc}") from exc

    table = _find(root, "table")
    table_style = _find(table, "tableStyle")
    grid = _find(table, "gridPosition")
    table_style.set("row", "2")
    table_style.set("column", str(len(rail_entries)))

    cells_container = _find(table, "cells")
    top_template = next(
        (
            cell
            for cell in cells_container
            if _local(cell) == "cell"
            and cell.get("addressY") == "1"
            and any(_local(child) == "text" for child in cell)
        ),
        None,
    )
    bottom_template = next(
        (
            cell
            for cell in cells_container
            if _local(cell) == "cell"
            and cell.get("addressY") == "2"
            and any(_local(child) == "text" for child in cell)
        ),
        None,
    )
    if top_template is None or bottom_template is None:
        raise ValueError("O modelo precisa ter uma célula de texto em cada linha.")
    top_text_template = next(child for child in top_template if _local(child) == "text")
    bottom_text_template = next(
        child for child in bottom_template if _local(child) == "text"
    )

    top_cell_template = copy.deepcopy(top_template)
    bottom_cell_template = copy.deepcopy(bottom_template)
    widths = [MODULE_WIDTHS_PT[entry.modules] for entry in rail_entries]
    positions = [0.0]
    for width in widths:
        positions.append(positions[-1] + width)
    total_width = positions[-1]
    grid.set("x", " ".join(_pt(position) for position in positions))
    grid.set("y", "0pt 32pt 40.5pt")

    table_style_node = next(
        (element for element in table if _local(element) == "objectStyle"), None
    )
    if table_style_node is None:
        raise ValueError("A tabela do modelo não contém <objectStyle>.")
    table_style_node.set("x", _pt(TABLE_X))
    table_style_node.set("y", _pt(TABLE_Y))
    table_style_node.set("width", _pt(total_width + 0.7))
    table_style_node.set("height", _pt(sum(ROW_HEIGHTS) + 0.7))

    background = next((e for e in root.iter() if _local(e) == "backGround"), None)
    if background is not None:
        background.set("x", _pt(TABLE_X))
        background.set("y", _pt(TABLE_Y))
        background.set("width", _pt(total_width + 0.7))

    paper = _find(root, "paper")
    paper.set("width", _pt(18 * 2.8346))
    paper.set("height", _pt(total_width + 11.2))
    paper.set("autoLength", "true")

    existing_names: set[str] = set()
    existing_ids: set[str] = set()
    for element in root.iter():
        if _local(element) != "expanded":
            continue
        if element.get("objectName"):
            existing_names.add(element.get("objectName", ""))
        if element.get("objectID"):
            existing_ids.add(element.get("objectID", ""))

    warnings: list[str] = []
    for cell in list(cells_container):
        cells_container.remove(cell)

    object_number = 1
    for index, (entry, width) in enumerate(zip(rail_entries, widths), start=1):
        inner_width = width - 2.7
        upper_text, upper_size, upper_warnings = _format_upper(
            entry.upper if entry.kind != "ESPACO" else "", entry.kind, inner_width
        )
        lower_text, lower_warnings = _format_lower(
            entry.lower if entry.kind != "ESPACO" else "", inner_width
        )
        warnings.extend(
            f"Trilho {rail}, etiqueta {index}: {message}"
            for message in upper_warnings + lower_warnings
        )

        for row, cell_template, text_template, value, font_size, height in (
            (1, top_cell_template, top_text_template, upper_text, upper_size, TOP_HEIGHT),
            (2, bottom_cell_template, bottom_text_template, lower_text, 4.5, BOTTOM_HEIGHT),
        ):
            cell = copy.deepcopy(cell_template)
            cell.set("addressX", str(index))
            cell.set("addressY", str(row))
            cell.set("spanX", "1")
            cell.set("spanY", "1")
            text_object = copy.deepcopy(text_template)
            name = f"Text{object_number}"
            while name in existing_names:
                object_number += 1
                name = f"Text{object_number}"
            existing_names.add(name)
            object_number += 1
            object_id = _new_id(existing_ids)
            x = TABLE_X + positions[index - 1] + MARGIN
            y = TABLE_Y + (0 if row == 1 else ROW_HEIGHTS[0]) + MARGIN
            _set_content(
                text_object,
                value,
                font_size,
                name,
                object_id,
                x,
                y,
                inner_width,
                height,
            )
            _replace_cell_text(cell, text_object)
            cells_container.append(cell)

    object_names: list[str] = []
    object_ids: list[str] = []
    for element in root.iter():
        if _local(element) == "expanded":
            if element.get("objectName"):
                object_names.append(element.get("objectName", ""))
            if element.get("objectID"):
                object_ids.append(element.get("objectID", ""))
    if len(object_names) != len(set(object_names)):
        raise ValueError("O XML gerado contém objectName repetido.")
    if len(object_ids) != len(set(object_ids)):
        raise ValueError("O XML gerado contém objectID repetido.")

    modified = properties.find(f".//{{{DCTERMS_NS}}}modified")
    if modified is not None:
        modified.text = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    label_bytes = _serialize_xml(root, label_source)
    prop_bytes = _serialize_xml(properties, prop_source)
    try:
        ET.fromstring(label_bytes)
        ET.fromstring(prop_bytes)
    except ET.ParseError as exc:
        raise ValueError(f"Falha ao validar o XML gerado: {exc}") from exc

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as destination:
        destination.writestr("label.xml", label_bytes)
        destination.writestr("prop.xml", prop_bytes)
    return output.getvalue(), warnings
