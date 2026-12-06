import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import networkx as nx

BASE_DIR = Path(__file__).resolve().parent.parent
IN_PATH = BASE_DIR / "data" / "processed" / "dim_steel_plants_enriched.csv"
NODES_OUT = BASE_DIR / "data" / "processed" / "graph_nodes_phase2.csv"
EDGES_OUT = BASE_DIR / "data" / "processed" / "graph_edges_phase2.csv"

RAW_HUBS_DATA = [
    {
        "uid": "HUB_COAL_AUS", "city": "Newcastle/Gladstone", "state": "QLD/NSW", "country": "Australia",
        "iso3": "AUS", "region": "Oceania", "sub_region": "Australia and New Zealand",
        "latitude": -28.0, "longitude": 152.0, "status": "Operating", "plant_type": "Raw_Hub",
        "primary_production_type": "Coal_Supply", "primary_product": "Coking Coal",
        "owner_name": "Global Coal Export Corridor", "parent_name": "Global Coal Export Corridor",
        "clean_company_name": "Global Coal Export Corridor",
        "supply_chain_tier": "Tier-0 Raw Material Hub", "capacity_is_imputed": False,
        "capacity_mtpa": 120.0, "hourly_margin_cr": 0.15, "is_focal_network": False,
        "location_is_missing": False, "process_family": "Raw_Feed_Prep",
        "key_raw_materials": "Coking Coal (Metallurgical)", "is_operating": True,
    },
    {
        "uid": "HUB_COAL_MOZ", "city": "Beira/Nacala", "state": "Sofala/Nampula", "country": "Mozambique",
        "iso3": "MOZ", "region": "Africa", "sub_region": "Sub-Saharan Africa",
        "latitude": -19.8, "longitude": 34.8, "status": "Operating", "plant_type": "Raw_Hub",
        "primary_production_type": "Coal_Supply", "primary_product": "Coking Coal",
        "owner_name": "Global Coal Export Corridor", "parent_name": "Global Coal Export Corridor",
        "clean_company_name": "Global Coal Export Corridor",
        "supply_chain_tier": "Tier-0 Raw Material Hub", "capacity_is_imputed": False,
        "capacity_mtpa": 35.0, "hourly_margin_cr": 0.08, "is_focal_network": False,
        "location_is_missing": False, "process_family": "Raw_Feed_Prep",
        "key_raw_materials": "Coking Coal (Metallurgical)", "is_operating": True,
    },
    {
        "uid": "HUB_ORE_IND", "city": "Barbil/Joda", "state": "Odisha", "country": "India",
        "iso3": "IND", "region": "Asia", "sub_region": "Southern Asia",
        "latitude": 22.1, "longitude": 85.4, "status": "Operating", "plant_type": "Raw_Hub",
        "primary_production_type": "Ore_Supply", "primary_product": "Iron Ore",
        "owner_name": "India Iron Ore Corridor", "parent_name": "India Iron Ore Corridor",
        "clean_company_name": "India Iron Ore Corridor",
        "supply_chain_tier": "Tier-0 Raw Material Hub", "capacity_is_imputed": False,
        "capacity_mtpa": 150.0, "hourly_margin_cr": 0.12, "is_focal_network": True,
        "location_is_missing": False, "process_family": "Raw_Feed_Prep",
        "key_raw_materials": "Iron Ore Fines / Lump", "is_operating": True,
    },
    {
        "uid": "HUB_ORE_BRA", "city": "Carajas/Tubarao", "state": "Para/ES", "country": "Brazil",
        "iso3": "BRA", "region": "Americas", "sub_region": "Latin America and the Caribbean",
        "latitude": -20.3, "longitude": -40.3, "status": "Operating", "plant_type": "Raw_Hub",
        "primary_production_type": "Ore_Supply", "primary_product": "Iron Ore",
        "owner_name": "Brazil Iron Ore Corridor", "parent_name": "Brazil Iron Ore Corridor",
        "clean_company_name": "Brazil Iron Ore Corridor",
        "supply_chain_tier": "Tier-0 Raw Material Hub", "capacity_is_imputed": False,
        "capacity_mtpa": 200.0, "hourly_margin_cr": 0.14, "is_focal_network": False,
        "location_is_missing": False, "process_family": "Raw_Feed_Prep",
        "key_raw_materials": "High-Grade Iron Ore", "is_operating": True,
    },
    {
        "uid": "HUB_ALLOY_GLB", "city": "Global Hubs", "state": "Multi-Region", "country": "Global",
        "iso3": "GLB", "region": "Global", "sub_region": "International",
        "latitude": 20.0, "longitude": 78.0, "status": "Operating", "plant_type": "Raw_Hub",
        "primary_production_type": "Alloy_Scrap_Supply", "primary_product": "Ferroalloys & Scrap",
        "owner_name": "Global Alloy & Scrap Market", "parent_name": "Global Alloy & Scrap Market",
        "clean_company_name": "Global Alloy & Scrap Market",
        "supply_chain_tier": "Tier-0 Raw Material Hub", "capacity_is_imputed": False,
        "capacity_mtpa": 80.0, "hourly_margin_cr": 0.06, "is_focal_network": False,
        "location_is_missing": False, "process_family": "Raw_Feed_Prep",
        "key_raw_materials": "Ferroalloys (FeMn, FeSi, Ni, Cr) & Scrap", "is_operating": True,
    },
]

LOGISTICS_WAYPOINTS = [
    {
        "uid": "PORT_GLADSTONE", "city": "Gladstone / Hay Point", "state": "QLD", "country": "Australia",
        "iso3": "AUS", "region": "Oceania", "sub_region": "Australia and New Zealand",
        "latitude": -23.84, "longitude": 151.25, "status": "Operating", "plant_type": "Port",
        "primary_production_type": "Maritime_Port", "primary_product": "Coking Coal Terminal",
        "owner_name": "Global Maritime Logistics", "parent_name": "Global Maritime Logistics",
        "clean_company_name": "Global Maritime Logistics",
        "supply_chain_tier": "Logistics Port", "capacity_is_imputed": False,
        "capacity_mtpa": 140.0, "hourly_margin_cr": 0.05, "is_focal_network": False,
        "location_is_missing": False, "process_family": "Logistics_Node",
        "key_raw_materials": "Coking Coal Export", "is_operating": True,
    },
    {
        "uid": "PORT_BEIRA", "city": "Beira / Nacala", "state": "Sofala", "country": "Mozambique",
        "iso3": "MOZ", "region": "Africa", "sub_region": "Sub-Saharan Africa",
        "latitude": -19.84, "longitude": 34.84, "status": "Operating", "plant_type": "Port",
        "primary_production_type": "Maritime_Port", "primary_product": "Coking Coal Terminal",
        "owner_name": "Global Maritime Logistics", "parent_name": "Global Maritime Logistics",
        "clean_company_name": "Global Maritime Logistics",
        "supply_chain_tier": "Logistics Port", "capacity_is_imputed": False,
        "capacity_mtpa": 40.0, "hourly_margin_cr": 0.04, "is_focal_network": False,
        "location_is_missing": False, "process_family": "Logistics_Node",
        "key_raw_materials": "Coking Coal Export", "is_operating": True,
    },
    {
        "uid": "PORT_TUBARAO", "city": "Tubarao Port", "state": "ES", "country": "Brazil",
        "iso3": "BRA", "region": "Americas", "sub_region": "Latin America and the Caribbean",
        "latitude": -20.29, "longitude": -40.24, "status": "Operating", "plant_type": "Port",
        "primary_production_type": "Maritime_Port", "primary_product": "Iron Ore Terminal",
        "owner_name": "Global Maritime Logistics", "parent_name": "Global Maritime Logistics",
        "clean_company_name": "Global Maritime Logistics",
        "supply_chain_tier": "Logistics Port", "capacity_is_imputed": False,
        "capacity_mtpa": 180.0, "hourly_margin_cr": 0.06, "is_focal_network": False,
        "location_is_missing": False, "process_family": "Logistics_Node",
        "key_raw_materials": "Iron Ore Export", "is_operating": True,
    },
    {
        "uid": "PORT_HAZIRA", "city": "Hazira Port", "state": "Gujarat", "country": "India",
        "iso3": "IND", "region": "Asia", "sub_region": "Southern Asia",
        "latitude": 21.09, "longitude": 72.64, "status": "Operating", "plant_type": "Port",
        "primary_production_type": "Maritime_Port", "primary_product": "Deepwater Bulk Terminal",
        "owner_name": "India West Coast Ports", "parent_name": "India West Coast Ports",
        "clean_company_name": "India West Coast Ports",
        "supply_chain_tier": "Logistics Port", "capacity_is_imputed": False,
        "capacity_mtpa": 65.0, "hourly_margin_cr": 0.05, "is_focal_network": True,
        "location_is_missing": False, "process_family": "Logistics_Node",
        "key_raw_materials": "Coal, Iron Ore & Pellets Import", "is_operating": True,
    },
    {
        "uid": "PORT_PARADIP", "city": "Paradip Port", "state": "Odisha", "country": "India",
        "iso3": "IND", "region": "Asia", "sub_region": "Southern Asia",
        "latitude": 20.26, "longitude": 86.67, "status": "Operating", "plant_type": "Port",
        "primary_production_type": "Maritime_Port", "primary_product": "Iron Ore & Pellet Terminal",
        "owner_name": "India East Coast Ports", "parent_name": "India East Coast Ports",
        "clean_company_name": "India East Coast Ports",
        "supply_chain_tier": "Logistics Port", "capacity_is_imputed": False,
        "capacity_mtpa": 110.0, "hourly_margin_cr": 0.05, "is_focal_network": True,
        "location_is_missing": False, "process_family": "Logistics_Node",
        "key_raw_materials": "Iron Ore & Pellets Coastal Dispatch", "is_operating": True,
    },
    {
        "uid": "PORT_VIZAG", "city": "Visakhapatnam Port", "state": "Andhra Pradesh", "country": "India",
        "iso3": "IND", "region": "Asia", "sub_region": "Southern Asia",
        "latitude": 17.68, "longitude": 83.28, "status": "Operating", "plant_type": "Port",
        "primary_production_type": "Maritime_Port", "primary_product": "Bulk Steel & Coal Terminal",
        "owner_name": "India East Coast Ports", "parent_name": "India East Coast Ports",
        "clean_company_name": "India East Coast Ports",
        "supply_chain_tier": "Logistics Port", "capacity_is_imputed": False,
        "capacity_mtpa": 80.0, "hourly_margin_cr": 0.04, "is_focal_network": True,
        "location_is_missing": False, "process_family": "Logistics_Node",
        "key_raw_materials": "Coking Coal & Iron Ore Import", "is_operating": True,
    },
    {
        "uid": "STR_MALACCA", "city": "Strait of Malacca", "state": "Maritime Chokepoint", "country": "International",
        "iso3": "INT", "region": "Asia", "sub_region": "South-eastern Asia",
        "latitude": 1.43, "longitude": 102.89, "status": "Operating", "plant_type": "Strait_Chokepoint",
        "primary_production_type": "Maritime_Chokepoint", "primary_product": "Sea Lane Waypoint",
        "owner_name": "Global Maritime Chokepoint", "parent_name": "Global Maritime Chokepoint",
        "clean_company_name": "Global Maritime Chokepoint",
        "supply_chain_tier": "Chokepoint Waypoint", "capacity_is_imputed": False,
        "capacity_mtpa": 300.0, "hourly_margin_cr": 0.0, "is_focal_network": False,
        "location_is_missing": False, "process_family": "Chokepoint_Node",
        "key_raw_materials": "Indo-Pacific Bulk Transit", "is_operating": True,
    },
    {
        "uid": "STR_CAPE", "city": "Cape of Good Hope", "state": "Maritime Chokepoint", "country": "South Africa",
        "iso3": "ZAF", "region": "Africa", "sub_region": "Sub-Saharan Africa",
        "latitude": -34.36, "longitude": 18.47, "status": "Operating", "plant_type": "Strait_Chokepoint",
        "primary_production_type": "Maritime_Chokepoint", "primary_product": "Sea Lane Waypoint",
        "owner_name": "Global Maritime Chokepoint", "parent_name": "Global Maritime Chokepoint",
        "clean_company_name": "Global Maritime Chokepoint",
        "supply_chain_tier": "Chokepoint Waypoint", "capacity_is_imputed": False,
        "capacity_mtpa": 250.0, "hourly_margin_cr": 0.0, "is_focal_network": False,
        "location_is_missing": False, "process_family": "Chokepoint_Node",
        "key_raw_materials": "Atlantic-Indian Ocean Transit", "is_operating": True,
    },
]

EXPLICIT_FOCAL_EDGES = [
    ("GASTIND0004", "GASTIND0001", "FEEDS_INTO", "Pellets", 1.10, 4.0, 8.0, "Rail", "Domestic Rail Corridor"),
    ("GASTIND0003", "GASTIND0001", "FEEDS_INTO", "Pellets", 1.10, 3.0, 7.0, "Rail", "Domestic Rail Corridor"),
    ("GASTIND0001", "GASTIND0002", "FEEDS_INTO", "Crude Steel / Slabs", 0.98, 2.0, 6.0, "Road", "Direct Highway"),
]


def haversine_km(lat1, lon1, lat2, lon2):
    """Compute great-circle distance in kilometers between coordinates."""
    r_earth = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)
    a = np.sin(dlat / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlon / 2) ** 2
    a = np.clip(a, 0.0, 1.0)
    return 2 * r_earth * np.arcsin(np.sqrt(a))


def _estimate_leg_metrics(distance_km: float, transport_mode: str, via_point: str) -> tuple[float, float, float]:
    """Return (duration_days, cost_per_ton_usd, delay_days) for a transport leg."""
    if transport_mode == "Sea":
        duration = max(1.5, distance_km / 620.0)
        cost = 6.0 + 0.0045 * distance_km
        delay = 1.5 if "Strait" in via_point or "Cape" in via_point else 0.8
    elif transport_mode == "Rail":
        duration = max(0.5, distance_km / 420.0)
        cost = 4.5 + 0.025 * distance_km
        delay = 0.4
    else:
        duration = max(0.2, distance_km / 320.0)
        cost = 3.0 + 0.065 * distance_km
        delay = 0.25
    return round(duration, 2), round(cost, 2), round(delay, 2)


def _build_edge_record(
    src_row: pd.Series,
    dst_row: pd.Series,
    edge_type: str,
    commodity: str,
    moisture: float,
    buffer_days: float,
    bom_ratio: float,
    corridor_id: str | None = None,
    leg_order: int = 1,
    transport_mode: str | None = None,
    via_point: str = "Direct",
    lead_days: float | None = None,
    corridor_weight: float | None = None,
) -> dict:
    """Construct a standardized multi-modal edge dictionary."""
    d_km = float(haversine_km(
        src_row["latitude"], src_row["longitude"],
        dst_row["latitude"], dst_row["longitude"],
    ))
    src_country = str(src_row.get("country", ""))
    dst_country = str(dst_row.get("country", ""))
    is_cross_border = (src_country != dst_country) or (src_country in ("Global", "International"))

    mode = transport_mode or ("Rail" if d_km >= 150.0 else "Road")
    est_dur, cost_per_ton, delay_days = _estimate_leg_metrics(d_km, mode, via_point)
    duration_days = round(float(lead_days), 2) if lead_days is not None else est_dur

    dst_cap = float(dst_row.get("capacity_mtpa", 0.0) or 0.0)
    weight = (
        float(corridor_weight)
        if corridor_weight is not None
        else round(float(bom_ratio) * max(0.2, float(np.log1p(dst_cap))), 4)
    )
    cid = corridor_id or f"{edge_type}_{src_row['uid']}_{dst_row['uid']}"
    return {
        "corridor_id": cid,
        "leg_order": int(leg_order),
        "src": src_row["uid"],
        "dst": dst_row["uid"],
        "edge_type": edge_type,
        "transport_mode": mode,
        "via_point": via_point,
        "commodity": commodity,
        "distance_km": round(d_km, 1),
        "duration_days": duration_days,
        "base_lead_days": duration_days,
        "cost_per_ton": cost_per_ton,
        "delay_days": delay_days,
        "moisture_pct": moisture,
        "base_moisture_pct": moisture,
        "buffer_stock_days": buffer_days,
        "bom_ratio": bom_ratio,
        "corridor_weight": weight,
        "is_cross_border": bool(is_cross_border),
    }


def _add_multileg_corridor(
    edges: list[dict],
    node_lookup: pd.DataFrame,
    corridor_id: str,
    waypoints: list[tuple[str, str, str]],
    edge_type: str,
    commodity: str,
    moisture: float,
    buffer_days: float,
    bom_ratio: float,
) -> None:
    """Append ordered multi-modal legs (src, dst, mode) for a named corridor."""
    for leg_idx, (s_uid, d_uid, mode) in enumerate(waypoints, start=1):
        if s_uid not in node_lookup.index or d_uid not in node_lookup.index:
            continue
        src_r = node_lookup.loc[s_uid]
        dst_r = node_lookup.loc[d_uid]
        via_label = str(dst_r["city"]) if leg_idx < len(waypoints) else "Destination Plant"
        edges.append(_build_edge_record(
            src_r, dst_r,
            edge_type=edge_type,
            commodity=commodity,
            moisture=moisture,
            buffer_days=buffer_days,
            bom_ratio=bom_ratio,
            corridor_id=corridor_id,
            leg_order=leg_idx,
            transport_mode=mode,
            via_point=via_label,
        ))


def _connect_nearest(
    sources: pd.DataFrame,
    targets: pd.DataFrame,
    k: int,
    edge_type: str,
    commodity_fn,
    lead_fn,
    moisture: float,
    buffer_days: float,
    bom_fn,
) -> list[dict]:
    """Connect each source row to its k nearest target rows by Haversine distance."""
    if sources.empty or targets.empty:
        return []
    t_lats = targets["latitude"].to_numpy()
    t_lons = targets["longitude"].to_numpy()
    rows = []
    for _, src in sources.iterrows():
        dists = haversine_km(src["latitude"], src["longitude"], t_lats, t_lons)
        for idx in np.argsort(dists)[:k]:
            dst = targets.iloc[idx]
            d_km = float(dists[idx])
            rows.append(_build_edge_record(
                src, dst,
                edge_type=edge_type,
                commodity=commodity_fn(src),
                lead_days=lead_fn(d_km),
                moisture=moisture,
                buffer_days=buffer_days,
                bom_ratio=bom_fn(src),
            ))
    return rows


def _select_regional_targets(
    df: pd.DataFrame,
    process_families: list[str],
    regions: list[str] | None = None,
    countries: list[str] | None = None,
    limit: int = 4,
) -> pd.DataFrame:
    """Select highest-capacity operating plants for cross-border trade corridors."""
    sub = df[df["process_family"].isin(process_families)]
    if regions:
        sub = sub[sub["region"].isin(regions)]
    if countries:
        sub = sub[sub["country"].isin(countries)]
    return sub.sort_values("capacity_mtpa", ascending=False).head(limit)


def build_graph(
    in_path: Path = IN_PATH,
    nodes_out: Path = NODES_OUT,
    edges_out: Path = EDGES_OUT,
    local_network_only: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build directed multi-modal supply chain graph nodes and edges with centrality metrics."""
    if not in_path.exists():
        raise FileNotFoundError(f"Enriched plant dataset not found at: {in_path}")

    nodes_out.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(in_path)
    op_df = df[df["is_operating"].astype(bool)].copy().reset_index(drop=True)
    raw_hubs = pd.DataFrame(RAW_HUBS_DATA)
    waypoints_df = pd.DataFrame(LOGISTICS_WAYPOINTS)

    if local_network_only:
        op_df = op_df[op_df["country"] == "India"].copy().reset_index(drop=True)
        raw_hubs = raw_hubs[raw_hubs["uid"] == "HUB_ORE_IND"].copy().reset_index(drop=True)
        waypoints_df = waypoints_df[waypoints_df["country"] == "India"].copy().reset_index(drop=True)

    nodes_df = pd.concat([raw_hubs, waypoints_df, op_df], ignore_index=True)
    node_lookup = nodes_df.set_index("uid", drop=False)

    t1_nodes = nodes_df[nodes_df["supply_chain_tier"] == "Tier-1 Upstream (Raw Material)"]
    t2_nodes = nodes_df[nodes_df["supply_chain_tier"] == "Tier-2 Midstream (Crude Steel)"]
    t3_nodes = nodes_df[nodes_df["supply_chain_tier"] == "Tier-3 Downstream (Finishing)"]

    edges: list[dict] = []

    # 1. Local / regional FEEDS_INTO edges via k-nearest
    edges.extend(_connect_nearest(
        t1_nodes, t2_nodes, k=3, edge_type="FEEDS_INTO",
        commodity_fn=lambda s: s["primary_product"],
        lead_fn=lambda d: max(1.5, d / 350.0),
        moisture=5.0, buffer_days=7.0,
        bom_fn=lambda s: 1.10 if s["plant_type"] == "Pelletisation" else 0.65,
    ))

    edges.extend(_connect_nearest(
        t2_nodes, t3_nodes, k=3, edge_type="FEEDS_INTO",
        commodity_fn=lambda _: "Crude Steel / Slabs",
        lead_fn=lambda d: max(1.0, d / 300.0),
        moisture=0.0, buffer_days=5.0, bom_fn=lambda _: 0.98,
    ))

    # 2. Domestic India Iron Ore multi-modal corridors (HUB_ORE_IND -> Paradip -> Hazira -> Plant)
    if "HUB_ORE_IND" in node_lookup.index:
        _add_multileg_corridor(
            edges, node_lookup,
            corridor_id="CORR_ORE_IND_COASTAL_HAZIRA",
            waypoints=[
                ("HUB_ORE_IND", "PORT_PARADIP", "Rail"),
                ("PORT_PARADIP", "PORT_HAZIRA", "Sea"),
                ("PORT_HAZIRA", "GASTIND0001", "Road"),
            ],
            edge_type="SUPPLIES", commodity="Iron Ore",
            moisture=6.5, buffer_days=9.0, bom_ratio=1.60,
        )
        ind_ore_targets = pd.concat([
            t1_nodes[(t1_nodes["country"] == "India") & (t1_nodes["plant_type"] == "Pelletisation")],
            t2_nodes[(t2_nodes["country"] == "India") & (t2_nodes["process_family"] == "Integrated_BF_BOF")],
        ], ignore_index=True).drop_duplicates(subset=["uid"]).head(5)
        hub_ore_ind = node_lookup.loc["HUB_ORE_IND"]
        for _, dst in ind_ore_targets.iterrows():
            if dst["uid"] == "GASTIND0001":
                continue
            edges.append(_build_edge_record(
                hub_ore_ind, dst,
                edge_type="SUPPLIES", commodity="Iron Ore",
                moisture=6.5, buffer_days=9.0, bom_ratio=1.60,
                corridor_id=f"CORR_ORE_IND_{dst['uid']}",
                leg_order=1, transport_mode="Rail", via_point="Domestic Rail",
            ))

    # 3. Cross-border multi-modal SUPPLIES corridors via Ports & Chokepoints
    if not local_network_only:
        _add_multileg_corridor(
            edges, node_lookup,
            corridor_id="CORR_COAL_AUS_HAZIRA",
            waypoints=[
                ("HUB_COAL_AUS", "PORT_GLADSTONE", "Rail"),
                ("PORT_GLADSTONE", "STR_MALACCA", "Sea"),
                ("STR_MALACCA", "PORT_HAZIRA", "Sea"),
                ("PORT_HAZIRA", "GASTIND0001", "Road"),
            ],
            edge_type="SUPPLIES", commodity="Coking Coal",
            moisture=9.2, buffer_days=6.0, bom_ratio=0.65,
        )
        _add_multileg_corridor(
            edges, node_lookup,
            corridor_id="CORR_COAL_AUS_VIZAG",
            waypoints=[
                ("HUB_COAL_AUS", "PORT_GLADSTONE", "Rail"),
                ("PORT_GLADSTONE", "STR_MALACCA", "Sea"),
                ("STR_MALACCA", "PORT_VIZAG", "Sea"),
            ],
            edge_type="SUPPLIES", commodity="Coking Coal",
            moisture=9.2, buffer_days=6.0, bom_ratio=0.65,
        )

        _add_multileg_corridor(
            edges, node_lookup,
            corridor_id="CORR_COAL_MOZ_HAZIRA",
            waypoints=[
                ("HUB_COAL_MOZ", "PORT_BEIRA", "Rail"),
                ("PORT_BEIRA", "PORT_HAZIRA", "Sea"),
                ("PORT_HAZIRA", "GASTIND0001", "Road"),
            ],
            edge_type="SUPPLIES", commodity="Coking Coal",
            moisture=9.2, buffer_days=6.0, bom_ratio=0.65,
        )

        _add_multileg_corridor(
            edges, node_lookup,
            corridor_id="CORR_ORE_BRA_HAZIRA",
            waypoints=[
                ("HUB_ORE_BRA", "PORT_TUBARAO", "Rail"),
                ("PORT_TUBARAO", "STR_CAPE", "Sea"),
                ("STR_CAPE", "PORT_HAZIRA", "Sea"),
                ("PORT_HAZIRA", "GASTIND0001", "Road"),
            ],
            edge_type="SUPPLIES", commodity="High-Grade Iron Ore",
            moisture=6.0, buffer_days=9.0, bom_ratio=1.60,
        )

        east_asia_bf = _select_regional_targets(
            t2_nodes, ["Integrated_BF_BOF"], countries=["China", "Japan", "South Korea"], limit=3
        )
        for _, dst in east_asia_bf.iterrows():
            _add_multileg_corridor(
                edges, node_lookup,
                corridor_id=f"CORR_COAL_AUS_{dst['uid']}",
                waypoints=[
                    ("HUB_COAL_AUS", "PORT_GLADSTONE", "Rail"),
                    ("PORT_GLADSTONE", dst["uid"], "Sea"),
                ],
                edge_type="SUPPLIES", commodity="Coking Coal",
                moisture=9.2, buffer_days=6.0, bom_ratio=0.65,
            )

        europe_bf = _select_regional_targets(
            t2_nodes, ["Integrated_BF_BOF"], regions=["Europe"], limit=3
        )
        for _, dst in europe_bf.iterrows():
            _add_multileg_corridor(
                edges, node_lookup,
                corridor_id=f"CORR_ORE_BRA_{dst['uid']}",
                waypoints=[
                    ("HUB_ORE_BRA", "PORT_TUBARAO", "Rail"),
                    ("PORT_TUBARAO", dst["uid"], "Sea"),
                ],
                edge_type="SUPPLIES", commodity="High-Grade Iron Ore",
                moisture=6.0, buffer_days=9.0, bom_ratio=1.60,
            )

        if "HUB_ALLOY_GLB" in node_lookup.index:
            hub_alloy = node_lookup.loc["HUB_ALLOY_GLB"]
            alloy_targets = pd.concat([
                nodes_df[nodes_df["uid"] == "GASTIND0001"],
                _select_regional_targets(t2_nodes, ["Electric_EAF_IF", "Hybrid_BF_EAF"], countries=["India"], limit=2),
                _select_regional_targets(t2_nodes, ["Electric_EAF_IF", "Hybrid_BF_EAF"], regions=["Europe", "Americas", "Asia"], limit=3),
            ], ignore_index=True).drop_duplicates(subset=["uid"])
            for _, dst in alloy_targets.iterrows():
                edges.append(_build_edge_record(
                    hub_alloy, dst,
                    edge_type="SUPPLIES", commodity="Ferroalloys & Scrap",
                    moisture=2.0, buffer_days=5.0, bom_ratio=0.12,
                    corridor_id=f"CORR_ALLOY_GLB_{dst['uid']}",
                    leg_order=1, transport_mode="Sea", via_point="Global Container Sea",
                ))

    # 4. Explicit focal India plant-to-plant BOM edges
    for s, d, et, comm, bom, lead, buf, mode, via_pt in EXPLICIT_FOCAL_EDGES:
        if s not in node_lookup.index or d not in node_lookup.index:
            continue
        edges.append(_build_edge_record(
            node_lookup.loc[s], node_lookup.loc[d],
            edge_type=et, commodity=comm, lead_days=lead,
            moisture=4.5 if comm == "Pellets" else 0.0,
            buffer_days=buf, bom_ratio=bom,
            corridor_id=f"CORR_FOCAL_{s}_{d}",
            leg_order=1, transport_mode=mode, via_point=via_pt,
        ))

    edges_df = (
        pd.DataFrame(edges)
        .drop_duplicates(subset=["src", "dst", "edge_type", "corridor_id"])
        .sort_values(["corridor_id", "leg_order"])
        .reset_index(drop=True)
    )

    # 5. Compute cumulative route duration and cost per corridor
    edges_df["cumulative_duration_days"] = (
        edges_df.groupby("corridor_id")["duration_days"].cumsum().round(2)
    )
    edges_df["cumulative_cost_per_ton"] = (
        edges_df.groupby("corridor_id")["cost_per_ton"].cumsum().round(2)
    )

    # 6. Compute Weighted PageRank & Betweenness Centrality
    graph = nx.DiGraph()
    for _, r in nodes_df.iterrows():
        graph.add_node(r["uid"], **r.to_dict())

    for _, e in edges_df.iterrows():
        graph.add_edge(e["src"], e["dst"], weight=float(e["corridor_weight"]), **e.to_dict())

    nodes_df["pagerank_score"] = nodes_df["uid"].map(nx.pagerank(graph, weight="weight")).round(6)
    nodes_df["betweenness_score"] = (
        nodes_df["uid"].map(nx.betweenness_centrality(graph, weight="weight")).round(6)
    )

    nodes_df.to_csv(nodes_out, index=False)
    edges_df.to_csv(edges_out, index=False)
    print(f"Saved {nodes_out} ({len(nodes_df)} nodes) and {edges_out} ({len(edges_df)} edges)")
    print("Edge counts by transport_mode:")
    print(edges_df["transport_mode"].value_counts())
    print("Cross-border edge counts:")
    print(edges_df["is_cross_border"].value_counts())

    return nodes_df, edges_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 2 supply chain graph.")
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Filter to the India local/regional supply corridor only.",
    )
    args = parser.parse_args()
    build_graph(local_network_only=args.local_only)


if __name__ == "__main__":
    main()
