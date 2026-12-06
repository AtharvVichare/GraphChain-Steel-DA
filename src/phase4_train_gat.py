import os

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

try:
    from torch_geometric.nn import GATConv
    HAS_PYG = True
except ImportError:
    HAS_PYG = False

BASE_DIR = Path(__file__).resolve().parent.parent
NODES_PATH = BASE_DIR / "data" / "processed" / "graph_nodes_phase2.csv"
EDGES_PATH = BASE_DIR / "data" / "processed" / "graph_edges_phase2.csv"
TELEMETRY_PATH = BASE_DIR / "data" / "processed" / "historical_telemetry_365d.csv"
MODEL_OUT = BASE_DIR / "models" / "steel_gat_model.pt"

TIER_CODE_MAP = {
    "Tier-0 Raw Material Hub": 0.0,
    "Logistics Port": 1.0,
    "Chokepoint Waypoint": 2.0,
    "Tier-1 Upstream (Raw Material)": 3.0,
    "Tier-2 Midstream (Crude Steel)": 4.0,
    "Tier-3 Downstream (Finishing)": 5.0,
    "Unclassified Facility": 6.0,
}


class PurePyTorchGATLayer(nn.Module):
    """Fallback multi-head Graph Attention layer matching PyG GATConv state_dict keys."""

    def __init__(self, in_dim: int, out_dim: int, heads: int = 4, concat: bool = True, dropout: float = 0.1):
        super().__init__()
        self.heads = heads
        self.out_dim = out_dim
        self.concat = concat
        self.lin = nn.Linear(in_dim, heads * out_dim, bias=False)
        self.att_src = nn.Parameter(torch.empty(1, heads, out_dim))
        self.att_dst = nn.Parameter(torch.empty(1, heads, out_dim))
        self.bias = nn.Parameter(torch.zeros(heads * out_dim if concat else out_dim))
        nn.init.xavier_uniform_(self.lin.weight)
        nn.init.xavier_uniform_(self.att_src)
        nn.init.xavier_uniform_(self.att_dst)
        self.dropout = nn.Dropout(dropout)
        self.leaky_relu = nn.LeakyReLU(0.2)

    def forward(self, x: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
        n_nodes = x.size(0)
        h = self.lin(x).view(n_nodes, self.heads, self.out_dim)

        # Match GATConv(add_self_loops=True)
        loop_idx = torch.arange(n_nodes, device=edge_index.device)
        self_loops = torch.stack([loop_idx, loop_idx], dim=0)
        ei = torch.cat([edge_index, self_loops], dim=1)
        src, dst = ei[0], ei[1]

        e_src = (h * self.att_src).sum(dim=-1)
        e_dst = (h * self.att_dst).sum(dim=-1)
        scores = self.leaky_relu(e_src[src] + e_dst[dst])

        scores_max = torch.full((n_nodes, self.heads), -1e9, device=x.device)
        scores_max.scatter_reduce_(0, dst.unsqueeze(-1).expand(-1, self.heads), scores, reduce="amax", include_self=True)
        exp_scores = torch.exp(scores - scores_max[dst])
        denom = torch.zeros((n_nodes, self.heads), device=x.device)
        denom.index_add_(0, dst, exp_scores)
        alpha = self.dropout(exp_scores / (denom[dst] + 1e-12))

        out = torch.zeros((n_nodes, self.heads, self.out_dim), device=x.device)
        out.index_add_(0, dst, h[src] * alpha.unsqueeze(-1))
        res = out.reshape(n_nodes, self.heads * self.out_dim) if self.concat else out.mean(dim=1)
        return res + self.bias


class SteelSupplyGAT(nn.Module):
    """2-layer multi-head Graph Attention Network for 72h disruption & fuel penalty."""

    def __init__(self, in_channels: int, hidden_channels: int = 16, heads: int = 4, dropout: float = 0.1):
        super().__init__()
        if HAS_PYG:
            self.conv1 = GATConv(in_channels, hidden_channels, heads=heads, concat=True, dropout=dropout)
            self.conv2 = GATConv(hidden_channels * heads, 2, heads=2, concat=False, dropout=dropout)
        else:
            self.conv1 = PurePyTorchGATLayer(in_channels, hidden_channels, heads=heads, concat=True, dropout=dropout)
            self.conv2 = PurePyTorchGATLayer(hidden_channels * heads, 2, heads=2, concat=False, dropout=dropout)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
        h = F.elu(self.conv1(x, edge_index))
        h = self.dropout(h)
        return self.conv2(h, edge_index)


def build_daily_snapshots(
    nodes_path: Path = NODES_PATH,
    edges_path: Path = EDGES_PATH,
    telemetry_path: Path = TELEMETRY_PATH,
) -> dict:
    """Build daily node feature tensors, edge_index, and targets from Phase 2–3 CSVs."""
    for p in (nodes_path, edges_path, telemetry_path):
        if not p.exists():
            raise FileNotFoundError(f"Required input file not found: {p}")

    nodes_df = pd.read_csv(nodes_path)
    edges_df = pd.read_csv(edges_path)
    tel_df = pd.read_csv(telemetry_path)

    uid_list = nodes_df["uid"].tolist()
    uid_to_idx = {u: i for i, u in enumerate(uid_list)}
    n_nodes = len(uid_list)

    valid_edges = edges_df[edges_df["src"].isin(uid_to_idx) & edges_df["dst"].isin(uid_to_idx)]
    src_idx = valid_edges["src"].map(uid_to_idx).to_numpy(dtype=np.int64)
    dst_idx = valid_edges["dst"].map(uid_to_idx).to_numpy(dtype=np.int64)
    edge_index = torch.tensor(np.vstack([src_idx, dst_idx]), dtype=torch.long)

    cap_log = np.log1p(pd.to_numeric(nodes_df["capacity_mtpa"], errors="coerce").fillna(0.0).to_numpy())
    margin = pd.to_numeric(nodes_df["hourly_margin_cr"], errors="coerce").fillna(0.0).to_numpy()
    pr = pd.to_numeric(nodes_df["pagerank_score"], errors="coerce").fillna(0.0).to_numpy()
    bt = pd.to_numeric(nodes_df["betweenness_score"], errors="coerce").fillna(0.0).to_numpy()
    focal_col = "is_focal_network" if "is_focal_network" in nodes_df.columns else "is_amns_network"
    is_focal = nodes_df[focal_col].astype(float).to_numpy() if focal_col in nodes_df.columns else np.zeros(n_nodes)
    tier_code = nodes_df["supply_chain_tier"].map(TIER_CODE_MAP).fillna(6.0).to_numpy()
    static_x = np.column_stack([cap_log, margin, pr, bt, is_focal, tier_code]).astype(np.float32)

    tel_df = tel_df[tel_df["dst"].isin(uid_to_idx)].copy()
    tel_df["dst_idx"] = tel_df["dst"].map(uid_to_idx)
    bom = tel_df["bom_ratio"].clip(lower=1e-4)
    tel_df["w_delay"] = bom * tel_df["delay_days"]
    tel_df["w_moisture"] = bom * tel_df["moisture_pct"]
    tel_df["w_buffer"] = bom * tel_df["buffer_days_remaining"]
    tel_df["bom_w"] = bom

    agg = tel_df.groupby(["day", "dst_idx"], as_index=False).agg(
        sum_bom=("bom_w", "sum"),
        sum_delay=("w_delay", "sum"),
        sum_moisture=("w_moisture", "sum"),
        sum_buffer=("w_buffer", "sum"),
        is_monsoon=("is_monsoon", "max"),
        disruption_prob_72h=("disruption_prob_72h", "max"),
        fuel_penalty_kg_t=("fuel_penalty_kg_t", "mean"),
    )
    agg["delay_feat"] = agg["sum_delay"] / agg["sum_bom"]
    agg["moisture_feat"] = agg["sum_moisture"] / agg["sum_bom"]
    agg["buffer_feat"] = agg["sum_buffer"] / agg["sum_bom"]

    days = np.sort(agg["day"].unique())
    day_to_t = {int(d): i for i, d in enumerate(days)}
    n_days = len(days)

    x_seq = np.zeros((n_days, n_nodes, static_x.shape[1] + 4), dtype=np.float32)
    x_seq[:, :, :static_x.shape[1]] = static_x[None, :, :]
    y_seq = np.zeros((n_days, n_nodes, 2), dtype=np.float32)
    mask_seq = np.zeros((n_days, n_nodes), dtype=bool)

    t_idx = agg["day"].map(day_to_t).to_numpy()
    n_idx = agg["dst_idx"].to_numpy()
    x_seq[t_idx, n_idx, static_x.shape[1] + 0] = agg["delay_feat"].to_numpy(dtype=np.float32)
    x_seq[t_idx, n_idx, static_x.shape[1] + 1] = agg["moisture_feat"].to_numpy(dtype=np.float32)
    x_seq[t_idx, n_idx, static_x.shape[1] + 2] = agg["buffer_feat"].to_numpy(dtype=np.float32)
    x_seq[t_idx, n_idx, static_x.shape[1] + 3] = agg["is_monsoon"].to_numpy(dtype=np.float32)

    y_seq[t_idx, n_idx, 0] = agg["disruption_prob_72h"].to_numpy(dtype=np.float32)
    y_seq[t_idx, n_idx, 1] = agg["fuel_penalty_kg_t"].to_numpy(dtype=np.float32)
    mask_seq[t_idx, n_idx] = True

    return {
        "x_seq": x_seq,
        "y_seq": y_seq,
        "mask_seq": mask_seq,
        "edge_index": edge_index,
        "days": days,
        "uid_to_idx": uid_to_idx,
    }


def train_and_evaluate(
    epochs: int = 45,
    lr: float = 0.005,
    train_ratio: float = 0.8,
    model_out: Path = MODEL_OUT,
) -> dict:
    """Train 2-layer multi-head GAT and evaluate MSE/MAE on held-out days."""
    torch.manual_seed(42)
    np.random.seed(42)

    data = build_daily_snapshots()
    x_seq = data["x_seq"]
    y_seq = data["y_seq"]
    mask_seq = data["mask_seq"]
    edge_index = data["edge_index"]
    days = data["days"]
    uid_to_idx = data["uid_to_idx"]

    n_days = len(days)
    split_idx = int(n_days * train_ratio)

    train_x = x_seq[:split_idx]
    feat_mean = train_x.mean(axis=(0, 1), keepdims=True)
    feat_std = train_x.std(axis=(0, 1), keepdims=True) + 1e-6
    x_norm = (x_seq - feat_mean) / feat_std

    target_scale = np.array([1.0, 20.0], dtype=np.float32)

    x_tensor = torch.from_numpy(x_norm)
    y_tensor = torch.from_numpy(y_seq / target_scale[None, None, :])
    mask_tensor = torch.from_numpy(mask_seq)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = SteelSupplyGAT(in_channels=x_seq.shape[2], hidden_channels=16, heads=4, dropout=0.1).to(device)
    edge_index = edge_index.to(device)
    x_tensor = x_tensor.to(device)
    y_tensor = y_tensor.to(device)
    mask_tensor = mask_tensor.to(device)
    scale_t = torch.tensor(target_scale, device=device)

    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    criterion = nn.MSELoss()

    print(f"Using PyG GATConv: {HAS_PYG} | Device: {device} | Nodes: {x_seq.shape[1]} | Edges: {edge_index.shape[1]}")
    print(f"Train days: {split_idx} (Day {days[0]}..{days[split_idx - 1]}) | Val days: {n_days - split_idx} (Day {days[split_idx]}..{days[-1]})")

    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        for t in range(split_idx):
            optimizer.zero_grad()
            preds = model(x_tensor[t], edge_index)
            m = mask_tensor[t]
            loss = criterion(preds[m], y_tensor[t][m])
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item())

        if epoch == 1 or epoch % 10 == 0 or epoch == epochs:
            train_mse = total_loss / split_idx
            val_metrics = _evaluate_split(model, x_tensor[split_idx:], y_tensor[split_idx:], mask_tensor[split_idx:], edge_index, scale_t)
            print(
                f"Epoch {epoch:02d}/{epochs} | Train Scaled MSE: {train_mse:.5f} | "
                f"Val Prob MSE: {val_metrics['prob_mse']:.5f}, MAE: {val_metrics['prob_mae']:.4f} | "
                f"Val Fuel MSE: {val_metrics['fuel_mse']:.4f}, MAE: {val_metrics['fuel_mae']:.4f}"
            )

    val_metrics = _evaluate_split(model, x_tensor[split_idx:], y_tensor[split_idx:], mask_tensor[split_idx:], edge_index, scale_t)

    model_out.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "in_channels": x_seq.shape[2],
            "hidden_channels": 16,
            "heads": 4,
            "feat_mean": feat_mean.squeeze(),
            "feat_std": feat_std.squeeze(),
            "target_scale": target_scale,
            "uid_to_idx": uid_to_idx,
            "val_metrics": val_metrics,
        },
        model_out,
    )
    print(f"\nSaved trained GAT model to {model_out}")

    if "GASTIND0001" in uid_to_idx:
        g_idx = uid_to_idx["GASTIND0001"]
        model.eval()
        print("\nSample held-out predictions for GASTIND0001:")
        with torch.no_grad():
            for offset in (0, 15, 30, 45, 60):
                t = split_idx + offset
                if t >= n_days:
                    break
                pred_raw = model(x_tensor[t], edge_index)[g_idx] * scale_t
                p_prob = float(torch.clamp(pred_raw[0], 0.0, 1.0).item())
                p_fuel = float(torch.clamp(pred_raw[1], min=0.0).item())
                a_prob = float(y_seq[t, g_idx, 0])
                a_fuel = float(y_seq[t, g_idx, 1])
                print(
                    f"  Day {int(days[t]):3d} | "
                    f"Disruption Prob -> Pred: {p_prob:.4f}, Actual: {a_prob:.4f} | "
                    f"Fuel Penalty (kg/t) -> Pred: {p_fuel:.2f}, Actual: {a_fuel:.2f}"
                )

    return val_metrics


@torch.no_grad()
def _evaluate_split(
    model: nn.Module,
    x_split: torch.Tensor,
    y_split_scaled: torch.Tensor,
    mask_split: torch.Tensor,
    edge_index: torch.Tensor,
    scale_t: torch.Tensor,
) -> dict:
    """Compute MSE and MAE in original units on a held-out day slice."""
    model.eval()
    all_preds, all_targets = [], []
    for t in range(x_split.size(0)):
        preds_raw = model(x_split[t], edge_index) * scale_t
        preds_raw[:, 0] = torch.clamp(preds_raw[:, 0], 0.0, 1.0)
        preds_raw[:, 1] = torch.clamp(preds_raw[:, 1], min=0.0)
        targets_raw = y_split_scaled[t] * scale_t
        m = mask_split[t]
        all_preds.append(preds_raw[m])
        all_targets.append(targets_raw[m])

    p = torch.cat(all_preds, dim=0)
    y = torch.cat(all_targets, dim=0)
    diff = p - y
    return {
        "prob_mse": float((diff[:, 0] ** 2).mean().item()),
        "prob_mae": float(diff[:, 0].abs().mean().item()),
        "fuel_mse": float((diff[:, 1] ** 2).mean().item()),
        "fuel_mae": float(diff[:, 1].abs().mean().item()),
    }


def main() -> None:
    train_and_evaluate()


if __name__ == "__main__":
    main()
