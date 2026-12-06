# GraphChain Steel

**GraphChain Steel** — *Steel supply chain resilience through real-time graph risk scoring and safety-stock ROI management.*

## Description

GraphChain Steel is an end-to-end supply chain digital twin combining **geospatial network modeling**, **Graph Attention Networks (GAT)**, **real-time event streaming**, **Neon Lakebase Postgres**, and a **Next.js executive dashboard** to quantify 72-hour disruption risk, moisture-driven fuel penalties, and `+5`-day safety-stock buffer ROI across the global steel value chain.

---

## Architecture Overview

```
Raw Steel Plant Data (Excel)
        │
        ▼
[Phase 1] Node Cleaning & Process Enrichment (src/phase1_clean_nodes.py)
        │  → 1,598 plants, 0 nulls, process_family & key_raw_materials
        ▼
[Phase 2] Multi-Modal Graph & Centrality (src/phase2_build_graph.py)
        │  → 1,610 nodes (plants, hubs, ports, straits) | 1,662 Sea/Rail/Road edges
        ▼
[Phase 3] 365-Day Telemetry Simulation (historical_telemetry_365d.csv)
        │  → 42,705 edge-day observations (monsoon, delays, moisture, buffer days)
        ▼
[Phase 4] 2-Layer Multi-Head GAT Training (src/phase4_train_gat.py)
        │  → models/steel_gat_model.pt (72h Disruption MAE: 0.0389 | Fuel MAE: 0.0458 kg/t)
        ▼
[Phase 5 & 6] Live Scoring, Buffer ROI & Executive Twin
        ├── Local Streaming: Apache Kafka (KRaft) + PostgreSQL 16 + Power BI Desktop
        └── Cloud Web App:   Next.js 16 (App Router) + Neon Postgres + Upstash QStash
```

---

## Network Visualizations

### Global Multi-Modal Supply Chain Network
Models cross-border `SUPPLIES` corridors (coking coal from Australia & Mozambique, high-grade iron ore from Brazil, ferroalloys/scrap) routed through maritime **Ports** (`Gladstone`, `Beira`, `Tubarao`, `Hazira`, `Paradip`, `Visakhapatnam`) and **Chokepoints** (`Strait of Malacca`, `Cape of Good Hope`), alongside regional `FEEDS_INTO` BOM links across **Sea**, **Rail**, and **Road**.

![Global Steel Supply Chain Network](data/processed/phase2_map_global.png)

### India Local & Regional Supply Corridor (Indian-Standard Boundary)
Zoomed WGS84 view using the official composite boundary of India (`EPSG:4326`), highlighting domestic iron ore corridors, coastal pellet movements, and focal integrated/downstream facilities.

![India Local Steel Supply Network](data/processed/phase2_map_local_india.png)

> Interactive hoverable versions (`Scattergeo` with node and edge-midpoint tooltips for `corridor_id`, `transport_mode`, `duration_days`, `cost_per_ton`, `delay_days`, and `bom_ratio`) are generated at `data/processed/phase2_interactive_world_map.html` and `data/processed/phase2_map_local_india.html` and embedded directly in the Next.js web app.

---

## Why Graph ML? (Role of the Graph Attention Network)

Traditional tabular risk models treat each steel plant as an isolated row, missing how disruptions cascade across tiers:

1. **Multi-Hop Shock Propagation**: A delay at `PORT_GLADSTONE` or congestion in the `STR_MALACCA` chokepoint propagates downstream along `SUPPLIES` and `FEEDS_INTO` edges to blast furnaces and finishing mills.
2. **Attention-Weighted Neighbor Aggregation (`GATConv`)**: The 2-layer multi-head GAT (`4` attention heads in layer 1, `2` in layer 2) dynamically weights incoming neighbor states—learning which upstream suppliers, raw materials, and BOM dependencies drive risk for each facility.
3. **Structural + Dynamic Feature Fusion**: Combines static topology (`log1p(capacity_mtpa)`, `hourly_margin_cr`, `pagerank_score`, `betweenness_score`, `supply_chain_tier`, `is_focal_network`) with BOM-weighted incoming telemetry (`delay_days`, `moisture_pct`, `buffer_days_remaining`, `is_monsoon`).
4. **Counterfactual Safety-Stock ROI**: By running a second forward pass with `+5` days of buffer inventory (`buffer_days_remaining + 5.0`), the twin quantifies:
   - `protected_margin_cr = hourly_margin_cr × 72 × max(0, P_baseline - P_buffered)`
   - `net_roi_cr = protected_margin_cr - holding_cost_cr`

### Observed Model Performance (Held-Out Days 293–365)
| Target | Validation MSE | Validation MAE |
| --- | --- | --- |
| `disruption_prob_72h` | `0.00269` | `0.0389` |
| `fuel_penalty_kg_t` | `0.0588` | `0.0458 kg/t` |

---

## Tech Stack

- **Data & Graph Engineering**: Python, `pandas`, `numpy`, `openpyxl`, `networkx`
- **Geospatial & Interactive Maps**: `geopandas`, `geodatasets`, `matplotlib`, `seaborn`, `plotly`
- **Graph Deep Learning**: `PyTorch` (`2.13+`), `PyTorch Geometric` (`GATConv`) + state-dict-compatible pure-PyTorch fallback
- **Streaming & Local Infra**: Apache Kafka (`3.7.1` KRaft), `confluent-kafka`, PostgreSQL 16, Docker Compose
- **Cloud Database & Serverless**: **Neon Lakebase Postgres** (`@neondatabase/serverless`, `pg`), Upstash QStash (`CRON_SECRET`-protected ticks)
- **Web App & BI**: Next.js `16.5` (App Router, TypeScript), React `19`, Power BI Desktop

---

## Project Structure

```text
├── app/
│   ├── api/
│   │   ├── dashboard/route.ts      # Filtered KPIs, trend series, at-risk plants & events
│   │   └── stream-tick/route.ts    # CRON_SECRET-protected telemetry scorer + QStash hook
│   ├── layout.tsx
│   └── page.tsx                    # 3-tab executive dashboard + Power BI slicers + What-If ROI
├── data/
│   ├── raw/                        # Raw SFI Excel dataset & india_composite.geojson
│   └── processed/                  # Enriched nodes, multi-modal edges, 365d telemetry, maps
├── lib/db.ts                       # Pooled Neon serverless Postgres client
├── models/steel_gat_model.pt       # Trained 2-layer multi-head GAT checkpoint
├── public/maps/                    # Interactive Plotly HTML maps served by Next.js
├── scripts/seed_neon.mjs           # Applies sql/init_db.sql & batch-upserts dim_plants
├── sql/init_db.sql                 # dim_plants, fact_live_risk, fact_buffer_roi schema
├── src/
│   ├── phase1_clean_nodes.py       # Clean & enrich steel plant nodes
│   ├── phase2_build_graph.py       # Build multi-modal graph + PageRank/Betweenness
│   ├── phase2_plot_map_graph.py    # Generate WGS84 PNG & interactive Plotly HTML maps
│   ├── phase4_train_gat.py         # Train & evaluate 2-layer GAT model
│   ├── phase5_kafka_producer.py    # Stream telemetry + shock injection to Kafka
│   └── phase5_kafka_consumer.py    # Score Kafka events with GAT & write to PostgreSQL
├── docker-compose.yml              # Local Kafka (KRaft) + PostgreSQL 16
├── neon.ts                         # Neon branch & Postgres service policy
└── requirements.txt                # Python dependencies
```

---

## Quick Start

### 1. Python Pipeline (Phases 1–4)
```bash
pip install -r requirements.txt
python src/phase1_clean_nodes.py
python src/phase2_build_graph.py
python src/phase2_plot_map_graph.py
python src/phase4_train_gat.py
```

### 2. Next.js + Neon Postgres Web App (Vercel-Ready)
```bash
npm install
neon env pull                  # Populates .env.local with Neon DATABASE_URL
npm run seed:neon              # Applies sql/init_db.sql & seeds 1,610 nodes
npm run build && npm run start
```

### 3. Local Kafka + PostgreSQL Streaming (Optional)
```bash
docker compose up -d
python src/phase5_kafka_consumer.py
python src/phase5_kafka_producer.py --interval 2.0 --shock-prob 0.1
```
