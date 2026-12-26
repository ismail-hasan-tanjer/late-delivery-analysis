"""Draw the two README charts. Usage: python src/charts.py"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from train import ROOT

GREEN, LILAC, INK = "#62bb8a", "#a98fe0", "#17301f"
plt.rcParams.update({"font.size": 11, "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})


def tidy(ax):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)


def review_chart():
    raw = ROOT / "data" / "raw"
    orders = pd.read_csv(raw / "olist_orders_dataset.csv",
                         parse_dates=["order_delivered_customer_date", "order_estimated_delivery_date"])
    orders = orders[orders["order_status"].eq("delivered") & orders["order_delivered_customer_date"].notna()]
    reviews = pd.read_csv(raw / "olist_order_reviews_dataset.csv").sort_values(
        ["order_id", "review_answer_timestamp", "review_id"], ascending=[True, False, True]).drop_duplicates("order_id")
    days = (orders["order_delivered_customer_date"].dt.normalize() - orders["order_estimated_delivery_date"]).dt.days
    labels = ["7+ days\nearly", "1-6 days\nearly", "on the\npromised day", "1-3 days\nlate", "4-7 days\nlate", "8+ days\nlate"]
    orders = orders.assign(arrival=pd.cut(days, [-1e4, -7, -1, 0, 3, 7, 1e4], labels=labels)).merge(reviews, on="order_id")
    mean = orders.groupby("arrival", observed=False)["review_score"].mean()
    fig, ax = plt.subplots(figsize=(9, 4))
    bars = ax.bar(mean.index, mean, color=[GREEN] * 3 + [LILAC] * 3, width=.68)
    ax.bar_label(bars, fmt="%.2f", padding=4, fontweight="bold")
    ax.set(ylim=(0, 5), yticks=[])
    ax.set_title("Mean review score by arrival (1 to 5)", loc="left", fontweight="bold")
    tidy(ax)
    fig.tight_layout()
    fig.savefig(ROOT / "reports" / "reviews.png", dpi=160)


def month_chart():
    df = pd.read_csv(ROOT / "reports" / "monthly_test.csv")
    df = df[df["model"].eq("logistic")]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    bars = ax.bar(pd.PeriodIndex(df["month"], freq="M").strftime("%b %Y"), 100 * df["caught_top10"], color=GREEN, width=.62)
    ax.bar_label(bars, fmt="%.0f%%", padding=4, fontweight="bold")
    ax.axhline(10, color=LILAC, linewidth=2.5)
    ax.set(ylim=(0, 44), yticks=[])
    ax.set_title("Share of late orders caught by checking the riskiest 10% (random picks: 10%)", loc="left", fontweight="bold")
    tidy(ax)
    fig.tight_layout()
    fig.savefig(ROOT / "reports" / "caught.png", dpi=160)


if __name__ == "__main__":
    review_chart()
    month_chart()