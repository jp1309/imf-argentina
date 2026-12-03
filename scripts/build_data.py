#!/usr/bin/env python3
"""Genera forecasts.json desde las fuentes versionadas en el manifiesto."""

from __future__ import annotations

import argparse
import json
import re
from hashlib import file_digest
from pathlib import Path
from urllib.request import urlopen

import pdfplumber
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]

GDP = "PIB real"
INFLATION = "Inflación a fin de año"
CURRENT = "Cuenta corriente"
FISCAL = "Balance primario federal"
DEBT = "Deuda del gobierno federal"
TRADE = "Términos de intercambio"
UNEMPLOYMENT = "Desempleo"
RESERVES = "Reservas internacionales brutas"
RESERVES_NOTE = (
    "Desde abril de 2025 el FMI excluye la parte no activada del swap chino. "
    "Desde mayo de 2026 también excluye el swap del Tesoro de EE. UU."
)

VARIABLES = {
    GDP: ("% de variación anual", 2, r"GDP at constant prices"),
    INFLATION: ("%", 1, r"Inflation \(eop\)|CPI inflation \(eop, y/y (?:percent|%) change\)"),
    CURRENT: ("% del PIB", 1, r"Current account balance"),
    FISCAL: ("% del PIB", 1, r"Primary balance|of which: Federal government(?: \(incl\.adjustors\))?"),
    DEBT: ("% del PIB", 1, r"Federal government debt|Total public debt \(federal(?:, % GDP)?\)"),
    TRADE: ("% de variación anual", 1, r"Terms of trade \((?:percent|%) change\)"),
    UNEMPLOYMENT: ("%", 1, r"Unemployment rate \((?:avg, )?(?:percent|%)\)"),
    RESERVES: ("USD miles de millones", 1, r"Gross international reserves \((?:US\$ billions|billions of U\.S\. dollars|bn US\$)\)"),
}

METHODOLOGY = (
    "Cada edición conserva sus proyecciones originales y usa la columna corriente cuando el informe "
    "muestra una comparación. El histórico toma el dato o estimación más reciente de los informes "
    "seleccionados, con tres cifras de 2019 del WEO. Las curvas y métricas usan el punto medio de los "
    "intervalos publicados. Las cifras históricas pueden revisarse."
)

NUMBER = r"-?\d[\d,]*(?:\.\d+)?"
INTERVAL = rf"\[({NUMBER})\s*[-–]\s*({NUMBER})\]"
VALUE = rf"(?:{INTERVAL}|{NUMBER}|…|\.\.\.|---)"
TOKEN = re.compile(VALUE)
REPORT_2022 = "Mar-2022"
WEO = "WEO Oct-2026"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def load_sources(root: Path, manifest: dict, *, download: bool) -> None:
    for source in manifest["sources"] + manifest["supplementarySources"]:
        path = root / source["file"]
        if download and not path.exists() and path.suffix == ".pdf":
            with urlopen(source["url"], timeout=45) as response:
                content = response.read()
            temporary = path.with_suffix(".pdf.download")
            temporary.write_bytes(content)
            if sha256(temporary) != source["sha256"]:
                temporary.unlink()
                raise ValueError(f"SHA-256 inesperado para la descarga {source['url']}.")
            temporary.replace(path)
        if not path.is_file():
            raise ValueError(f"Falta {source['file']}. Ejecuta python scripts/build_data.py --download.")
        if sha256(path) != source["sha256"]:
            raise ValueError(f"SHA-256 inesperado para {source['file']}.")


def read_page(path: Path, page: int, *, text_stream: bool = False) -> str:
    if text_stream:
        return PdfReader(path).pages[page - 1].extract_text()
    with pdfplumber.open(path) as document:
        return document.pages[page - 1].extract_text(x_tolerance=1, y_tolerance=3)


def read_row(text: str, label: str, columns: int, *, occurrence: int = 0) -> list[float | tuple[float, float] | None]:
    match = re.compile(rf"^(?:{label})(?:\s+\d+/)?\s+(.+)$")
    candidates = []
    for line in text.splitlines():
        row = match.fullmatch(line.strip())
        if not row:
            continue
        values = re.sub(r"(?<=\d)\s+(?=\.\d)|(?<=-)\s+(?=\d)", "", row[1])
        if re.fullmatch(rf"{VALUE}(?:\s+{VALUE})*", values):
            candidates.append(values)
    if len(candidates) <= occurrence:
        raise ValueError(f"Fila ausente: {label}")

    # La primera fila federal del SBA es primaria. En 2018 aparece en la página
    # siguiente. La cuenta corriente de 2019 se repite con los mismos valores.
    tokens = list(TOKEN.finditer(candidates[occurrence]))
    if len(tokens) != columns:
        raise ValueError(f"{label}: {len(tokens)} celdas en vez de {columns}: {candidates[occurrence]}")
    values = []
    for token in tokens:
        if token[1] is not None:
            bounds = tuple(float(value.replace(",", "")) for value in token.groups())
            if bounds[0] >= bounds[1]:
                raise ValueError(f"Intervalo inválido en {label}: {bounds}")
            values.append(bounds)
        elif token[0] in {"…", "...", "---"}:
            values.append(None)
        else:
            values.append(float(token[0].replace(",", "")))
    return values


def extract_report(root: Path, source: dict, table: str) -> dict:
    name = source["vintage"]
    pages = {
        page: read_page(root / source["file"], page, text_stream=name == "Ago-2023")
        for page in source["pages"]
    }
    first_page = pages[source["pages"][0]]
    if table not in first_page:
        raise ValueError(f"{name}: falta el encabezado de la tabla en el PDF.")
    actual = source["actualYears"]
    forecast = source["forecastYears"]
    comparisons = set(source["comparisonYears"])
    # En el informe de julio de 2019, las dos columnas de la tercera revisión
    # forman un bloque (2019, 2020) antes del bloque de la revisión corriente.
    if name == "Jul-2019":
        years = actual + source["comparisonYears"] + forecast
    else:
        years = [
            year for year in actual + forecast
            for _ in range(2 if year in comparisons else 1)
        ]
    header = " ".join(map(str, years))
    if not any(" ".join(line.split()) == header for line in first_page.splitlines()):
        raise ValueError(f"{name}: años de la tabla distintos del manifiesto.")
    if not forecast or forecast != list(range(forecast[0], forecast[-1] + 1)):
        raise ValueError(f"{name}: horizonte discontinuo.")

    rows = {}
    for variable, (_, _, label) in VARIABLES.items():
        page_number = source["pages"][0]
        if name == "Jul-2018" and variable in {CURRENT, FISCAL, DEBT, RESERVES}:
            page_number = source["pages"][1]
        try:
            values = read_row(pages[page_number], label, len(years))
        except ValueError as error:
            raise ValueError(f"{name}, pág. {page_number}: {error}") from error
        # Cuando el encabezado repite años, la columna corriente va después.
        rows[variable] = (dict(zip(years, values)), page_number)
    return rows


def add_historical_supplements(root: Path, sources: list[dict], actual: dict, references: dict) -> None:
    source_2022 = next(source for source in sources if source["vintage"] == REPORT_2022)
    pdf = root / source_2022["file"]
    external = read_page(pdf, 15, text_stream=True)
    fiscal = read_page(pdf, 13)
    debt = read_page(pdf, 68, text_stream=True)
    supplements = {
        CURRENT: (15, read_row(external, r"Current account", 3)[0]),
        TRADE: (15, read_row(external, r"Terms of trade \(%chg\)", 3)[0]),
        RESERVES: (15, read_row(external, r"GIR \(US\$bn\)", 3)[0]),
        FISCAL: (13, read_row(fiscal, r"Pr[ i]*mary balance", 4)[0]),
    }
    debt_values = read_row(debt, r"Total Gross Federal Government Debt", 7, occurrence=1)
    for year, value in zip(range(2017, 2020), debt_values[2:5]):
        actual[DEBT][year] = value
        references[DEBT][year] = {"source": REPORT_2022, "page": 68}
    for variable, (page, value) in supplements.items():
        actual[variable][2019] = value
        references[variable][2019] = {"source": REPORT_2022, "page": page}

    weo = load_json(root / "data" / "weo-arg-2019.json")
    for variable, indicator in ((GDP, "NGDP_RPCH"), (INFLATION, "PCPIEPCH"), (UNEMPLOYMENT, "LUR")):
        actual[variable][2019] = weo["series"][indicator]["value"]
        references[variable][2019] = {"source": WEO, "indicator": indicator}


def build_dataset(root: Path, manifest: dict) -> dict:
    actual = {variable: {} for variable in VARIABLES}
    references = {variable: {} for variable in VARIABLES}
    vintages = {}
    sources = manifest["sources"]
    palette = load_json(root / "data" / "vintage_palette.json")
    previous_colors = palette["previous"]
    if sources != sorted(sources, key=lambda source: source["publicationDate"]):
        raise ValueError("Ordena los informes por fecha de publicación.")
    for index, source in enumerate(sources):
        name = source["vintage"]
        if name in vintages:
            raise ValueError(f"Edición duplicada: {name}")
        editions_since = len(sources) - 1 - index
        color = palette["latest"] if editions_since == 0 else previous_colors[(editions_since - 1) % len(previous_colors)]
        rows = extract_report(root, source, manifest["table"])
        forecast = {}
        ranges = {}
        for variable, (values, page) in rows.items():
            for year in source["actualYears"]:
                if year >= 2017 and values[year] is not None:
                    if isinstance(values[year], tuple):
                        raise ValueError(f"Intervalo histórico inesperado: {name}/{variable}/{year}.")
                    actual[variable][year] = values[year]
                    references[variable][year] = {"source": name, "page": page}
            forecast[variable] = {}
            for year in source["forecastYears"]:
                value = values[year]
                if value is None:
                    raise ValueError(f"Proyección ausente: {name}/{variable}/{year}.")
                if isinstance(value, tuple):
                    ranges.setdefault(variable, {})[year] = list(value)
                    value = sum(value) / 2
                forecast[variable][year] = value
        vintages[name] = {
            "color": color,
            "publicationDate": source["publicationDate"],
            "projStart": source["forecastYears"][0],
            "data": forecast,
            "ranges": ranges,
        }

    add_historical_supplements(root, sources, actual, references)
    latest = sources[-1]
    actual_end = latest["forecastYears"][0] - 1
    for variable in VARIABLES:
        if sorted(actual[variable]) != list(range(2017, actual_end + 1)):
            raise ValueError(f"Cobertura histórica incompleta para {variable}.")
    return {
        "meta": {
            "schemaVersion": 2,
            "country": "Argentina",
            "updatedAt": latest["publicationDate"],
            "latestReport": latest["report"],
            "latestVintage": latest["vintage"],
            "actualThrough": actual_end,
            "actualLabel": "Histórico / estimado",
            "actualMethodology": METHODOLOGY,
            "actualSourceByYear": {variable: dict(sorted(series.items())) for variable, series in references.items()},
            "variables": {
                variable: {
                    "label": variable,
                    "unit": unit,
                    "decimals": decimals,
                    "errorUnit": unit if variable == RESERVES else "p.p.",
                    **({"note": RESERVES_NOTE} if variable == RESERVES else {}),
                }
                for variable, (unit, decimals, _) in VARIABLES.items()
            },
        },
        "actual": {variable: dict(sorted(series.items())) for variable, series in actual.items()},
        "vintages": vintages,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Descarga informes faltantes desde sus URL oficiales.")
    args = parser.parse_args()
    try:
        manifest = load_json(ROOT / "data" / "source_manifest.json")
        load_sources(ROOT, manifest, download=args.download)
        dataset = build_dataset(ROOT, manifest)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    (ROOT / "forecasts.json").write_text(
        json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print("Generado: forecasts.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
