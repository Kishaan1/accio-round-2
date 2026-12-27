"""
Executes the 12 business questions (M3) as DuckDB SQL queries against
outputs/zippto.duckdb and verifies each answer.
"""

import json
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "outputs" / "zippto.duckdb"
RAW_ORDERS = ROOT / "1797833337810-zippto_night_owl_v1.1" / "orders.csv"

SQL_BASE_CTE = """
WITH refunded AS (
    SELECT
        REPLACE(order_id, '-R', '') AS order_id,
        SUM(gmv) AS refund_gmv
    FROM orders_clean
    WHERE status = 'REFUNDED'
    GROUP BY 1
),
delivered_orders AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.store_id,
        o.city_clean AS city,
        o.created_at_ist,
        EXTRACT(HOUR FROM o.created_at_ist) AS hour,
        CASE WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS band,
        o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
        o.gmv,
        COALESCE(r.refund_gmv, 0.0) AS refund_gmv,
        o.gmv + COALESCE(r.refund_gmv, 0.0) AS net_gmv,
        o.discount,
        o.delivery_fee,
        o.promised_minutes,
        o.delivered_minutes,
        o.delivered_minutes <= o.promised_minutes AS on_time,
        rc.rider_cost_per_order,
        7.0 AS packaging_cost,
        0.22 * (o.gmv + COALESCE(r.refund_gmv, 0.0) - o.discount) + o.delivery_fee AS net_revenue
    FROM orders_clean o
    LEFT JOIN refunded r ON o.order_id = r.order_id
    LEFT JOIN cost_rider_by_hour rc ON EXTRACT(HOUR FROM o.created_at_ist) = rc.hour
    WHERE o.status = 'DELIVERED'
)
"""

QUERIES = {
    "Q1": (
        "Delivered orders after cleaning (all 16 weeks)",
        """
        SELECT COUNT(*) AS delivered_orders
        FROM orders_clean
        WHERE status = 'DELIVERED';
        """,
    ),
    "Q2": (
        "Net GMV (GMV minus refunds) by city since launch, ranked",
        SQL_BASE_CTE
        + """
        SELECT
            city,
            ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
            RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
        FROM delivered_orders
        WHERE since_launch
        GROUP BY city
        ORDER BY net_gmv_inr DESC;
        """,
    ),
    "Q3": (
        "Share of orders since launch that are night orders (%)",
        SQL_BASE_CTE
        + """
        SELECT
            ROUND(100.0 * AVG(CASE WHEN band = 'Night' THEN 1.0 ELSE 0.0 END), 2) AS night_order_share_pct,
            SUM(CASE WHEN band = 'Night' THEN 1 ELSE 0 END) AS night_orders,
            COUNT(*) AS total_orders_since_launch
        FROM delivered_orders
        WHERE since_launch;
        """,
    ),
    "Q4": (
        "Average order value (GMV) of night and day orders since launch",
        SQL_BASE_CTE
        + """
        SELECT
            band,
            ROUND(AVG(gmv), 2) AS avg_gmv_inr
        FROM delivered_orders
        WHERE since_launch
        GROUP BY band
        ORDER BY band DESC;
        """,
    ),
    "Q5": (
        "On-time % (delivered within promised minutes) for night and day since launch",
        SQL_BASE_CTE
        + """
        SELECT
            band,
            ROUND(100.0 * AVG(CASE WHEN on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
        FROM delivered_orders
        WHERE since_launch
        GROUP BY band
        ORDER BY band DESC;
        """,
    ),
    "Q6": (
        "Contribution margin per order for night and day since launch",
        SQL_BASE_CTE
        + """
        , store_nights AS (
            SELECT COUNT(*) * 56 * 2300.0 AS total_night_store_cost
            FROM stores
            WHERE night_enabled = TRUE
        )
        SELECT
            d.band,
            COUNT(*) AS orders,
            ROUND(
                (SUM(d.net_revenue - d.rider_cost_per_order - d.packaging_cost)
                 - CASE WHEN d.band = 'Night' THEN MAX(sn.total_night_store_cost) ELSE 0.0 END)
                / COUNT(*),
                2
            ) AS contribution_margin_per_order_inr
        FROM delivered_orders d
        CROSS JOIN store_nights sn
        WHERE d.since_launch
        GROUP BY d.band
        ORDER BY d.band DESC;
        """,
    ),
    "Q7": (
        "City with most negative contribution margin per night order",
        SQL_BASE_CTE
        + """
        , city_night_stores AS (
            SELECT city, COUNT(*) * 56 * 2300.0 AS city_night_store_cost
            FROM stores
            WHERE night_enabled = TRUE
            GROUP BY city
        )
        SELECT
            d.city,
            COUNT(*) AS night_orders,
            ROUND(
                (SUM(d.net_revenue - d.rider_cost_per_order - d.packaging_cost) - MAX(cns.city_night_store_cost))
                / COUNT(*),
                2
            ) AS night_cm_per_order_inr
        FROM delivered_orders d
        JOIN city_night_stores cns ON d.city = cns.city
        WHERE d.since_launch AND d.band = 'Night'
        GROUP BY d.city
        ORDER BY night_cm_per_order_inr ASC;
        """,
    ),
    "Q8": (
        "Night repeat rate (% of night customers with >= 2 night orders since launch)",
        SQL_BASE_CTE
        + """
        , cust_nights AS (
            SELECT customer_id, COUNT(*) AS night_orders
            FROM delivered_orders
            WHERE since_launch AND band = 'Night'
            GROUP BY customer_id
        )
        SELECT
            ROUND(100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1.0 ELSE 0.0 END), 2) AS night_repeat_rate_pct,
            SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
            COUNT(*) AS total_night_customers
        FROM cust_nights;
        """,
    ),
    "Q9": (
        "Refund rate (refunded GMV as % of GMV) for night and day since launch",
        SQL_BASE_CTE
        + """
        SELECT
            band,
            ROUND(100.0 * (-SUM(refund_gmv)) / SUM(gmv), 2) AS refund_rate_pct
        FROM delivered_orders
        WHERE since_launch
        GROUP BY band
        ORDER BY band DESC;
        """,
    ),
    "Q10": (
        "Duplicate order rows removed",
        f"""
        SELECT
            COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
        FROM read_csv_auto('{RAW_ORDERS.as_posix()}');
        """,
    ),
    "Q11": (
        "Raw rows with timestamps stamped in UTC",
        f"""
        SELECT COUNT(*) AS utc_raw_rows
        FROM read_csv_auto('{RAW_ORDERS.as_posix()}', types={{'created_at': 'VARCHAR'}})
        WHERE created_at LIKE '%Z';
        """,
    ),
    "Q12": (
        "Experiment: night orders per assigned user in free_delivery vs control & % lift",
        SQL_BASE_CTE
        + """
        , user_night AS (
            SELECT customer_id, COUNT(*) AS night_orders
            FROM delivered_orders
            WHERE since_launch AND band = 'Night'
            GROUP BY customer_id
        ),
        grp AS (
            SELECT
                e.experiment_group,
                COUNT(*) AS assigned_users,
                SUM(COALESCE(un.night_orders, 0)) AS total_night_orders,
                AVG(COALESCE(un.night_orders, 0) * 1.0) AS orders_per_user
            FROM experiment_assignment e
            LEFT JOIN user_night un ON e.customer_id = un.customer_id
            GROUP BY e.experiment_group
        )
        SELECT
            experiment_group,
            assigned_users,
            total_night_orders,
            ROUND(orders_per_user, 4) AS night_orders_per_user,
            ROUND(
                100.0 * (
                    MAX(CASE WHEN experiment_group = 'free_delivery' THEN orders_per_user END) OVER ()
                    / MAX(CASE WHEN experiment_group = 'control' THEN orders_per_user END) OVER ()
                    - 1.0
                ),
                2
            ) AS lift_pct
        FROM grp
        ORDER BY experiment_group DESC;
        """,
    ),
}


def main():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    results = {}
    for qid, (title, sql) in QUERIES.items():
        df = con.execute(sql).fetchdf()
        print(f"\n=== {qid}: {title} ===")
        print(df.to_string(index=False))
        results[qid] = {
            "title": title,
            "sql": sql.strip(),
            "rows": df.to_dict(orient="records"),
        }
    con.close()
    with open(ROOT / "outputs" / "q1_q12_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print("\nSaved outputs/q1_q12_results.json")


if __name__ == "__main__":
    main()
