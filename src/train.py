"""Predict late deliveries at the moment of purchase and test month by month.

Usage: python src/train.py     (needs data/features.csv, see README)
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
CATEGORICAL = ["customer_state", "seller_state", "category"]
NUMERIC = [
    "promised_days", "items", "sellers", "price", "freight", "weight_g", "volume_cm3", "distance_km",
    "weekday", "hour", "seller_known", "seller_late_rate", "state_late_rate_30d", "all_late_rate_14d",
]
TEST_MONTHS = pd.period_range("2018-03", "2018-08", freq="M")
FLAG_SHARE = 0.10


def load(path=ROOT / "data" / "features.csv"):
    df = pd.read_csv(path, parse_dates=["purchased_at", "known_at"])
    df["is_late"] = df["is_late"].map({"t": 1, "f": 0, True: 1, False: 0}).astype(int)
    return df.sort_values(["purchased_at", "order_id"], ignore_index=True)


def training_rows(df, cutoff):
    """Orders whose promised day had fully passed by the cutoff.

    Taking every order already delivered would favour fast ones: a recent late order
    has no outcome yet, a recent early one does.
    """
    promise_over = df["purchased_at"].dt.normalize() + pd.to_timedelta(df["promised_days"] + 1, unit="D")
    return df[promise_over <= cutoff]


def boosting():
    encode = OneHotEncoder(handle_unknown="ignore", min_frequency=200, sparse_output=False)
    return make_pipeline(
        make_column_transformer((encode, CATEGORICAL), remainder="passthrough"),
        HistGradientBoostingClassifier(learning_rate=0.05, max_iter=250, max_leaf_nodes=15,
                                       min_samples_leaf=100, l2_regularization=1.0, random_state=0),
    )


def logistic():
    encode = OneHotEncoder(handle_unknown="ignore", min_frequency=200)
    numbers = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    return make_pipeline(make_column_transformer((encode, CATEGORICAL), (numbers, NUMERIC)),
                         LogisticRegression(alpha=10, max_iter=2000))


def state_rate(train, test):
    """Simple rule to beat: the past late rate of the customer's state."""
    return test["customer_state"].map(train.groupby("customer_state")["is_late"].mean()).fillna(train["is_late"].mean())


def caught(y, score, share=FLAG_SHARE):
    """Share of late orders found when only the riskiest `share` of orders is flagged."""
    y = np.asarray(y)
    top = np.argsort(-np.asarray(score), kind="stable")[: int(round(len(y) * share))]
    return y[top].sum() / y.sum(), y[top].mean()


def score_row(y, p):
    recall, precision = caught(y, p)
    return {"roc_auc": roc_auc_score(y, p), "avg_precision": average_precision_score(y, p),
            "caught_top10": recall, "precision_top10": precision}


def monthly_test(df):
    rows = []
    for month in TEST_MONTHS:
        train = training_rows(df, month.start_time)
        test = df[df["purchased_at"].dt.to_period("M") == month]
        scores = {"state rate": state_rate(train, test)}
        for name, model in (("logistic", logistic()), ("boosting", boosting())):
            model.fit(train[CATEGORICAL + NUMERIC], train["is_late"])
            scores[name] = model.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1]
        for name, p in scores.items():
            rows.append({"month": str(month), "model": name, "train_rows": len(train), "test_rows": len(test),
                         "late_rate": test["is_late"].mean(), "predicted_rate": float(np.mean(p)),
                         **score_row(test["is_late"], p)})
    return pd.DataFrame(rows)


def random_split(df):
    """The usual shuffled split, for comparison only: it trains on orders placed after the ones it is tested on."""
    train, test = train_test_split(df, test_size=0.2, random_state=0, stratify=df["is_late"])
    model = boosting().fit(train[CATEGORICAL + NUMERIC], train["is_late"])
    return score_row(test["is_late"], model.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1])


if __name__ == "__main__":
    data = load()
    result = monthly_test(data)
    (ROOT / "reports").mkdir(exist_ok=True)
    result.round(4).to_csv(ROOT / "reports" / "monthly_test.csv", index=False)
    print(result.round(3).to_string(index=False))
    print("\nMean over months")
    print(result.groupby("model")[["roc_auc", "avg_precision", "caught_top10", "precision_top10"]].mean().round(3))
    print("\nShuffled split, boosting:", {k: round(float(v), 3) for k, v in random_split(data).items()})