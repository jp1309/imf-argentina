import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const root = fileURLToPath(new URL("../", import.meta.url));
const load = async (name) => JSON.parse(await fs.readFile(path.join(root, name), "utf8"));
const data = await load("forecasts.json");
const manifest = await load("data/source_manifest.json");
const { meta, actual, vintages } = data;
const variables = Object.keys(meta.variables);
const vintageNames = Object.keys(vintages);
const workbook = Workbook.create();
const sheets = Object.fromEntries(
  ["Dashboard", "Resumen", "Errores", "Histórico", "Pronósticos", "Fuentes"].map((name) => [name, workbook.worksheets.add(name)])
);

const navy = "#233B50";
const blue = "#336B87";
const rule = "#CADAE3";
const font = "Arial";
const rowNumber = (index) => 6 + index;
const cellRef = (sheet, column, row) => "'" + sheet + "'!" + column + row;
const key = (...parts) => parts.join("|");
const setRows = (sheet, row, col, values) => {
  if (values.length) sheet.getRangeByIndexes(row - 1, col - 1, values.length, values[0].length).values = values;
};
const setFormulas = (sheet, row, col, formulas) => {
  if (formulas.length) sheet.getRangeByIndexes(row - 1, col - 1, formulas.length, formulas[0].length).formulas = formulas;
};

function layout(sheet, title, headers, widths, count) {
  const cols = headers.length;
  sheet.showGridLines = false;
  sheet.getRange("A:A").format.columnWidth = 2.83203125;
  const content = sheet.getRangeByIndexes(1, 1, Math.max(5, count + 4), cols);
  content.format.font = { name: font, size: 10, color: navy };
  content.format.verticalAlignment = "center";
  widths.forEach((width, col) => {
    sheet.getRangeByIndexes(4, col + 1, 1, 1).format.columnWidthPx = width;
  });
  setRows(sheet, 2, 2, [[title], [sheet.name]]);
  sheet.getRange("B2").format.font = { name: font, size: 14, bold: true, color: navy };
  sheet.getRange("B3").format.font = { name: font, size: 10, color: blue };
  sheet.getRangeByIndexes(1, 1, 1, cols).format.borders = { bottom: { style: "thin", color: rule } };
  sheet.getRange("A5").values = [["x"]];
  sheet.getRange("A5").format.font = { name: font, size: 10, color: "#9CAEB9" };
  setRows(sheet, 5, 2, [headers]);
  const header = sheet.getRangeByIndexes(4, 1, 1, cols);
  header.format.fill = "#F2F2F2";
  header.format.horizontalAlignment = "center";
  header.format.font = { name: font, size: 10, bold: true, color: navy };
  sheet.getRangeByIndexes(4, 1, count + 1, cols).format.rowHeight = 14;
  if (count > 18) sheet.freezePanes.freezeRows(5);
}

const historicRows = [];
const historicIndex = new Map();
const forecastRows = [];
const forecastIndex = new Map();
const errors = [];
const errorFormulas = [];
const summaryRows = [];
const summaryFormulas = [];
const summaryIndex = new Map();
const limits = [];

for (const variable of variables) {
  const { unit, errorUnit } = meta.variables[variable];
  for (const [year, value] of Object.entries(actual[variable])) {
    const ref = meta.actualSourceByYear[variable][year];
    historicIndex.set(key(variable, year), rowNumber(historicRows.length));
    historicRows.push([variable, unit, Number(year), value, ref.source, ref.page ?? ref.indicator]);
  }
  for (const [vintage, release] of Object.entries(vintages)) {
    const start = rowNumber(errors.length);
    for (const [year, value] of Object.entries(release.data[variable])) {
      const forecastRow = rowNumber(forecastRows.length);
      const bounds = release.ranges[variable]?.[year];
      forecastIndex.set(key(variable, vintage, year), forecastRow);
      forecastRows.push([variable, unit, vintage, Number(year), bounds ? null : value, bounds?.[0] ?? null, bounds?.[1] ?? null, bounds ? null : value]);
      if (bounds) limits.push(forecastRow);
      const historyRow = historicIndex.get(key(variable, year));
      if (!historyRow || (variable === "Reservas internacionales brutas" && release.publicationDate < "2025-04" && Number(year) >= 2023)) continue;
      const row = rowNumber(errors.length);
      errors.push([variable, errorUnit, vintage, Number(year)]);
      errorFormulas.push([
        "=" + cellRef("Pronósticos", "I", forecastRow),
        "=" + cellRef("Histórico", "E", historyRow),
        "=F" + row + "-G" + row,
        "=ABS(H" + row + ")",
      ]);
    }
    const end = rowNumber(errors.length) - 1;
    const row = rowNumber(summaryRows.length);
    summaryIndex.set(key(variable, vintage), row);
    summaryRows.push([variable, errorUnit, vintage, end < start ? 0 : null]);
    const observed = "'Errores'!H" + start + ":H" + end;
    const absolute = "'Errores'!I" + start + ":I" + end;
    summaryFormulas.push(end < start ? [null, null, null] : [
      "=COUNT(" + observed + ")",
      "=AVERAGE(" + absolute + ")",
      "=AVERAGE(" + observed + ")",
    ]);
  }
}

function populate(sheet, title, headers, widths, rows) {
  layout(sheet, title, headers, widths, rows.length);
  setRows(sheet, 6, 2, rows);
}

populate(sheets["Histórico"], "Argentina | Historia revisada", ["Indicador", "Unidad", "Año", "Valor", "Fuente", "Página PDF / serie"], [244, 148, 58, 88, 130, 130], historicRows);
populate(sheets["Pronósticos"], "Argentina | Proyecciones originales del FMI", ["Indicador", "Unidad", "Vintage", "Año", "Valor puntual", "Límite inferior", "Límite superior", "Valor para curvas"], [244, 148, 92, 58, 105, 110, 110, 130], forecastRows);
populate(sheets["Errores"], "Pronóstico menos histórico revisado", ["Indicador", "Unidad", "Vintage", "Año", "Pronóstico", "Histórico", "Error", "Error absoluto"], [244, 108, 92, 58, 105, 100, 98, 117], errors);
populate(sheets["Resumen"], "Error histórico por edición del FMI", ["Indicador", "Unidad", "Vintage", "N", "Error abs. medio", "Sesgo medio"], [244, 146, 96, 58, 132, 116], summaryRows);
setFormulas(sheets["Errores"], 6, 6, errorFormulas);
setFormulas(sheets["Resumen"], 6, 5, summaryFormulas);
// Conserva el N=0 en las ediciones sin observaciones comparables.
summaryRows.forEach((row, index) => {
  if (row[3] === 0) sheets["Resumen"].getRange("E" + rowNumber(index)).values = [[0]];
});

for (const row of limits) {
  sheets["Pronósticos"].getRange("I" + row).formulas = [["=AVERAGE(G" + row + ":H" + row + ")"]];
}
for (const [name, range] of Object.entries({
  "Histórico": "E6:E" + (5 + historicRows.length),
  "Pronósticos": "F6:I" + (5 + forecastRows.length),
  "Errores": "F6:I" + (5 + errors.length),
  "Resumen": "F6:G" + (5 + summaryRows.length),
})) {
  sheets[name].getRange(range).setNumberFormat("#,##0.0#");
  sheets[name].getRange(range).format.horizontalAlignment = "right";
}

const sources = [...manifest.sources, ...manifest.supplementarySources];
populate(
  sheets.Fuentes, "Fuentes oficiales del FMI",
  ["Edición", "Informe o base de datos", "Publicación", "Página PDF", "Fuente oficial", "Notas de lectura"],
  [110, 300, 88, 88, 112, 710],
  sources.map((source) => [
    source.vintage ?? "WEO Oct-2026", source.report, source.publicationDate,
    source.pages?.join("–") ?? "—", "Abrir en el FMI", source.columnNote,
  ]),
);
sheets.Fuentes.getRange("F6:F" + (5 + sources.length)).format.font = { name: font, size: 10, color: blue, underline: "single" };

const dashboard = sheets.Dashboard;
const latest = meta.latestVintage;
const previous = vintageNames.at(-2);
const firstYear = String(vintages[latest].projStart);
layout(dashboard, "Argentina | Pronósticos del FMI", ["Indicador", "Unidad", previous, latest, "Revisión"], [244, 151, 98, 98, 98], 8);
setRows(dashboard, 6, 2, variables.map((variable) => [variable, meta.variables[variable].unit]));
setFormulas(dashboard, 6, 4, variables.map((variable, index) => {
  const row = rowNumber(index);
  return [previous, latest].map((vintage) => {
    const forecastRow = forecastIndex.get(key(variable, vintage, firstYear));
    return forecastRow ? "=" + cellRef("Pronósticos", "I", forecastRow) : null;
  }).concat("=E" + row + "-D" + row);
}));
dashboard.getRange("D6:F13").setNumberFormat("#,##0.0#");
dashboard.getRange("B14:B17").format.font = { name: font, size: 10, italic: true, color: blue };
setRows(dashboard, 14, 2, [
  ["Proyección para " + firstYear + ". Revisión = " + latest + " menos " + previous + ", en puntos porcentuales o USD miles de millones."],
  ["Las curvas usan el punto medio de los intervalos. La hoja Pronósticos conserva ambos límites."],
  ["Reservas: el FMI excluye la parte no activada del swap chino desde abril de 2025 y el swap del Tesoro de EE. UU. desde mayo de 2026."],
  ["El error de reservas de ediciones anteriores a abril de 2025 se calcula solo hasta 2022 por el cambio de definición."],
]);

function addChart(variable, start, position) {
  const first = 37;
  const yearKeys = [...new Set([
    ...Object.keys(actual[variable]),
    ...Object.keys(vintages[previous].data[variable]),
    ...Object.keys(vintages[latest].data[variable]),
  ])].sort();
  setRows(dashboard, first, start, [["Año", "Histórico / estimado", previous, latest]]);
  setRows(dashboard, first + 1, start, yearKeys.map((year) => [year]));
  setFormulas(dashboard, first + 1, start + 1, yearKeys.map((year) => {
    const row = historicIndex.get(key(variable, year));
    const linked = [previous, latest].map((vintage) => {
      const forecastRow = forecastIndex.get(key(variable, vintage, year));
      return forecastRow ? "=" + cellRef("Pronósticos", "I", forecastRow) : null;
    });
    return [row ? "=" + cellRef("Histórico", "E", row) : null, ...linked];
  }));
  const range = dashboard.getRangeByIndexes(first - 1, start - 1, yearKeys.length + 1, 4);
  range.format.font = { name: font, size: 10, color: navy };
  const chart = dashboard.charts.add("line", range);
  chart.setPosition(...position);
  chart.title = variable + (variable === "PIB real" ? " (variación anual, %)" : " (%)");
  chart.titleTextStyle.fontSize = 13;
  chart.titleTextStyle.typeface = font;
  chart.legend = { position: "top", textStyle: { typeface: font, fontSize: 10 } };
  chart.xAxis = { axisType: "textAxis", tickLabelInterval: 2, textStyle: { typeface: font, fontSize: 9 } };
  chart.yAxis = { numberFormatCode: "0", numberFormatSourceLinked: false, textStyle: { typeface: font, fontSize: 9 } };
  chart.series.items.forEach((series, index) => {
    series.line = {
      fill: [navy, vintages[previous].color, vintages[latest].color][index],
      style: index ? "dashed" : "solid",
      width: index === 2 ? 3.5 : 2,
    };
  });
}

addChart("PIB real", 2, ["B19", "F34"]);
addChart("Inflación a fin de año", 7, ["G19", "N34"]);

workbook.recalculate();
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(path.join(root, "data", "IMF_Argentina_Real_vs_Pronosticos.xlsx"));
if (process.env.IMF_PREVIEWS_DIR) {
  const previewDir = process.env.IMF_PREVIEWS_DIR;
  await fs.mkdir(previewDir, { recursive: true });
  for (const [name, range] of Object.entries({
    Dashboard: "A1:N35", "Histórico": "A1:G19", "Pronósticos": "A1:I19",
    "Errores": "A1:I19", "Resumen": "A1:G19", "Fuentes": "A1:G15",
  })) {
    const preview = await workbook.render({ sheetName: name, range, format: "png" });
    await fs.writeFile(path.join(previewDir, name + ".png"), new Uint8Array(await preview.arrayBuffer()));
  }
}
