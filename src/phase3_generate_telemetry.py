import os
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

NODES_PATH = "data/processed/graph_nodes_phase2.csv"
EDGES_PATH = "data/processed/graph_edges_phase2.csv"
OUT_CSV = "data/processed/historical_telemetry_365d.csv"
OUT_IMG = "data/processed/phase3_telemetry_dynamics.png"


def main() -> None:
    os.makedirs("data/processed", exist_ok=True)
    nodes_df = pd.read_csv(NODES_PATH)
    edges_df = pd.read_csv(EDGES_PATH)

    if "is_cross_border" not in edges_df.columns:
        src_country = nodes_df.set_index("uid")["country"].to_dict()
        edges_df["is_cross_border"] = [
            src_country.get(s, "") != src_country.get(d, "")
            for s, d in zip(edges_df["src"], edges_df["dst"])
        ]

    node_meta = nodes_df.set_index("uid")[["hourly_margin_cr", "capacity_mtpa"]].to_dict("index")

    focal_uids = {
        "HUB_COAL_AUS", "HUB_COAL_MOZ", "HUB_ORE_IND", "HUB_ORE_BRA", "HUB_ALLOY_GLB",
        "GASTIND0001", "GASTIND0002", "GASTIND0003", "GASTIND0004"
    }
    ind_t2 = nodes_df[
        (nodes_df["country"] == "India")
        & (nodes_df["supply_chain_tier"] == "Tier-2 Midstream (Crude Steel)")
    ].sort_values("capacity_mtpa", ascending=False).head(4)
    focal_uids.update(ind_t2["uid"].tolist())

    focal_mask = edges_df["src"].isin(focal_uids) | edges_df["dst"].isin(focal_uids)
    other_edges = edges_df[~focal_mask]
    sampled_other = other_edges.sample(n=min(60, len(other_edges)), random_state=42)
    sim_edges = pd.concat([edges_df[focal_mask], sampled_other], ignore_index=True)

    rng = np.random.default_rng(42)
    rows = []

    for day in range(1, 366):
        is_monsoon = 1.0 if 155 <= day <= 245 else 0.0
        seasonal_wave = 0.5 + 0.5 * np.sin(2 * np.pi * day / 365.0)

        for _, edge in sim_edges.iterrows():
            commodity = edge["commodity"]
            is_coal = commodity == "Coking Coal"
            is_ore = commodity == "Iron Ore"
            bom_ratio = float(edge["bom_ratio"])
            base_moisture = float(edge["base_moisture_pct"])
            base_buffer = float(edge["buffer_stock_days"])

            monsoon_boost = (1.8 if is_coal else (0.9 if is_ore else 0.3)) * is_monsoon
            delay_days = max(0.0, float(rng.normal(0.8 + monsoon_boost + 0.5 * seasonal_wave, 1.4)))

            if is_coal:
                moisture_pct = float(
                    np.clip(rng.normal(base_moisture + 2.4 * is_monsoon, 1.1), 4.0, 16.5)
                )
            elif is_ore:
                moisture_pct = float(
                    np.clip(rng.normal(base_moisture + 1.1 * is_monsoon, 0.8), 2.0, 13.0)
                )
            else:
                moisture_pct = float(max(0.0, rng.normal(base_moisture, 0.4)))

            buffer_days = float(
                np.clip(
                    base_buffer - 0.55 * max(0.0, delay_days - 1.5) + rng.normal(0.0, 0.6),
                    0.5,
                    18.0,
                )
            )

            moisture_stress = (
                max(0.0, (moisture_pct - 10.0) / 6.5)
                if is_coal
                else max(0.0, (moisture_pct - 8.5) / 6.0)
            )
            buffer_stress = max(0.0, (4.0 - buffer_days) / 4.0)
            delay_stress = min(1.0, delay_days / 10.0)

            raw_risk = 0.45 * buffer_stress + 0.30 * delay_stress + 0.25 * moisture_stress
            disruption_prob_72h = float(
                np.clip(raw_risk * bom_ratio * 1.15 + rng.normal(0.0, 0.03), 0.01, 0.99)
            )

            fuel_penalty_kg_t = float(
                round(
                    max(0.0, (moisture_pct - 10.0) * 5.8 + 1.5 * delay_stress)
                    if (is_coal or is_ore)
                    else 0.0,
                    2,
                )
            )

            dst_margin = float(node_meta.get(edge["dst"], {}).get("hourly_margin_cr", 0.05))
            exp_downtime_hrs = disruption_prob_72h * 12.0
            margin_at_risk_cr = float(round(exp_downtime_hrs * dst_margin, 4))

            rows.append({
                "day": day,
                "is_monsoon": int(is_monsoon),
                "src": edge["src"],
                "dst": edge["dst"],
                "edge_type": edge["edge_type"],
                "commodity": commodity,
                "is_cross_border": bool(edge["is_cross_border"]),
                "bom_ratio": bom_ratio,
                "base_lead_days": float(edge["base_lead_days"]),
                "delay_days": round(delay_days, 2),
                "moisture_pct": round(moisture_pct, 2),
                "buffer_days_remaining": round(buffer_days, 2),
                "disruption_prob_72h": round(disruption_prob_72h, 4),
                "fuel_penalty_kg_t": fuel_penalty_kg_t,
                "margin_at_risk_cr": margin_at_risk_cr,
            })

    telem_df = pd.DataFrame(rows)
    telem_df.to_csv(OUT_CSV, index=False)

    plt.style.use("seaborn-v0_8-whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2))

    daily_agg = telem_df.groupby(["day", "is_monsoon"], as_index=False).agg(
        avg_risk=("disruption_prob_72h", "mean"),
        avg_fuel=("fuel_penalty_kg_t", "mean"),
    )
    axes[0].plot(
        daily_agg["day"],
        daily_agg["avg_risk"],
        color="#c0392b",
        linewidth=1.3,
        label="Mean 72h Disruption Prob",
    )
    axes[0].axvspan(155, 245, color="#f39c12", alpha=0.18, label="Monsoon Window (Days 155–245)")
    axes[0].set_title("365-Day Simulated Disruption Risk Trajectory", fontsize=12, fontweight="bold")
    axes[0].set_xlabel("Simulation Day (1–365)")
    axes[0].set_ylabel("Disruption Probability (72h)")
    axes[0].legend(loc="upper left", fontsize=8.5)

    coal_telem = telem_df[telem_df["commodity"] == "Coking Coal"].groupby("day", as_index=False).agg(
        moisture=("moisture_pct", "mean"),
        fuel=("fuel_penalty_kg_t", "mean"),
    )
    axes[1].scatter(coal_telem["moisture"], coal_telem["fuel"], alpha=0.65, color="#1f4e78", s=24)
    axes[1].axvline(10.0, color="#e74c3c", linestyle="--", linewidth=1.2, label="Moisture Stress Threshold (10%)")
    axes[1].set_title("Coking Coal Moisture (%) vs. Fuel Penalty (kg/t)", fontsize=12, fontweight="bold")
    axes[1].set_xlabel("Coal Moisture (%)")
    axes[1].set_ylabel("Fuel Rate Penalty (kg/ton)")
    axes[1].legend(loc="upper left", fontsize=8.5)

    plt.tight_layout(pad=2.0)
    plt.savefig(OUT_IMG, dpi=150)
    print(f"Saved {OUT_CSV} ({len(telem_df)} rows) and {OUT_IMG}")


if __name__ == "__main__":
    main()