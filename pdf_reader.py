from __future__ import annotations

import re
from pathlib import Path


PATTERNS = {
    "Circuitos": re.compile(r"\bCIRC(?:UITO)?\.?\s*[-:]?\s*[A-Z0-9][A-Z0-9./_-]*", re.I),
    "Fases": re.compile(
        r"\b(?:1F|2F|3F|MONOF[ÁA]SIC[OA]?|BIF[ÁA]SIC[OA]?|TRIF[ÁA]SIC[OA]?)\b", re.I
    ),
    "Potências": re.compile(r"\b\d+(?:[,.]\d+)?\s*(?:W|kW|VA|kVA)\b", re.I),
    "Trilhos": re.compile(r"\b(?:TRILHO|DIN)\s*\d+\b", re.I),
}


def extract_pdf_text(path: str | Path) -> tuple[str, list[str]]:
    try:
        import pymupdf as fitz
    except ImportError as exc:
        raise RuntimeError(
            "A leitura de PDF requer PyMuPDF. Instale as dependências com "
            "'python -m pip install -r requirements.txt'."
        ) from exc

    try:
        with fitz.open(path) as document:
            pages = [page.get_text("text") for page in document]
    except Exception as exc:
        raise RuntimeError(f"Não foi possível ler o PDF: {exc}") from exc

    text = "\n\n".join(page.strip() for page in pages if page.strip()).strip()
    warnings: list[str] = []
    if not text:
        warnings.append(
            "Não foi encontrado texto extraível. O PDF pode ser uma imagem; "
            "insira ou corrija os dados manualmente."
        )
    else:
        for label, pattern in PATTERNS.items():
            matches = list(dict.fromkeys(match.group(0) for match in pattern.finditer(text)))
            if matches:
                warnings.append(f"{label} encontrados para revisão: {', '.join(matches)}")
        warnings.append(
            "A extração de texto não determina com segurança descrições, módulos ou trilhos. "
            "Use o texto extraído como referência e revise os dados manualmente."
        )
    return text, warnings
