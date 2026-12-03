"""Añade los enlaces nativos a las fuentes del libro exportado."""

from __future__ import annotations

import posixpath
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from build_data import ROOT, load_json

SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOCUMENT_RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
ET.register_namespace("", SHEET_NS)
ET.register_namespace("r", DOCUMENT_RELS)


def link_sources(path: Path, urls: list[str]) -> None:
    temporary = path.with_suffix(".tmp.xlsx")
    with ZipFile(path) as original, ZipFile(temporary, "w", ZIP_DEFLATED) as output:
        workbook = ET.fromstring(original.read("xl/workbook.xml"))
        calculation = workbook.find(f"{{{SHEET_NS}}}calcPr")
        if calculation is None:
            calculation = ET.SubElement(workbook, f"{{{SHEET_NS}}}calcPr")
        calculation.attrib.update(calcMode="autoNoTable", iterate="1", iterateCount="100", iterateDelta="0.001")
        source_sheet = next(sheet for sheet in workbook.findall(".//{*}sheet") if sheet.attrib["name"] == "Fuentes")
        workbook_rels = ET.fromstring(original.read("xl/_rels/workbook.xml.rels"))
        source_id = source_sheet.attrib[f"{{{DOCUMENT_RELS}}}id"]
        target = next(rel.attrib["Target"] for rel in workbook_rels if rel.attrib["Id"] == source_id)
        sheet_file = target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target)
        directory, filename = posixpath.split(sheet_file)
        rels_file = posixpath.join(directory, "_rels", filename + ".rels")
        sheet = ET.fromstring(original.read(sheet_file))
        links = sheet.find(f"{{{SHEET_NS}}}hyperlinks")
        if links is None:
            links = ET.Element(f"{{{SHEET_NS}}}hyperlinks")
            last_prior = max(
                index for index, element in enumerate(sheet)
                if element.tag.rsplit("}", 1)[-1] in {
                    "sheetData", "sheetProtection", "autoFilter", "mergeCells", "conditionalFormatting", "dataValidations"
                }
            )
            sheet.insert(last_prior + 1, links)
        if rels_file in original.namelist():
            rels = ET.fromstring(original.read(rels_file))
        else:
            rels = ET.Element(f"{{{PACKAGE_RELS}}}Relationships")
        for row, url in enumerate(urls, start=6):
            relation = f"imfSource{row}"
            if any(element.attrib.get("Id") == relation for element in rels):
                continue
            ET.SubElement(links, f"{{{SHEET_NS}}}hyperlink", {
                "ref": f"F{row}", f"{{{DOCUMENT_RELS}}}id": relation,
            })
            ET.SubElement(rels, f"{{{PACKAGE_RELS}}}Relationship", {
                "Id": relation, "Type": DOCUMENT_RELS + "/hyperlink",
                "Target": url, "TargetMode": "External",
            })
        for item in original.infolist():
            if item.filename not in {"xl/workbook.xml", sheet_file, rels_file}:
                output.writestr(item, original.read(item))
        output.writestr("xl/workbook.xml", ET.tostring(workbook, encoding="utf-8"))
        output.writestr(sheet_file, ET.tostring(sheet, encoding="utf-8"))
        output.writestr(rels_file, ET.tostring(rels, encoding="utf-8"))
    temporary.replace(path)


if __name__ == "__main__":
    manifest = load_json(ROOT / "data" / "source_manifest.json")
    urls = [
        f"{source['url']}#page={source['pages'][0]}" if source.get("pages") else source["url"]
        for source in manifest["sources"] + manifest["supplementarySources"]
    ]
    link_sources(ROOT / "data" / "IMF_Argentina_Real_vs_Pronosticos.xlsx", urls)
