import fs from "node:fs";
import path from "node:path";
import dotenv from "dotenv";
import pg from "pg";

dotenv.config({ path: path.resolve(process.cwd(), ".env.local") });
dotenv.config({ path: path.resolve(process.cwd(), ".env") });

const { Client } = pg;

function parseCsvLine(line) {
  const out = [];
  let cur = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === "," && !inQuotes) {
      out.push(cur);
      cur = "";
    } else {
      cur += ch;
    }
  }
  out.push(cur);
  return out;
}

function readCsv(filePath) {
  const raw = fs.readFileSync(filePath, "utf-8").trim();
  const lines = raw.split(/\r?\n/);
  const headers = parseCsvLine(lines[0]);
  return lines.slice(1).filter(Boolean).map((line) => {
    const vals = parseCsvLine(line);
    const row = {};
    headers.forEach((h, idx) => {
      row[h] = vals[idx] ?? "";
    });
    return row;
  });
}

async function main() {
  const dsn = process.env.DATABASE_URL_UNPOOLED || process.env.DATABASE_URL;
  if (!dsn) {
    throw new Error("Missing DATABASE_URL_UNPOOLED / DATABASE_URL in .env.local");
  }

  const client = new Client({ connectionString: dsn });
  await client.connect();

  try {
    const schemaPath = path.resolve(process.cwd(), "sql", "init_db.sql");
    const schemaSql = fs.readFileSync(schemaPath, "utf-8");
    await client.query(schemaSql);
    console.log("Applied schema from sql/init_db.sql");

    const nodesPath = path.resolve(process.cwd(), "data", "processed", "graph_nodes_phase2.csv");
    const rows = readCsv(nodesPath);

    const batchSize = 250;
    await client.query("BEGIN");
    for (let start = 0; start < rows.length; start += batchSize) {
      const chunk = rows.slice(start, start + batchSize);
      const values = [];
      const placeholders = chunk.map((r, idx) => {
        const base = idx * 17;
        const isFocal = String(r.is_focal_network).toLowerCase() === "true";
        values.push(
          r.uid,
          r.city || "",
          r.state || "",
          r.country || "",
          r.iso3 || "",
          r.region || "",
          Number.parseFloat(r.latitude) || 0,
          Number.parseFloat(r.longitude) || 0,
          r.plant_type || "",
          r.process_family || "",
          r.supply_chain_tier || "",
          Number.parseFloat(r.capacity_mtpa) || 0,
          Number.parseFloat(r.hourly_margin_cr) || 0,
          isFocal,
          Number.parseFloat(r.pagerank_score) || 0,
          Number.parseFloat(r.betweenness_score) || 0,
          r.key_raw_materials || "",
        );
        const cols = Array.from({ length: 17 }, (_, c) => `$${base + c + 1}`);
        return `(${cols.join(", ")})`;
      });

      const batchSql = `
        INSERT INTO dim_plants (
          uid, city, state, country, iso3, region, latitude, longitude,
          plant_type, process_family, supply_chain_tier, capacity_mtpa,
          hourly_margin_cr, is_focal_network, pagerank_score,
          betweenness_score, key_raw_materials
        ) VALUES ${placeholders.join(", ")}
        ON CONFLICT (uid) DO UPDATE SET
          capacity_mtpa = EXCLUDED.capacity_mtpa,
          hourly_margin_cr = EXCLUDED.hourly_margin_cr,
          is_focal_network = EXCLUDED.is_focal_network,
          pagerank_score = EXCLUDED.pagerank_score,
          betweenness_score = EXCLUDED.betweenness_score,
          key_raw_materials = EXCLUDED.key_raw_materials;
      `;
      await client.query(batchSql, values);
    }
    await client.query("COMMIT");

    const countRes = await client.query("SELECT COUNT(*)::int AS total FROM dim_plants");
    console.log(`Seeded dim_plants: ${countRes.rows[0].total} rows in Neon.`);
  } catch (err) {
    await client.query("ROLLBACK").catch(() => {});
    throw err;
  } finally {
    await client.end();
  }
}

main().catch((err) => {
  console.error("Neon seed failed:", err);
  process.exit(1);
});
