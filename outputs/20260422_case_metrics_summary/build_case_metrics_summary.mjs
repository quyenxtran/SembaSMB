import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const repoRoot = process.cwd();
const outputDir = path.join(repoRoot, "outputs", "20260422_case_metrics_summary");
const xlsxPath = path.join(outputDir, "kraton_case_metrics_summary.xlsx");
const csvPath = path.join(outputDir, "kraton_case_metrics_summary.csv");
const metricsPreviewPath = path.join(outputDir, "kraton_case_metrics_summary_metrics_preview.png");
const setupPreviewPath = path.join(outputDir, "kraton_case_metrics_summary_setup_preview.png");

const rows = [
  {
    case_id: "Base",
    nc: "(2, 2, 2, 2)",
    F1_mL_min: 2.2,
    Fdes_mL_min: 1.3,
    Fex_mL_min: 0.9,
    Ffeed_mL_min: 1.4,
    Fraf_mL_min: 1.8,
    tstep_min: 9.4,
    purity_ex_meoh_free: 0.0622,
    recovery_ex_GA: 0.857587,
    recovery_ex_MA: 0.611161,
    productivity_ex_ga_ma: 0.005318,
    min_slack: -0.7878,
    feasible: false,
    hotspot_zone: 3,
    hotspot_column: 6,
    hotspot_max_S: 0.408754,
    hotspot_time_min: 0.0,
  },
  {
    case_id: "A",
    nc: "(1, 2, 2, 3)",
    F1_mL_min: 2.4,
    Fdes_mL_min: 1.2,
    Fex_mL_min: 0.9,
    Ffeed_mL_min: 1.3,
    Fraf_mL_min: 1.6,
    tstep_min: 9.4,
    purity_ex_meoh_free: 0.70079,
    recovery_ex_GA: 0.845596,
    recovery_ex_MA: 0.766873,
    productivity_ex_ga_ma: 0.005297,
    min_slack: -0.14921,
    feasible: false,
    hotspot_zone: 4,
    hotspot_column: 6,
    hotspot_max_S: 0.411012,
    hotspot_time_min: 0.0,
  },
  {
    case_id: "B",
    nc: "(1, 2, 3, 2)",
    F1_mL_min: 3.6,
    Fdes_mL_min: 2.0,
    Fex_mL_min: 1.9,
    Ffeed_mL_min: 2.4,
    Fraf_mL_min: 2.5,
    tstep_min: 8.0,
    purity_ex_meoh_free: 0.168465,
    recovery_ex_GA: 0.97381,
    recovery_ex_MA: 0.907326,
    productivity_ex_ga_ma: 0.011377,
    min_slack: -0.681535,
    feasible: false,
    hotspot_zone: 4,
    hotspot_column: 8,
    hotspot_max_S: 0.411712,
    hotspot_time_min: 3.733336,
  },
];

const setupHeaders = [
  "Case",
  "nc",
  "F1 (mL/min)",
  "Fdes (mL/min)",
  "Fex (mL/min)",
  "Ffeed (mL/min)",
  "Fraf (mL/min)",
  "tstep (min)",
];

const metricHeaders = [
  "Case",
  "Purity ex (MeOH-free)",
  "Recovery ex GA",
  "Recovery ex MA",
  "Productivity ex GA+MA",
  "Min slack",
  "Feasible",
  "Hotspot zone",
  "Hotspot column",
  "Hotspot max S",
  "Hotspot time (min)",
];

function toCsvValue(value) {
  if (typeof value === "boolean") {
    return value ? "TRUE" : "FALSE";
  }
  const text = String(value);
  return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

const workbook = Workbook.create();
const metricsSheet = workbook.worksheets.add("Nominal Metrics");
const setupSheet = workbook.worksheets.add("Case Setup");
metricsSheet.showGridLines = false;
setupSheet.showGridLines = false;

function formatTitleBlock(sheet, lastColumn, title, subtitle, note) {
  sheet.getRange(`A1:${lastColumn}1`).merge();
  sheet.getRange("A1").values = [[title]];
  sheet.getRange(`A2:${lastColumn}2`).merge();
  sheet.getRange("A2").values = [[subtitle]];
  sheet.getRange(`A3:${lastColumn}3`).merge();
  sheet.getRange("A3").values = [[note]];

  sheet.getRange(`A1:${lastColumn}1`).format = {
  fill: "#16324F",
  font: { bold: true, color: "#FFFFFF", size: 16 },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  };
  sheet.getRange(`A2:${lastColumn}3`).format = {
  fill: "#EAF2F8",
  font: { color: "#1F2937", italic: true, size: 10 },
  horizontalAlignment: "left",
  verticalAlignment: "center",
  wrapText: true,
  };
  sheet.getRange(`A1:${lastColumn}3`).format.rowHeight = 24;
}

function formatHeaderRow(sheet, range) {
  sheet.getRange(range).format = {
  fill: "#2F6B8A",
  font: { bold: true, color: "#FFFFFF", size: 10 },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
  };
}

formatTitleBlock(
  metricsSheet,
  "K",
  "Kraton SMB Nominal Metrics",
  "Base, A, and B nominal outputs from the precipitation notebook.",
  "Feasible/min slack reflect the notebook purity-recovery constraints; hotspot max S is the modeled salt supersaturation/activity index peak."
);
formatTitleBlock(
  setupSheet,
  "H",
  "Kraton SMB Case Setup",
  "Nominal column layout and flow settings for the Base, A, and B cases.",
  "All flow rates are in mL/min and the switching time is reported as tstep in minutes."
);

metricsSheet.getRange("A5:K5").values = [metricHeaders];
setupSheet.getRange("A5:H5").values = [setupHeaders];
formatHeaderRow(metricsSheet, "A5:K5");
formatHeaderRow(setupSheet, "A5:H5");

const metricData = rows.map((row) => [
  row.case_id,
  row.purity_ex_meoh_free,
  row.recovery_ex_GA,
  row.recovery_ex_MA,
  row.productivity_ex_ga_ma,
  row.min_slack,
  row.feasible ? "TRUE" : "FALSE",
  row.hotspot_zone,
  row.hotspot_column,
  row.hotspot_max_S,
  row.hotspot_time_min,
]);

const setupData = rows.map((row) => [
  row.case_id,
  row.nc,
  row.F1_mL_min,
  row.Fdes_mL_min,
  row.Fex_mL_min,
  row.Ffeed_mL_min,
  row.Fraf_mL_min,
  row.tstep_min,
]);

metricsSheet.getRange(`A6:K${5 + metricData.length}`).values = metricData;
setupSheet.getRange(`A6:H${5 + setupData.length}`).values = setupData;

metricsSheet.getRange(`A6:K${5 + metricData.length}`).format = {
  verticalAlignment: "center",
  horizontalAlignment: "center",
  rowHeight: 22,
};
setupSheet.getRange(`A6:H${5 + setupData.length}`).format = {
  verticalAlignment: "center",
  horizontalAlignment: "center",
  rowHeight: 22,
};

metricsSheet.getRange("A6:A8").format.horizontalAlignment = "left";
setupSheet.getRange("A6:B8").format.horizontalAlignment = "left";

metricsSheet.getRange("B6:F8").format.numberFormat = "0.000000";
metricsSheet.getRange("H6:I8").format.numberFormat = "0";
metricsSheet.getRange("J6:K8").format.numberFormat = "0.000000";
setupSheet.getRange("C6:H8").format.numberFormat = "0.0";

metricsSheet.getRange("A5:K8").format.borders = {
  top: { color: "#C7D5E0", style: "thin" },
  bottom: { color: "#C7D5E0", style: "thin" },
  left: { color: "#C7D5E0", style: "thin" },
  right: { color: "#C7D5E0", style: "thin" },
  insideHorizontal: { color: "#DEE8F0", style: "thin" },
  insideVertical: { color: "#DEE8F0", style: "thin" },
};
setupSheet.getRange("A5:H8").format.borders = {
  top: { color: "#C7D5E0", style: "thin" },
  bottom: { color: "#C7D5E0", style: "thin" },
  left: { color: "#C7D5E0", style: "thin" },
  right: { color: "#C7D5E0", style: "thin" },
  insideHorizontal: { color: "#DEE8F0", style: "thin" },
  insideVertical: { color: "#DEE8F0", style: "thin" },
};

metricsSheet.getRange("A6:K8").conditionalFormats.add("expression", {
  formula: "=$G6=\"FALSE\"",
  format: { fill: "#FCE8E6" },
});

const metricsTable = metricsSheet.tables.add("A5:K8", true, "KratonNominalMetrics");
metricsTable.style = "TableStyleMedium2";
const setupTable = setupSheet.tables.add("A5:H8", true, "KratonCaseSetup");
setupTable.style = "TableStyleMedium2";

metricsSheet.frozenPane = { rows: 5, columns: 1 };
setupSheet.frozenPane = { rows: 5, columns: 1 };

const metricWidths = {
  A: 85,
  B: 120,
  C: 105,
  D: 105,
  E: 135,
  F: 90,
  G: 75,
  H: 85,
  I: 100,
  J: 95,
  K: 110,
};

const setupWidths = {
  A: 85,
  B: 110,
  C: 90,
  D: 95,
  E: 90,
  F: 100,
  G: 95,
  H: 90,
};

for (const [column, width] of Object.entries(metricWidths)) {
  metricsSheet.getRange(`${column}:${column}`).format.columnWidth = width;
}
for (const [column, width] of Object.entries(setupWidths)) {
  setupSheet.getRange(`${column}:${column}`).format.columnWidth = width;
}

metricsSheet.getRange("A5:K8").format.rowHeight = 24;
setupSheet.getRange("A5:H8").format.rowHeight = 24;

await fs.mkdir(outputDir, { recursive: true });
const csvLines = [
  metricHeaders.join(","),
  ...metricData.map((row) => row.map(toCsvValue).join(",")),
];
await fs.writeFile(csvPath, `${csvLines.join("\n")}\n`, "utf8");

const metricsPreview = await workbook.render({
  sheetName: "Nominal Metrics",
  autoCrop: "all",
  scale: 1,
  format: "png",
});
await fs.writeFile(metricsPreviewPath, new Uint8Array(await metricsPreview.arrayBuffer()));

const setupPreview = await workbook.render({
  sheetName: "Case Setup",
  autoCrop: "all",
  scale: 1,
  format: "png",
});
await fs.writeFile(setupPreviewPath, new Uint8Array(await setupPreview.arrayBuffer()));

const exported = await SpreadsheetFile.exportXlsx(workbook);
await exported.save(xlsxPath);

console.log(JSON.stringify({ xlsxPath, csvPath, metricsPreviewPath, setupPreviewPath }, null, 2));
