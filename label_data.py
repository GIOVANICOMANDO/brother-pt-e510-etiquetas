from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


LABEL_TYPES = {"GRANDE", "DESC", "ESPACO"}


@dataclass(frozen=True)
class LabelEntry:
    rail: int
    kind: str
    modules: int
    upper: str = ""
    lower: str = ""


def parse_txt(path: str | Path) -> list[LabelEntry]:
    entries: list[LabelEntry] = []
    current_rail: int | None = None

    with Path(path).open("r", encoding="utf-8-sig") as file:
        for line_number, raw_line in enumerate(file, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            fields = [part.strip() for part in raw_line.rstrip("\r\n").split(";")]
            if fields[0].upper() == "TRILHO":
                if len(fields) != 2 or not fields[1].isdigit():
                    raise ValueError(f"Linha {line_number}: use TRILHO;N.")
                current_rail = int(fields[1])
                if current_rail < 1:
                    raise ValueError(f"Linha {line_number}: o trilho deve ser maior que zero.")
                continue

            if current_rail is None:
                raise ValueError(f"Linha {line_number}: informe TRILHO;N antes das etiquetas.")
            if len(fields) != 4:
                raise ValueError(
                    f"Linha {line_number}: esperado TIPO;MÓDULOS;TEXTO_SUPERIOR;TEXTO_INFERIOR "
                    "(quatro campos)."
                )

            kind = fields[0].upper()
            if kind not in LABEL_TYPES:
                raise ValueError(f"Linha {line_number}: tipo inválido {fields[0]!r}.")
            try:
                modules = int(fields[1])
            except ValueError as exc:
                raise ValueError(f"Linha {line_number}: MÓDULOS deve ser um número inteiro.") from exc
            if not 1 <= modules <= 4:
                raise ValueError(f"Linha {line_number}: MÓDULOS deve estar entre 1 e 4.")
            if kind == "ESPACO" and (fields[2] or fields[3]):
                raise ValueError(f"Linha {line_number}: ESPACO não pode conter texto.")

            entries.append(LabelEntry(current_rail, kind, modules, fields[2], fields[3]))

    if not entries:
        raise ValueError("O TXT não contém nenhuma etiqueta.")
    return entries


def validate_entries(entries: list[LabelEntry]) -> list[str]:
    errors: list[str] = []
    if not entries:
        return ["Adicione pelo menos uma etiqueta."]
    for index, entry in enumerate(entries, start=1):
        if entry.rail < 1:
            errors.append(f"Etiqueta {index}: o trilho deve ser maior que zero.")
        if entry.kind not in LABEL_TYPES:
            errors.append(f"Etiqueta {index}: tipo inválido.")
        if not 1 <= entry.modules <= 4:
            errors.append(f"Etiqueta {index}: módulos deve estar entre 1 e 4.")
        if entry.kind == "ESPACO" and (entry.upper or entry.lower):
            errors.append(f"Etiqueta {index}: ESPACO não pode conter texto.")
        if ";" in entry.upper or ";" in entry.lower:
            errors.append(f"Etiqueta {index}: os textos não podem conter ponto e vírgula.")
    return errors


def format_txt(entries: list[LabelEntry]) -> str:
    lines: list[str] = []
    active_rail: int | None = None
    for entry in entries:
        if entry.rail != active_rail:
            lines.append(f"TRILHO;{entry.rail}")
            active_rail = entry.rail
        lines.append(f"{entry.kind};{entry.modules};{entry.upper};{entry.lower}")
    return "\n".join(lines)
