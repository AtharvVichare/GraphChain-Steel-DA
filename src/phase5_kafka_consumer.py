"""Phase 5: Kafka consumer running GAT inference + buffer ROI and writing to PostgreSQL.

Run check:
1. Start services: docker compose up -d
2. Run consumer:  python src/phase5_kafka_consumer.py
3. Run producer:  python src/phase5_kafka_producer.py --interval 2.0
4. Verify DB:     docker exec -it steel_twin_postgres psql -U steel_user -d steel_twin -c "SELECT COUNT(*) FROM fact_live_risk;"
"""

import os

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
import torch
from confluent_kafka import Consumer, KafkaError
from confluent_kafka.admin import AdminClient, NewTopic

from phase4_train_gat import SteelSupplyGAT, TIER_CODE_MAP

BASE_DIR = Path(__file__).resolve().parent.parent
NODES_PATH = BASE_DIR / "data" / "processed" / "graph_nodes_phase2.csv"
EDGES_PATH = BASE_DIR / "data" / "processed" / "graph_edges_phase2.csv"
MODEL_PATH = BASE_DIR / "models" / "steel_gat_model.pt"
SQL_INIT_PATH = BASE_DIR / "sql" / "init_db.sql"

DEFAULT_PG_DSN = "postgresql://steel_user:steel_pass@localhost:5433/steel_twin"
BUFFER_ADD_DAYS = 5.0
DAILY_HOLDING_COST_CR_PER_MTPA = 0.00018


def seed_dim_plants(conn, nodes_df: pd.DataFrame) -> None:
    """Create schema if needed and upsert graph_nodes_phase2.csv into dim_plants."""
    if SQL_INIT_PATH.exists():
        with conn.cursor() as cur:
            cur.execute(SQL_INIT_PATH.read_text(encoding="utf-8"))
        conn.commit()

    rows = [
        (
            str(r["uid"]),
            str(r.get("city", "")),
            str(r.get("state", "")),
            str(r.get("country", "")),
            str(r.get("iso3", "")),
            str(r.get("region", "")),
            float(r["latitude"]),
            float(r["longitude"]),
            str(r.get("plant_type", "")),
            str(r.get("process_family", "")),
            str(r.get("supply_chain_tier", "")),
            float(r.get("capacity_mtpa", 0.0) or 0.0),
            float(r.get("hourly_margin_cr", 0.0) or 0.0),
            bool(r.get("is_focal_network", False)),
            float(r.get("pagerank_score", 0.0) or 0.0),
            float(r.get("betweenness_score", 0.0) or 0.0),
            str(r.get("key_raw_materials", "")),
        )
        for _, r in nodes_df.iterrows()
    ]

    sql = """
        INSERT INTO dim_plants (
            uid, city, state, country, iso3, region, latitude, longitude,
            plant_type, process_family, supply_chain_tier, capacity_mtpa,
            hourly_margin_cr, is_focal_network, pagerank_score,
            betweenness_score, key_raw_materials
        ) VALUES %s
        ON CONFLICT (uid) DO UPDATE SET
            capacity_mtpa = EXCLUDED.capacity_mtpa,
            hourly_margin_cr = EXCLUDED.hourly_margin_cr,
            pagerank_score = EXCLUDED.pagerank_score,
            betweenness_score = EXCLUDED.betweenness_score;
    """
    with conn.cursor() as cur:
        execute_values(cur, sql, rows)
    conn.commit()
    print(f"Seeded {len(rows)} rows into dim_plants.")


def _load_graph_and_model(nodes_path: Path, edges_path: Path, model_path: Path):
    """Load graph structure, static features, and trained GAT checkpoint."""
    nodes_df = pd.read_csv(nodes_path)
    edges_df = pd.read_csv(edges_path)
    ckpt = torch.load(model_path, map_location="cpu", weights_only=False)

    uid_to_idx = ckpt["uid_to_idx"]
    valid_edges = edges_df[edges_df["src"].isin(uid_to_idx) & edges_df["dst"].isin(uid_to_idx)]
    src_idx = valid_edges["src"].map(uid_to_idx).to_numpy(dtype=np.int64)
    dst_idx = valid_edges["dst"].map(uid_to_idx).to_numpy(dtype=np.int64)
    edge_index = torch.tensor(np.vstack([src_idx, dst_idx]), dtype=torch.long)

    n_nodes = len(nodes_df)
    cap_log = np.log1p(pd.to_numeric(nodes_df["capacity_mtpa"], errors="coerce").fillna(0.0).to_numpy())
    margin = pd.to_numeric(nodes_df["hourly_margin_cr"], errors="coerce").fillna(0.0).to_numpy()
    pr = pd.to_numeric(nodes_df["pagerank_score"], errors="coerce").fillna(0.0).to_numpy()
    bt = pd.to_numeric(nodes_df["betweenness_score"], errors="coerce").fillna(0.0).to_numpy()
    is_focal = nodes_df["is_focal_network"].astype(float).to_numpy() if "is_focal_network" in nodes_df.columns else np.zeros(n_nodes)
    tier_code = nodes_df["supply_chain_tier"].map(TIER_CODE_MAP).fillna(6.0).to_numpy()

    base_x = np.zeros((n_nodes, int(ckpt["in_channels"])), dtype=np.float32)
    base_x[:, :6] = np.column_stack([cap_log, margin, pr, bt, is_focal, tier_code]).astype(np.float32)

    model = SteelSupplyGAT(
        in_channels=int(ckpt["in_channels"]),
        hidden_channels=int(ckpt["hidden_channels"]),
        heads=int(ckpt["heads"]),
        dropout=0.0,
    )
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    meta = {
        "feat_mean": np.asarray(ckpt["feat_mean"], dtype=np.float32),
        "feat_std": np.asarray(ckpt["feat_std"], dtype=np.float32),
        "target_scale": torch.tensor(ckpt["target_scale"], dtype=torch.float32),
        "uid_to_idx": uid_to_idx,
        "plant_info": nodes_df.set_index("uid")[["capacity_mtpa", "hourly_margin_cr"]].to_dict("index"),
    }
    return nodes_df, base_x, edge_index, model, meta


@torch.no_grad()
def run_inference_and_roi(
    event: dict,
    x_state: np.ndarray,
    edge_index: torch.Tensor,
    model: SteelSupplyGAT,
    meta: dict,
) -> tuple[float, float, float, float, float, float, float]:
    """Update node features for event, run GAT + +5d buffer counterfactual, return metrics."""
    dst = event["dst"]
    idx = meta["uid_to_idx"][dst]

    x_state[idx, 6] = float(event["delay_days"])
    x_state[idx, 7] = float(event["moisture_pct"])
    x_state[idx, 8] = float(event["buffer_days_remaining"])
    x_state[idx, 9] = float(event["is_monsoon"])

    x_norm = (x_state - meta["feat_mean"]) / meta["feat_std"]
    out_base = model(torch.from_numpy(x_norm), edge_index)[idx] * meta["target_scale"]
    prob_base = float(torch.clamp(out_base[0], 0.0, 1.0).item())
    fuel_base = float(torch.clamp(out_base[1], min=0.0).item())

    # +5-day buffer counterfactual
    x_buf = x_state.copy()
    x_buf[idx, 8] += BUFFER_ADD_DAYS
    x_buf_norm = (x_buf - meta["feat_mean"]) / meta["feat_std"]
    out_buf = model(torch.from_numpy(x_buf_norm), edge_index)[idx] * meta["target_scale"]
    prob_buf = float(torch.clamp(out_buf[0], 0.0, 1.0).item())

    p_info = meta["plant_info"].get(dst, {"capacity_mtpa": 1.0, "hourly_margin_cr": 0.05})
    hourly_margin = float(p_info["hourly_margin_cr"] or 0.0)
    cap_mtpa = float(p_info["capacity_mtpa"] or 0.0)

    margin_at_risk = round(hourly_margin * 72.0 * prob_base, 4)
    protected_margin = round(hourly_margin * 72.0 * max(0.0, prob_base - prob_buf), 4)
    holding_cost = round(cap_mtpa * DAILY_HOLDING_COST_CR_PER_MTPA * BUFFER_ADD_DAYS, 4)
    net_roi = round(protected_margin - holding_cost, 4)

    return prob_base, fuel_base, margin_at_risk, prob_buf, protected_margin, holding_cost, net_roi


def _ensure_topic(bootstrap_servers: str, topic: str) -> None:
    """Create the Kafka topic if it does not already exist."""
    admin = AdminClient({"bootstrap.servers": bootstrap_servers})
    md = admin.list_topics(timeout=5)
    if topic not in md.topics:
        futures = admin.create_topics([NewTopic(topic, num_partitions=1, replication_factor=1)])
        for t, fut in futures.items():
            try:
                fut.result()
                print(f"Created Kafka topic '{t}'.")
            except Exception as exc:
                if "TOPIC_ALREADY_EXISTS" not in str(exc):
                    print(f"Topic creation note for '{t}': {exc}")


def consume_loop(
    bootstrap_servers: str = "localhost:9092",
    topic: str = "steel.telemetry.events",
    group_id: str = "steel-gat-consumer",
    pg_dsn: str = DEFAULT_PG_DSN,
    seed_only: bool = False,
) -> None:
    """Seed dim_plants, consume Kafka telemetry events, and write risk + ROI to PostgreSQL."""
    nodes_df, x_state, edge_index, model, meta = _load_graph_and_model(NODES_PATH, EDGES_PATH, MODEL_PATH)

    conn = psycopg2.connect(pg_dsn)
    seed_dim_plants(conn, nodes_df)
    if seed_only:
        conn.close()
        return

    _ensure_topic(bootstrap_servers, topic)
    consumer = Consumer({
        "bootstrap.servers": bootstrap_servers,
        "group.id": group_id,
        "auto.offset.reset": "latest",
    })
    consumer.subscribe([topic])
    print(f"Listening on Kafka topic '{topic}' ({bootstrap_servers}) -> PostgreSQL...")

    try:
        while True:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError.UNKNOWN_TOPIC_OR_PART:
                    continue
                print(f"Kafka error: {msg.error()}")
                continue

            event = json.loads(msg.value().decode("utf-8"))
            dst = event.get("dst")
            if dst not in meta["uid_to_idx"]:
                continue

            prob_base, fuel_base, margin_risk, prob_buf, prot_margin, hold_cost, net_roi = run_inference_and_roi(
                event, x_state, edge_index, model, meta
            )

            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO fact_live_risk (
                        sim_day, uid, src_uid, commodity, is_monsoon, delay_days,
                        moisture_pct, buffer_days_remaining, pred_disruption_prob_72h,
                        pred_fuel_penalty_kg_t, margin_at_risk_cr
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        int(event["day"]), dst, event.get("src"), event.get("commodity"),
                        bool(event["is_monsoon"]), float(event["delay_days"]),
                        float(event["moisture_pct"]), float(event["buffer_days_remaining"]),
                        round(prob_base, 4), round(fuel_base, 2), margin_risk,
                    ),
                )
                cur.execute(
                    """
                    INSERT INTO fact_buffer_roi (
                        sim_day, uid, baseline_prob_72h, buffered_prob_72h,
                        buffer_added_days, protected_margin_cr, holding_cost_cr, net_roi_cr
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        int(event["day"]), dst, round(prob_base, 4), round(prob_buf, 4),
                        BUFFER_ADD_DAYS, prot_margin, hold_cost, net_roi,
                    ),
                )
            conn.commit()
            print(
                f"Scored {dst} (day={event['day']}) | Prob={prob_base:.3f} -> +5d={prob_buf:.3f} | "
                f"Risk={margin_risk:.3f} Cr | Net ROI={net_roi:.4f} Cr"
            )
    except KeyboardInterrupt:
        print("\nConsumer stopped by user.")
    finally:
        consumer.close()
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Consume telemetry events, run GAT inference, and write to PostgreSQL.")
    parser.add_argument("--bootstrap-servers", default="localhost:9092")
    parser.add_argument("--topic", default="steel.telemetry.events")
    parser.add_argument("--group-id", default="steel-gat-consumer")
    parser.add_argument("--pg-dsn", default=DEFAULT_PG_DSN)
    parser.add_argument("--seed-only", action="store_true", help="Seed dim_plants and exit.")
    args = parser.parse_args()

    consume_loop(
        bootstrap_servers=args.bootstrap_servers,
        topic=args.topic,
        group_id=args.group_id,
        pg_dsn=args.pg_dsn,
        seed_only=args.seed_only,
    )


if __name__ == "__main__":
    main()
