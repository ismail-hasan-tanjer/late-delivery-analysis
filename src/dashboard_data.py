"""Write the table behind the Power BI report: one row per delivered order, without IDs.

Usage: python src/dashboard_data.py     (needs data/features.csv, see README)
"""
import numpy as np
import pandas as pd

from train import CATEGORICAL, FLAG_SHARE, NUMERIC, ROOT, TEST_MONTHS, load, logistic, training_rows

ARRIVAL = ["7+ days early", "1-6 days early", "On the promised day", "1-3 days late", "4-7 days late", "8+ days late"]


def add_scores(df):
    """Score each test month with a model trained on earlier orders, as in train.py."""
    df = df.assign(in_test=0, flagged=0, risk_tenth=np.nan)
    for month in TEST_MONTHS:
        train = training_rows(df, month.start_time)
        test = df[df["purchased_at"].dt.to_period("M") == month]
        model = logistic().fit(train[CATEGORICAL + NUMERIC], train["is_late"])
        order = np.argsort(-model.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1], kind="stable")
        ranked = test.index[order]
        df.loc[ranked, "in_test"] = 1
        df.loc[ranked[: int(round(len(ranked) * FLAG_SHARE))], "flagged"] = 1
        df.loc[ranked, "risk_tenth"] = 10 - np.arange(len(ranked)) * 10 // len(ranked)
    return df


def add_history(df):
    raw = ROOT / "data" / "raw"
    dates = ["order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"]
    orders = pd.read_csv(raw / "olist_orders_dataset.csv", parse_dates=dates)[["order_id", *dates]]
    reviews = pd.read_csv(raw / "olist_order_reviews_dataset.csv").sort_values(
        ["order_id", "review_answer_timestamp", "review_id"], ascending=[True, False, True]).drop_duplicates("order_id")
    df = df.merge(orders, on="order_id", validate="1:1").merge(
        reviews[["order_id", "review_score"]], on="order_id", how="left", validate="1:1")
    shipped, arrived, promised = (df[c] for c in dates)
    possible = shipped.between(df["purchased_at"], arrived)
    df["seller_days"] = ((shipped - df["purchased_at"]) / pd.Timedelta(days=1)).where(possible)
    df["carrier_days"] = ((arrived - shipped) / pd.Timedelta(days=1)).where(possible)
    days_late = (arrived.dt.normalize() - promised).dt.days
    df["arrival_order"] = np.digitize(days_late, [-6, 0, 1, 4, 8]) + 1
    df["arrival"] = np.array(ARRIVAL)[df["arrival_order"] - 1]
    return df


if __name__ == "__main__":
    data = add_history(add_scores(load()))
    small = data["customer_state"].map(data["customer_state"].value_counts()) < 300
    table = pd.DataFrame({
        "Month": data["purchased_at"].dt.strftime("%Y-%m"),
        "Year": data["purchased_at"].dt.year,
        "State": data["customer_state"].where(~small, "Other"),
        "Category": data["category"].str.replace("_", " ").str.capitalize(),
        "Late": data["is_late"],
        "Outcome": np.where(data["is_late"] == 1, "Late", "On time"),
        "Arrival": data["arrival"], "Arrival order": data["arrival_order"],
        "Score": data["review_score"].astype("Int64"),
        "Seller days": data["seller_days"].round(2), "Carrier days": data["carrier_days"].round(2),
        "In test": data["in_test"], "Flagged": data["flagged"], "Risk tenth": data["risk_tenth"].astype("Int64"),
    })
    table.to_csv(ROOT / "data" / "dashboard.csv", index=False)

    test = table[table["In test"] == 1]
    months = test.groupby("Month")
    late = table[table["Late"] == 1]
    print(f"orders {len(table):,}  late {table['Late'].mean():.4f}  mean score {table['Score'].mean():.3f}"
          f"  late score {late['Score'].mean():.3f}")
    print(f"test orders {len(test):,}  flagged {test['Flagged'].mean():.4f}")
    print("caught, mean of months", round(months.apply(lambda m: (m["Late"] * m["Flagged"]).sum() / m["Late"].sum()).mean(), 4))
    print("late among flagged, mean of months", round(months.apply(lambda m: m.loc[m["Flagged"] == 1, "Late"].mean()).mean(), 4))
    print(table.groupby("Arrival order")["Score"].mean().round(2).tolist())
    print(table.groupby("Outcome")[["Seller days", "Carrier days"]].median())
    print(test.groupby("Risk tenth")["Late"].mean().round(3).tolist())