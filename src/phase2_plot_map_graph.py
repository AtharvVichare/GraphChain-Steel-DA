import argparse
import json
from pathlib import Path
import geopandas as gpd
import geodatasets
import matplotlib.lines as mlines
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go

BASE_DIR = Path(__file__).resolve().parent.parent
NODES_PATH = BASE_DIR / "data" / "processed" / "graph_nodes_phase2.csv"
EDGES_PATH = BASE_DIR / "data" / "processed" / "graph_edges_phase2.csv"
INDIA_GEOJSON_PATH = BASE_DIR / "data" / "raw" / "india_composite.geojson"

OUT_GLOBAL_IMG = BASE_DIR / "data" / "processed" / "phase2_map_global.png"
OUT_LOCAL_IMG = BASE_DIR / "data" / "processed" / "phase2_map_local_india.png"
OUT_GLOBAL_HTML = BASE_DIR / "data" / "processed" / "phase2_interactive_world_map.html"
OUT_LOCAL_HTML = BASE_DIR / "data" / "processed" / "phase2_map_local_india.html"

NE_COUNTRIES_50M_URL = (
    "https://naciscdn.org/naturalearth/50m/cultural/ne_50m_admin_0_countries.zip"
)
INDIA_COMPOSITE_URL = (
    "https://raw.githubusercontent.com/datameet/maps/master/Country/india-composite.geojson"
)

TIER_STYLES = [
    ("Unclassified Facility", "#90a4ae", 10, 0.55),
    ("Tier-3 Downstream (Finishing)", "#27ae60", 22, 0.85),
    ("Tier-2 Midstream (Crude Steel)", "#1f618d", 26, 0.85),
    ("Tier-1 Upstream (Raw Material)", "#8e44ad", 42, 0.9),
    ("Tier-0 Raw Material Hub", "#d35400", 110, 1.0),
    ("Logistics Port", "#00838f", 90, 0.95),
    ("Chokepoint Waypoint", "#c0392b", 120, 1.0),
]

MODE_STYLES = {
    "Sea": ("#0077b6", 2.1, 0.78, "dash", "--", "Sea Corridor"),
    "Rail": ("#d35400", 1.3, 0.48, "dot", ":", "Rail Corridor"),
    "Road": ("#27ae60", 1.1, 0.42, "solid", "-", "Road Corridor"),
}

FOCAL_UIDS = ["GASTIND0001", "GASTIND0002", "GASTIND0003", "GASTIND0004", "HUB_ORE_IND"]


def _load_basemaps() -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, dict]:
    """Load WGS84 world polygons and Indian-standard composite boundary GeoJSON."""
    if not INDIA_GEOJSON_PATH.exists():
        INDIA_GEOJSON_PATH.parent.mkdir(parents=True, exist_ok=True)
        india_gdf = gpd.read_file(INDIA_COMPOSITE_URL).to_crs("EPSG:4326")
        india_gdf.to_file(INDIA_GEOJSON_PATH, driver="GeoJSON")
    else:
        india_gdf = gpd.read_file(INDIA_GEOJSON_PATH).to_crs("EPSG:4326")

    with INDIA_GEOJSON_PATH.open("r", encoding="utf-8") as f:
        india_geojson = json.load(f)

    try:
        world_gdf = gpd.read_file(NE_COUNTRIES_50M_URL).to_crs("EPSG:4326")
    except Exception:
        world_gdf = gpd.read_file(geodatasets.get_path("naturalearth.land")).to_crs("EPSG:4326")

    return world_gdf, india_gdf, india_geojson


def _draw_basemap(
    ax,
    world_gdf: gpd.GeoDataFrame,
    india_gdf: gpd.GeoDataFrame,
    india_only: bool = False,
) -> None:
    """Draw WGS84 world context with Indian-standard composite India boundary."""
    ax.set_facecolor("#e6f2fa")
    if not india_only:
        world_gdf.plot(
            ax=ax,
            color="#f5f5f0",
            edgecolor="#9aa5b1",
            linewidth=0.45,
            zorder=0,
        )
        india_gdf.plot(
            ax=ax,
            color="#f5f5f0",
            edgecolor="#5d6d7e",
            linewidth=0.75,
            zorder=0.5,
        )
    else:
        world_gdf.plot(
            ax=ax,
            color="#eef1f4",
            edgecolor="#b0bec5",
            linewidth=0.5,
            zorder=0,
        )
        india_gdf.plot(
            ax=ax,
            color="#fffdf7",
            edgecolor="#2c3e50",
            linewidth=1.15,
            zorder=0.5,
        )


def _add_legend(ax, focal_label: str) -> None:
    """Attach consistent tier + edge + focal-node legend to a matplotlib axis."""
    leg_handles, _ = ax.get_legend_handles_labels()
    for _, (m_col, m_w, _, _, m_ls, m_label) in MODE_STYLES.items():
        leg_handles.append(
            mlines.Line2D([], [], color=m_col, linewidth=max(1.3, m_w), linestyle=m_ls, label=m_label)
        )
    leg_handles.append(
        mlines.Line2D(
            [], [], marker="*", color="w", markerfacecolor="#e74c3c",
            markeredgecolor="black", markersize=11, label=focal_label,
        )
    )
    ax.legend(
        handles=leg_handles,
        loc="lower left",
        fontsize=8,
        frameon=True,
        facecolor="white",
        framealpha=0.92,
    )


def _format_node_hover(df: pd.DataFrame) -> list[str]:
    """Build rich HTML hover tooltips for supply chain nodes."""
    return [
        (
            f"<b>{r['uid']}</b> ({r['city']}, {r['country']})<br>"
            f"Tier: {r['supply_chain_tier']}<br>"
            f"Capacity: {r['capacity_mtpa']} MTPA | PageRank: {r['pagerank_score']:.6f}<br>"
            f"Key Raw Materials: {r.get('key_raw_materials', 'N/A')}"
        )
        for _, r in df.iterrows()
    ]


def _build_plotly_map(
    nodes_sub: pd.DataFrame,
    edges_sub: pd.DataFrame,
    coord_map: dict,
    india_geojson: dict,
    title: str,
    out_html: Path,
    india_focus: bool = False,
) -> Path:
    """Create an interactive Plotly Geo map with hoverable nodes and edges."""
    fig = go.Figure()

    # Overlay Indian-standard composite boundary
    for idx, feat in enumerate(india_geojson.get("features", [])):
        geom = feat.get("geometry", {})
        polys = geom.get("coordinates", [])
        if geom.get("type") == "Polygon":
            polys = [polys]
        for poly in polys:
            ring = poly[0]
            lons = [pt[0] for pt in ring]
            lats = [pt[1] for pt in ring]
            fig.add_trace(
                go.Scattergeo(
                    lon=lons,
                    lat=lats,
                    mode="lines",
                    line=dict(width=1.4 if india_focus else 0.9, color="#2c3e50"),
                    fill="toself" if india_focus else "none",
                    fillcolor="rgba(255, 253, 245, 0.75)",
                    name="India Boundary (Official Composite)" if idx == 0 else None,
                    showlegend=(idx == 0),
                    hoverinfo="skip",
                )
            )

    # Draw multi-modal edges + hoverable edge midpoints
    for mode, (ecol, ewidth, eop, edash, _, elabel) in MODE_STYLES.items():
        if "transport_mode" in edges_sub.columns:
            sub_e = edges_sub[edges_sub["transport_mode"] == mode]
        else:
            sub_e = edges_sub if mode == "Rail" else edges_sub.iloc[0:0]
        if sub_e.empty:
            continue
        line_lons, line_lats = [], []
        mid_lons, mid_lats, mid_hover = [], [], []
        for _, e in sub_e.iterrows():
            if e["src"] not in coord_map or e["dst"] not in coord_map:
                continue
            c1, c2 = coord_map[e["src"]], coord_map[e["dst"]]
            line_lons.extend([c1["longitude"], c2["longitude"], None])
            line_lats.extend([c1["latitude"], c2["latitude"], None])
            mid_lons.append((c1["longitude"] + c2["longitude"]) / 2.0)
            mid_lats.append((c1["latitude"] + c2["latitude"]) / 2.0)
            mid_hover.append(
                f"<b>{e['src']} → {e['dst']}</b><br>"
                f"Corridor: {e.get('corridor_id', 'N/A')} (Leg {e.get('leg_order', 1)})<br>"
                f"Mode: <b>{e.get('transport_mode', mode)}</b> | Via: {e.get('via_point', 'Direct')}<br>"
                f"Commodity: {e['commodity']} | BOM: {e['bom_ratio']}<br>"
                f"Leg Duration: {e.get('duration_days', e['base_lead_days'])} d "
                f"(Cum: {e.get('cumulative_duration_days', e['base_lead_days'])} d) | "
                f"Delay: +{e.get('delay_days', 0.0)} d<br>"
                f"Leg Cost: ${e.get('cost_per_ton', 0.0)}/t "
                f"(Cum: ${e.get('cumulative_cost_per_ton', 0.0)}/t) | "
                f"Dist: {e['distance_km']} km"
            )

        fig.add_trace(
            go.Scattergeo(
                lon=line_lons,
                lat=line_lats,
                mode="lines",
                line=dict(width=ewidth, color=ecol, dash=edash),
                opacity=eop,
                name=elabel,
                hoverinfo="skip",
            )
        )
        fig.add_trace(
            go.Scattergeo(
                lon=mid_lons,
                lat=mid_lats,
                mode="markers",
                marker=dict(size=7, color=ecol, opacity=0.06),
                text=mid_hover,
                hoverinfo="text",
                name=f"{elabel} Info",
                showlegend=False,
            )
        )

    # Draw nodes by tier
    symbol_map = {
        "Logistics Port": "square",
        "Chokepoint Waypoint": "diamond",
    }
    for tier_name, col, sz, al in TIER_STYLES:
        sub_n = nodes_sub[nodes_sub["supply_chain_tier"] == tier_name]
        if sub_n.empty:
            continue
        fig.add_trace(
            go.Scattergeo(
                lon=sub_n["longitude"],
                lat=sub_n["latitude"],
                mode="markers",
                marker=dict(
                    size=max(5, sz ** 0.55 * (1.8 if india_focus else 1.3)),
                    color=col,
                    opacity=al,
                    symbol=symbol_map.get(tier_name, "circle"),
                    line=dict(width=0.6, color="white"),
                ),
                text=_format_node_hover(sub_n),
                hoverinfo="text",
                name=tier_name,
            )
        )

    # Highlight focal nodes
    focal_df = nodes_sub[nodes_sub["uid"].isin(FOCAL_UIDS)]
    if not focal_df.empty:
        fig.add_trace(
            go.Scattergeo(
                lon=focal_df["longitude"],
                lat=focal_df["latitude"],
                mode="markers+text",
                marker=dict(
                    size=13,
                    color="#e74c3c",
                    symbol="star",
                    line=dict(width=0.8, color="black"),
                ),
                text=focal_df["uid"],
                textposition="top right",
                hovertext=_format_node_hover(focal_df),
                hoverinfo="text",
                name="Focal Steel Network",
            )
        )

    geo_cfg = dict(
        showland=True,
        landcolor="#f5f5f0",
        showocean=True,
        oceancolor="#e6f2fa",
        showcountries=not india_focus,
        countrycolor="#9aa5b1",
        coastlinecolor="#7f8c8d",
        projection_type="mercator" if india_focus else "natural earth",
    )
    if india_focus:
        geo_cfg["lataxis_range"] = [6, 38]
        geo_cfg["lonaxis_range"] = [67, 98.5]

    fig.update_layout(
        title=dict(text=title, x=0.5, font=dict(size=16)),
        geo=geo_cfg,
        margin=dict(l=10, r=10, t=50, b=10),
        legend=dict(yanchor="bottom", y=0.02, xanchor="left", x=0.01, bgcolor="rgba(255,255,255,0.9)"),
        hovermode="closest",
    )
    fig.write_html(out_html, include_plotlyjs="cdn")
    print(f"Saved interactive map to {out_html}")
    return out_html


def plot_global_map(
    nodes_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    coord_map: dict,
    world_gdf: gpd.GeoDataFrame,
    india_gdf: gpd.GeoDataFrame,
    india_geojson: dict,
    out_img: Path = OUT_GLOBAL_IMG,
    out_html: Path = OUT_GLOBAL_HTML,
) -> Path:
    """Render and save the global supply chain map (PNG + interactive HTML)."""
    fig, ax = plt.subplots(1, 1, figsize=(16, 8.5))
    _draw_basemap(ax, world_gdf, india_gdf, india_only=False)

    for mode, (ecol, ewidth, eop, _, els, _) in MODE_STYLES.items():
        if "transport_mode" in edges_df.columns:
            sub_e = edges_df[edges_df["transport_mode"] == mode]
        else:
            sub_e = edges_df if mode == "Rail" else edges_df.iloc[0:0]
        for _, e in sub_e.iterrows():
            if e["src"] in coord_map and e["dst"] in coord_map:
                c1, c2 = coord_map[e["src"]], coord_map[e["dst"]]
                ax.plot(
                    [c1["longitude"], c2["longitude"]],
                    [c1["latitude"], c2["latitude"]],
                    color=ecol, alpha=eop * 0.65, linewidth=ewidth * 0.7,
                    linestyle=els, zorder=1 if mode != "Sea" else 2,
                )

    for tier_name, col, sz, al in TIER_STYLES:
        sub = nodes_df[nodes_df["supply_chain_tier"] == tier_name]
        if not sub.empty:
            ax.scatter(
                sub["longitude"], sub["latitude"], c=col, s=sz, alpha=al,
                edgecolors="white", linewidth=0.4, label=tier_name, zorder=3,
            )

    raw_hubs = nodes_df[nodes_df["supply_chain_tier"] == "Tier-0 Raw Material Hub"]
    for _, h in raw_hubs.iterrows():
        ax.annotate(
            h["uid"].replace("HUB_", ""),
            (h["longitude"], h["latitude"]),
            xytext=(4, 4), textcoords="offset points",
            fontsize=8, fontweight="bold", color="#7e2f00", zorder=5,
        )

    haz_df = nodes_df[nodes_df["uid"] == "GASTIND0001"]
    if not haz_df.empty:
        haz = haz_df.iloc[0]
        ax.scatter(
            haz["longitude"], haz["latitude"], c="#e74c3c", marker="*",
            s=200, edgecolors="black", linewidth=0.6, zorder=6,
        )
        ax.annotate(
            "Focal Plant (Hazira)",
            (haz["longitude"], haz["latitude"]),
            xytext=(-30, -14), textcoords="offset points",
            fontsize=8.5, fontweight="bold", color="#c0392b", zorder=6,
        )

    ax.set_xlim(-175, 180)
    ax.set_ylim(-60, 78)
    ax.set_aspect("equal", adjustable="box")
    ax.set_title(
        f"Global Steel Supply Chain Network ({len(nodes_df):,} Nodes, {len(edges_df):,} Edges | WGS84)",
        fontsize=13, fontweight="bold",
    )
    ax.set_xlabel("Longitude (°)")
    ax.set_ylabel("Latitude (°)")
    _add_legend(ax, "Focal Plant (Hazira)")

    plt.tight_layout(pad=1.5)
    fig.savefig(out_img, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved global map to {out_img}")

    _build_plotly_map(
        nodes_df,
        edges_df,
        coord_map,
        india_geojson,
        title=f"Global Steel Supply Chain Network ({len(nodes_df):,} Nodes, {len(edges_df):,} Edges)",
        out_html=out_html,
        india_focus=False,
    )
    return out_img


def plot_local_india_map(
    nodes_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    coord_map: dict,
    world_gdf: gpd.GeoDataFrame,
    india_gdf: gpd.GeoDataFrame,
    india_geojson: dict,
    out_img: Path = OUT_LOCAL_IMG,
    out_html: Path = OUT_LOCAL_HTML,
) -> Path:
    """Render and save the India local supply chain map (PNG + interactive HTML)."""
    fig, ax = plt.subplots(1, 1, figsize=(11, 10.5))
    _draw_basemap(ax, world_gdf, india_gdf, india_only=True)

    india_mask = (nodes_df["country"] == "India") | (nodes_df["uid"] == "HUB_ORE_IND")
    sub_ind = nodes_df[india_mask]
    india_uids = set(sub_ind["uid"])

    local_edges = edges_df[edges_df["src"].isin(india_uids) & edges_df["dst"].isin(india_uids)]
    for _, e in local_edges.iterrows():
        if e["src"] in coord_map and e["dst"] in coord_map:
            c1, c2 = coord_map[e["src"]], coord_map[e["dst"]]
            is_sup = e["edge_type"] == "SUPPLIES"
            ax.plot(
                [c1["longitude"], c2["longitude"]],
                [c1["latitude"], c2["latitude"]],
                color="#e67e22" if is_sup else "#2980b9",
                alpha=0.8 if is_sup else 0.45,
                linewidth=1.6 if is_sup else 0.9,
                zorder=2,
            )

    for tier_name, col, sz, al in TIER_STYLES:
        s_t = sub_ind[sub_ind["supply_chain_tier"] == tier_name]
        if not s_t.empty:
            ax.scatter(
                s_t["longitude"], s_t["latitude"], c=col, s=sz * 1.35, alpha=al,
                edgecolors="white", linewidth=0.5, label=tier_name, zorder=3,
            )

    for uid in FOCAL_UIDS:
        sub_uid = nodes_df[nodes_df["uid"] == uid]
        if sub_uid.empty:
            continue
        r = sub_uid.iloc[0]
        ax.scatter(
            r["longitude"], r["latitude"], c="#e74c3c", marker="*",
            s=190, edgecolors="black", linewidth=0.7, zorder=6,
        )
        ax.annotate(
            f"{r['city']} ({uid})",
            (r["longitude"], r["latitude"]),
            xytext=(6, 5), textcoords="offset points",
            fontsize=8.5, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="#e74c3c", alpha=0.88),
            zorder=7,
        )

    ax.set_xlim(67, 98.5)
    ax.set_ylim(6, 38)
    ax.set_aspect("equal", adjustable="box")
    ax.set_title(
        f"India Local Steel Supply Network ({len(sub_ind):,} Nodes, {len(local_edges):,} Edges | Indian Standard Boundary)",
        fontsize=12.5, fontweight="bold",
    )
    ax.set_xlabel("Longitude (°E)")
    ax.set_ylabel("Latitude (°N)")
    _add_legend(ax, "Focal Steel Network Node")

    plt.tight_layout(pad=1.5)
    fig.savefig(out_img, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved local India map to {out_img}")

    _build_plotly_map(
        sub_ind,
        local_edges,
        coord_map,
        india_geojson,
        title=f"India Local Steel Supply Network ({len(sub_ind):,} Nodes, {len(local_edges):,} Edges | Indian Standard Boundary)",
        out_html=out_html,
        india_focus=True,
    )
    return out_img


def plot_maps(
    nodes_path: Path = NODES_PATH,
    edges_path: Path = EDGES_PATH,
    out_global: Path = OUT_GLOBAL_IMG,
    out_local: Path = OUT_LOCAL_IMG,
    render_global: bool = True,
    render_local: bool = True,
    local_only_corridors: bool = False,
) -> None:
    """Load graph CSVs and Indian-standard boundaries, then save PNG + HTML maps."""
    if not nodes_path.exists():
        raise FileNotFoundError(f"Graph nodes file not found: {nodes_path}")
    if not edges_path.exists():
        raise FileNotFoundError(f"Graph edges file not found: {edges_path}")

    out_global.parent.mkdir(parents=True, exist_ok=True)
    out_local.parent.mkdir(parents=True, exist_ok=True)

    nodes_df = pd.read_csv(nodes_path)
    edges_df = pd.read_csv(edges_path)
    if local_only_corridors:
        india_uids = set(nodes_df[(nodes_df["country"] == "India") | (nodes_df["uid"] == "HUB_ORE_IND")]["uid"])
        edges_df = edges_df[edges_df["src"].isin(india_uids) | edges_df["dst"].isin(india_uids)].copy()
        connected_uids = india_uids | set(edges_df["src"]) | set(edges_df["dst"])
        nodes_df = nodes_df[nodes_df["uid"].isin(connected_uids)].copy()

    coord_map = nodes_df.set_index("uid")[["longitude", "latitude"]].to_dict("index")

    plt.style.use("seaborn-v0_8-whitegrid")
    world_gdf, india_gdf, india_geojson = _load_basemaps()

    if render_global:
        plot_global_map(nodes_df, edges_df, coord_map, world_gdf, india_gdf, india_geojson, out_global)
    if render_local:
        plot_local_india_map(nodes_df, edges_df, coord_map, world_gdf, india_gdf, india_geojson, out_local)


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot Phase 2 global and local India supply chain maps.")
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Filter interactive/global view to India + connected import corridors.",
    )
    parser.add_argument("--global-only", action="store_true", help="Only render the global map.")
    args = parser.parse_args()

    plot_maps(
        render_global=True,
        render_local=not args.global_only,
        local_only_corridors=args.local_only,
    )


if __name__ == "__main__":
    main()