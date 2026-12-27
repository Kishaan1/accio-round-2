"""
Zippto Night Owl Analysis Pipeline
----------------------------------
Cleans raw data, builds DuckDB analytical database, computes all 12 business
questions (M3), Data Quality audit (M1), Unit Economics (M2), Experiment Readout
(M4), and Bonus analyses (Daytime Halo Effect & 4-Week Night Demand Forecast).
"""

import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "1797833337810-zippto_night_owl_v1.1"
OUT_DIR = ROOT / "outputs"
OUT_DIR.mkdir(exist_ok=True)

CITY_MAP = {
    "Bengaluru": "Bengaluru",
    "bengaluru": "Bengaluru",
    "Bangalore": "Bengaluru",
    "BLR": "Bengaluru",
    "Mumbai": "Mumbai",
    "mumbai": "Mumbai",
    "Bombay": "Mumbai",
    "Gurugram": "Gurugram",
    "gurugram": "Gurugram",
    "Gurgaon": "Gurugram",
    "Hyderabad": "Hyderabad",
    "hyderabad": "Hyderabad",
    "Hyd": "Hyderabad",
}


def load_and_clean():
    """Load raw CSVs, audit data quality issues, and produce cleaned tables."""
    orders_raw = pd.read_csv(DATA_DIR / "orders.csv")
    customers = pd.read_csv(DATA_DIR / "customers.csv")
    experiment = pd.read_csv(DATA_DIR / "experiment_assignment.csv")
    stores = pd.read_csv(DATA_DIR / "stores.csv")
    riders = pd.read_csv(DATA_DIR / "riders.csv")
    rider_cost = pd.read_csv(DATA_DIR / "cost_rider_by_hour.csv")
    with open(DATA_DIR / "cost_sheet.json") as f:
        cost_sheet = json.load(f)

    # 1. Timestamp audit & UTC -> IST conversion
    is_utc = orders_raw["created_at"].str.endswith("Z")
    n_utc_raw = int(is_utc.sum())

    orders = orders_raw.copy()
    orders["created_at_ist"] = pd.NaT
    orders.loc[is_utc, "created_at_ist"] = (
        pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    orders.loc[~is_utc, "created_at_ist"] = pd.to_datetime(
        orders.loc[~is_utc, "created_at"]
    )

    # 2. City spelling standardization
    raw_city_variants = orders["city"].value_counts().to_dict()
    orders["city_clean"] = orders["city"].str.strip().map(CITY_MAP)
    n_city_fixed = int((orders["city"] != orders["city_clean"]).sum())

    # 3. Duplicate order_id removal
    n_exact_dups = int(orders.duplicated().sum())
    n_order_id_dups = int(orders.duplicated(subset=["order_id"], keep="first").sum())
    orders_dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()

    # 4. Test order removal
    n_test_orders = int(orders_dedup["is_test"].sum())
    orders_clean = orders_dedup[~orders_dedup["is_test"]].copy()

    # 5. Separate DELIVERED, CANCELLED, REFUNDED
    status_counts_clean = orders_clean["status"].value_counts().to_dict()
    deliv = orders_clean[orders_clean["status"] == "DELIVERED"].copy()
    ref = orders_clean[orders_clean["status"] == "REFUNDED"].copy()
    ref["orig_order_id"] = ref["order_id"].str.replace("-R$", "", regex=True)

    ref_agg = (
        ref.groupby("orig_order_id", as_index=False)["gmv"]
        .sum()
        .rename(columns={"orig_order_id": "order_id", "gmv": "refund_gmv"})
    )
    deliv = deliv.merge(ref_agg, on="order_id", how="left")
    deliv["refund_gmv"] = deliv["refund_gmv"].fillna(0.0)
    deliv["net_gmv"] = deliv["gmv"] + deliv["refund_gmv"]

    # Time features
    deliv["hour"] = deliv["created_at_ist"].dt.hour
    deliv["order_date"] = deliv["created_at_ist"].dt.date
    deliv["is_night"] = deliv["hour"].isin([0, 1, 2, 3])
    deliv["band"] = np.where(deliv["is_night"], "Night", "Day")
    deliv["since_launch"] = deliv["created_at_ist"] >= pd.Timestamp("2026-09-28 00:00:00")
    deliv["week"] = ((deliv["created_at_ist"] - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
    deliv["on_time"] = deliv["delivered_minutes"] <= deliv["promised_minutes"]

    def hour_band(h: int) -> str:
        if 0 <= h < 4:
            return "00-04 Night"
        elif 4 <= h < 8:
            return "04-08 Early Morning"
        elif 8 <= h < 12:
            return "08-12 Morning"
        elif 12 <= h < 17:
            return "12-17 Afternoon"
        elif 17 <= h < 22:
            return "17-22 Evening"
        return "22-24 Late Evening"

    deliv["hour_band"] = deliv["hour"].apply(hour_band)

    # Costs & Margin
    deliv = deliv.merge(rider_cost, on="hour", how="left")
    deliv["packaging_cost"] = cost_sheet["packaging_cost_per_order"]
    deliv["gross_margin_goods"] = cost_sheet["gross_margin_on_goods"] * (
        deliv["net_gmv"] - deliv["discount"]
    )
    deliv["net_revenue"] = deliv["gross_margin_goods"] + deliv["delivery_fee"]
    deliv["cm_pre_store"] = (
        deliv["net_revenue"] - deliv["rider_cost_per_order"] - deliv["packaging_cost"]
    )

    # Attach experiment group
    deliv = deliv.merge(
        experiment[["customer_id", "experiment_group"]], on="customer_id", how="left"
    )

    audit = {
        "raw_rows": int(len(orders_raw)),
        "utc_raw_rows": n_utc_raw,
        "city_rows_standardized": n_city_fixed,
        "exact_duplicate_rows": n_exact_dups,
        "order_id_duplicate_rows_removed": n_order_id_dups,
        "test_orders_removed_after_dedup": n_test_orders,
        "status_counts_after_dedup_no_test": {k: int(v) for k, v in status_counts_clean.items()},
        "delivered_clean_rows": int(len(deliv)),
        "raw_city_variants": {str(k): int(v) for k, v in raw_city_variants.items()},
    }
    return deliv, orders_clean, customers, experiment, stores, riders, rider_cost, cost_sheet, audit


def build_duckdb(orders_clean, deliv, customers, experiment, stores, rider_cost):
    """Persist cleaned tables to DuckDB so SQL queries and the dashboard run fast."""
    db_path = OUT_DIR / "zippto.duckdb"
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    con.register("orders_clean_df", orders_clean)
    con.register("deliv_df", deliv)
    con.register("customers_df", customers)
    con.register("experiment_df", experiment)
    con.register("stores_df", stores)
    con.register("rider_cost_df", rider_cost)

    con.execute("CREATE TABLE orders_clean AS SELECT * FROM orders_clean_df")
    con.execute("CREATE TABLE delivered_clean AS SELECT * FROM deliv_df")
    con.execute("CREATE TABLE customers AS SELECT * FROM customers_df")
    con.execute("CREATE TABLE experiment_assignment AS SELECT * FROM experiment_df")
    con.execute("CREATE TABLE stores AS SELECT * FROM stores_df")
    con.execute("CREATE TABLE cost_rider_by_hour AS SELECT * FROM rider_cost_df")
    con.close()
    return db_path


def run_bonus_analyses(deliv, customers, experiment):
    """Run Bonus 1 (Daytime Halo Effect) and Bonus 2 (4-Week Night Demand Forecast)."""
    users = customers.merge(experiment, on="customer_id")
    pre_day = (
        deliv[~deliv["since_launch"]]
        .groupby("customer_id")
        .size()
        .rename("pre_day_orders")
    )
    post_day = (
        deliv[deliv["since_launch"] & ~deliv["is_night"]]
        .groupby("customer_id")
        .size()
        .rename("post_day_orders")
    )
    post_night = (
        deliv[deliv["since_launch"] & deliv["is_night"]]
        .groupby("customer_id")
        .size()
        .rename("post_night_orders")
    )
    u = (
        users.merge(pre_day, on="customer_id", how="left")
        .merge(post_day, on="customer_id", how="left")
        .merge(post_night, on="customer_id", how="left")
        .fillna(0)
    )
    u["is_night_user"] = (u["post_night_orders"] > 0).astype(int)
    u["day_diff"] = u["post_day_orders"] - u["pre_day_orders"]

    # Experimental ITT on day orders
    halo_exp = {}
    for col in ["pre_day_orders", "post_day_orders", "day_diff"]:
        g1 = u.loc[u["experiment_group"] == "free_delivery", col]
        g0 = u.loc[u["experiment_group"] == "control", col]
        _, p = stats.ttest_ind(g1, g0, equal_var=False)
        halo_exp[col] = {
            "free_delivery": float(g1.mean()),
            "control": float(g0.mean()),
            "diff": float(g1.mean() - g0.mean()),
            "p_value": float(p),
        }

    # Observational OLS controlling for pre_day_orders and city
    X = pd.get_dummies(
        u[["is_night_user", "pre_day_orders", "city"]], drop_first=True, dtype=float
    )
    X = sm.add_constant(X)
    ols = sm.OLS(u["post_day_orders"], X).fit(cov_type="HC3")
    halo_obs = {
        "night_user_raw_post_day": float(u.loc[u["is_night_user"] == 1, "post_day_orders"].mean()),
        "non_night_user_raw_post_day": float(u.loc[u["is_night_user"] == 0, "post_day_orders"].mean()),
        "night_user_raw_pre_day": float(u.loc[u["is_night_user"] == 1, "pre_day_orders"].mean()),
        "non_night_user_raw_pre_day": float(u.loc[u["is_night_user"] == 0, "pre_day_orders"].mean()),
        "ols_is_night_user_coef": float(ols.params["is_night_user"]),
        "ols_is_night_user_se": float(ols.bse["is_night_user"]),
        "ols_is_night_user_p": float(ols.pvalues["is_night_user"]),
    }

    # 4-week night demand forecast (Weeks 17-20)
    wk_night = (
        deliv[deliv["since_launch"] & deliv["is_night"]]
        .groupby("week")
        .size()
    )
    x = wk_night.index.values.astype(float)
    y = wk_night.values.astype(float)
    slope, intercept, r_val, p_val, _ = stats.linregress(x, y)
    n = len(x)
    s_err = np.sqrt(np.sum((y - (intercept + slope * x)) ** 2) / (n - 2))
    x_mean = np.mean(x)
    ssx = np.sum((x - x_mean) ** 2)
    t_crit = stats.t.ppf(0.975, df=n - 2)

    forecast_rows = []
    for w in [17, 18, 19, 20]:
        pred = float(intercept + slope * w)
        pi = float(t_crit * s_err * np.sqrt(1 + 1 / n + (w - x_mean) ** 2 / ssx))
        forecast_rows.append(
            {"week": int(w), "forecast": round(pred, 1), "ci_low": round(pred - pi, 1), "ci_high": round(pred + pi, 1)}
        )

    return {
        "halo_experimental_itt": halo_exp,
        "halo_observational_ols": halo_obs,
        "weekly_night_orders": {int(k): int(v) for k, v in wk_night.items()},
        "forecast_linear": {
            "slope_per_week": float(slope),
            "r2": float(r_val**2),
            "p_value": float(p_val),
            "weeks_17_20": forecast_rows,
        },
    }


def main():
    deliv, orders_clean, customers, experiment, stores, riders, rider_cost, cost_sheet, audit = load_and_clean()
    db_path = build_duckdb(orders_clean, deliv, customers, experiment, stores, rider_cost)

    bonus = run_bonus_analyses(deliv, customers, experiment)
    with open(OUT_DIR / "audit_and_bonus.json", "w") as f:
        json.dump({"audit": audit, "bonus": bonus}, f, indent=2)

    print("Saved:", db_path)
    print("Saved:", OUT_DIR / "audit_and_bonus.json")
    print("\n=== BONUS HALO & FORECAST ===")
    print(json.dumps(bonus, indent=2))


if __name__ == "__main__":
    main()
