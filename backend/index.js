
const express = require("express");
const cors = require("cors");
const fs = require("fs");
const path = require("path");
const { parse } = require("csv-parse/sync");

const app = express();
const PORT = 5000;

app.use(cors());
app.use(express.json());

const CSV_PATH = path.join(
  __dirname,
  "../model_training/AT-TERF/data/at_terf_complete_output.csv"
);

function loadData() {
  if (!fs.existsSync(CSV_PATH)) {
    throw new Error(`CSV file not found: ${CSV_PATH}`);
  }

  return parse(fs.readFileSync(CSV_PATH, "utf8"), {
    columns: true,
    skip_empty_lines: true,
    trim: true,
    cast: true
  });
}

app.get("/api/health", (req, res) => {
  res.json({
    status: "running",
    message: "AT-TERF backend is connected"
  });
});

app.get("/api/records", (req, res) => {
  try {
    const records = loadData();
    res.json({ total: records.length, records });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

app.get("/api/summary", (req, res) => {
  try {
    const records = loadData();

    const countBy = (field) =>
      records.reduce((result, row) => {
        const key = row[field] ?? "UNKNOWN";
        result[key] = (result[key] || 0) + 1;
        return result;
      }, {});

    res.json({
      totalObservations: records.length,
      totalNodes: new Set(records.map(row => row.Node_ID)).size,
      totalClusters: new Set(records.map(row => row.Cluster_ID)).size,
      securityStates: countBy("Security_State"),
      lifecycleActions: countBy("Lifecycle_Action"),
      neighborVerification: countBy("Neighbor_Verification")
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

app.listen(PORT, () => {
  console.log(`AT-TERF backend running at http://localhost:${PORT}`);
});
