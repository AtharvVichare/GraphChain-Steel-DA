from pathlib import Path
import unicodedata
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_PATH = BASE_DIR / "data" / "raw" / "SFI-Global-Steel-Database-July-2021-2.xlsx"
OUT_PATH = BASE_DIR / "data" / "processed" / "dim_steel_plants_enriched.csv"

KEEP_COLS = [
    "uid", "city", "state", "country", "iso3", "region", "sub_region",
    "latitude", "longitude", "status", "plant_type",
    "primary_production_type", "primary_product", "capacity",
    "owner_name", "parent_name",
]

TEXT_COLS = [
    "city", "state", "country", "region", "sub_region", "status",
    "plant_type", "primary_production_type", "primary_product",
    "owner_name", "parent_name",
]

FOCAL_PLANT_FIXES = {
    "GASTIND0001": {"plant_type": "Integrated",    "primary_production_type": "BF",      "primary_product": "Crude Steel",       "capacity": 9.6},
    "GASTIND0002": {"plant_type": "Downstream",    "primary_production_type": "Rolling", "primary_product": "Finished Products", "capacity": 1.2},
    "GASTIND0003": {"plant_type": "Pelletisation", "primary_production_type": "Pellet",  "primary_product": "Pellets",           "capacity": 8.0},
    "GASTIND0004": {"plant_type": "Pelletisation", "primary_production_type": "Pellet",  "primary_product": "Pellets",           "capacity": 12.0},
}

TIER_MAP = {
    "Coke": "Tier-1 Upstream (Raw Material)",
    "Pelletisation": "Tier-1 Upstream (Raw Material)",
    "DRI": "Tier-1 Upstream (Raw Material)",
    "Integrated": "Tier-2 Midstream (Crude Steel)",
    "Integrated and Mini-Mill": "Tier-2 Midstream (Crude Steel)",
    "Mini-Mill": "Tier-2 Midstream (Crude Steel)",
    "Downstream": "Tier-3 Downstream (Finishing)",
    "Unclassified": "Unclassified Facility",
}

TIER_MARGIN_FACTOR = {
    "Tier-1 Upstream (Raw Material)": 0.03,
    "Tier-2 Midstream (Crude Steel)": 0.05,
    "Tier-3 Downstream (Finishing)": 0.08,
    "Unclassified Facility": 0.04,
}

RAW_MATERIALS_MAP = {
    "Integrated_BF_BOF": "Coking Coal, Iron Ore/Pellets, Limestone",
    "Hybrid_BF_EAF": "Coking Coal, Iron Ore/Pellets, Scrap, Ferroalloys",
    "Electric_EAF_IF": "Scrap, DRI/Pig Iron, Ferroalloys",
    "Raw_Feed_Prep": "Iron Ore Fines / Thermal & Coking Coal",
    "Downstream_Finishing": "Crude Steel / Slabs / Coils, Zinc/Alloys",
    "Unclassified": "General Steel Inputs",
}


def map_process_family(prod_type: object) -> str:
    """Map primary_production_type to a standardized steelmaking process_family."""
    if pd.isna(prod_type):
        return "Unclassified"
    text = str(prod_type).strip().upper()
    if not text or text == "UNCLASSIFIED":
        return "Unclassified"

    has_bf_bof = any(tok in text for tok in ("BF", "BOF", "OHF"))
    has_eaf_if = any(tok in text for tok in ("EAF", "IF"))

    if has_bf_bof and has_eaf_if:
        return "Hybrid_BF_EAF"
    if has_bf_bof:
        return "Integrated_BF_BOF"
    if has_eaf_if or "DRI" in text:
        return "Electric_EAF_IF"
    if any(tok in text for tok in ("PELLET", "COKE", "SINTER")):
        return "Raw_Feed_Prep"
    if any(tok in text for tok in ("ROLLING", "COATING", "FINISHING", "DOWNSTREAM")):
        return "Downstream_Finishing"
    return "Unclassified"


def normalize_ascii_name(value: object) -> str:
    """Strip whitespace and normalize Unicode company names to ASCII."""
    if pd.isna(value):
        return ""
    normalized = unicodedata.normalize("NFKD", str(value))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return " ".join(ascii_text.split())


def clean_nodes(raw_path: Path = RAW_PATH, out_path: Path = OUT_PATH) -> pd.DataFrame:
    """Load, clean, enrich, and export steel plant node dimension data."""
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw dataset not found at: {raw_path}")

    out_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Load raw Excel file
    df = pd.read_excel(raw_path, sheet_name="SFI_ALD_Steel_Database")

    # 2. Keep core columns required for Graph ML & Power BI Star Schema
    dim_plants = df[KEEP_COLS].copy()

    # 3. Standardize text (fixes trailing spaces like 'Rolling ' -> 'Rolling')
    for col in TEXT_COLS:
        dim_plants[col] = dim_plants[col].astype(str).str.strip()
        dim_plants.loc[dim_plants[col].isin(["nan", "None", ""]), col] = np.nan

    # 4. Enrich the 4 focal India facilities
    for uid, updates in FOCAL_PLANT_FIXES.items():
        mask = dim_plants["uid"] == uid
        for col, val in updates.items():
            dim_plants.loc[mask, col] = val

    # 5. Fill remaining missing categorical values explicitly
    dim_plants["city"] = dim_plants["city"].fillna("Unknown City")
    dim_plants["state"] = dim_plants["state"].fillna("Unknown State")
    dim_plants["owner_name"] = dim_plants["owner_name"].fillna("Independent / Unlisted")
    dim_plants["parent_name"] = dim_plants["parent_name"].fillna(dim_plants["owner_name"])
    dim_plants["plant_type"] = dim_plants["plant_type"].fillna("Unclassified")
    dim_plants["primary_production_type"] = dim_plants["primary_production_type"].fillna("Unclassified")
    dim_plants["primary_product"] = dim_plants["primary_product"].fillna("Unclassified")

    # 6. Assign Supply Chain Tier (used to direct edges in Phase 2)
    dim_plants["supply_chain_tier"] = (
        dim_plants["plant_type"].map(TIER_MAP).fillna("Unclassified Facility")
    )

    # 7. Vectorized median capacity imputation by plant_type + audit flag
    dim_plants["capacity"] = pd.to_numeric(dim_plants["capacity"], errors="coerce")
    dim_plants["capacity_is_imputed"] = dim_plants["capacity"].isna()
    overall_median = dim_plants["capacity"].median()
    type_medians = dim_plants.groupby("plant_type")["capacity"].transform("median")
    dim_plants["capacity_mtpa"] = (
        dim_plants["capacity"]
        .fillna(type_medians)
        .fillna(overall_median)
        .round(3)
    )

    # 8. Estimate hourly financial margin exposure (INR Crores / hour)
    dim_plants["hourly_margin_cr"] = (
        dim_plants["capacity_mtpa"] * dim_plants["supply_chain_tier"].map(TIER_MARGIN_FACTOR)
    ).round(4)

    # 9. Tag focal steel network for quick Power BI filtering
    dim_plants["is_focal_network"] = (
        dim_plants["owner_name"].str.contains("Essar|ArcelorMittal", case=False, na=False)
        | dim_plants["parent_name"].str.contains("ArcelorMittal|Nippon", case=False, na=False)
    )

    # 10. Flag missing geographical coordinates before saving
    dim_plants["location_is_missing"] = (
        dim_plants["latitude"].isna() | dim_plants["longitude"].isna()
    )

    # 11. Map process_family and key_raw_materials from primary_production_type
    dim_plants["process_family"] = dim_plants["primary_production_type"].map(map_process_family)
    dim_plants["key_raw_materials"] = (
        dim_plants["process_family"].map(RAW_MATERIALS_MAP).fillna("General Steel Inputs")
    )

    # 12. Add operating flag and ASCII-normalized parent company name
    dim_plants["is_operating"] = dim_plants["status"] == "Operating"
    dim_plants["clean_company_name"] = dim_plants["parent_name"].map(normalize_ascii_name)

    dim_plants.drop(columns=["capacity"], inplace=True)
    dim_plants.to_csv(out_path, index=False)

    # Data quality audit
    audit = pd.DataFrame({
        "missing_count": dim_plants.isna().sum(),
        "missing_percentage": (dim_plants.isna().mean() * 100).round(2),
    })
    print(audit[audit["missing_count"] > 0])
    print("\nprocess_family counts:")
    print(dim_plants["process_family"].value_counts(dropna=False))
    print("\nis_operating counts:")
    print(dim_plants["is_operating"].value_counts(dropna=False))
    print("\ncapacity_is_imputed counts:")
    print(dim_plants["capacity_is_imputed"].value_counts(dropna=False))
    print("Missing locations:", int(dim_plants["location_is_missing"].sum()))
    print("Missing supply chain tiers:", int(dim_plants["supply_chain_tier"].isna().sum()))
    print(f"Saved {out_path} | Shape: {dim_plants.shape} | Nulls: {int(dim_plants.isna().sum().sum())}")

    return dim_plants


def main() -> None:
    clean_nodes()


if __name__ == "__main__":
    main()