# Late Delivery Analysis

Which online orders will arrive late, and what does a late order do to the customer's review? This project answers both with PostgreSQL, Python and Power BI, using 99,441 real orders from the Brazilian marketplace Olist (2016 to 2018).

## Main findings

1. **6.8% of delivered orders were late, not 8.1%.** The promised date is stored as midnight. Comparing it directly with the delivery time marks 1,292 orders as late although they arrived on the promised day.
2. **Reviews fall sharply once the promise is broken.** Orders up to three days late average 3.29 out of 5. Beyond a week the average is 1.70, and 70% of those reviews give one star.
3. **Most late orders were reviewed before they arrived.** The survey reached 74% of late customers while they were still waiting. Those reviews average 1.84, against 3.53 for late orders surveyed after arrival. Longer delays are also more likely to be surveyed early, so the gap is not caused by timing alone.
4. **The time is lost with the carrier.** Late orders spend a median of 26.2 days in transit, against 6.9 for the others. Sellers take 3.5 days to ship them, against 2.2.

![Mean review score by arrival](reports/reviews.png)

## Predicting late orders

The model uses only what is known when the customer places the order: promised days, distance, price, weight, states, category, and the past record of the seller and the region. An order's outcome enters that record only after it has become known.

Each month from March to August 2018 is predicted by a model trained on earlier orders. The table shows the mean of the six months.

| Model | ROC-AUC | Late orders caught in the riskiest 10% |
|---|---|---|
| Past late rate of the customer's state | 0.58 | 14% |
| Gradient boosting | 0.64 | 23% |
| **Logistic regression** | **0.70** | **27%** |

![Late orders caught each month](reports/caught.png)

**A shuffled split would have looked better.** The same gradient boosting model scores 0.77 on a random 80/20 split and 0.64 on later months. The shuffled version trains on orders placed after the ones it is tested on, which is impossible in practice.

**The simpler model won.** Late rates moved between 1.2% and 19.0% from month to month, and gradient boosting followed past patterns that did not last.

## Power BI report

`Late Delivery Report.pbix` has two pages. The first shows where and when orders are late, with filters for year, state and category. The second checks the model month by month.

![Deliveries page of the Power BI report](reports/dashboard_deliveries.jpg)

![Model check page of the Power BI report](reports/dashboard_model.jpg)

## What the business could do

- **Watch the riskiest 10% of orders.** This finds about a quarter of late deliveries. On average 17% of the flagged orders are late, so it suits a cheap action such as a status message, not a refund.
- **Send the survey after delivery,** and send late customers an update first.
- **Review the delivery promise for Alagoas (21% late), Maranhão (17%) and Rio de Janeiro (12%).** São Paulo is at 4.5%.

## Limits

- The model's probabilities are not reliable as percentages. In March 2018 it expected 6% late orders and 19% were late. Use it to rank orders only.
- Results vary: the riskiest 10% held 37% of late orders in April 2018 but only 15% in August.
- Only delivered orders are included. Cancelled and lost orders are not.
- The findings describe what happened together. They do not prove that lateness alone caused the low scores.
- Customers whose first order was late returned slightly less often within 180 days (2.6% against 3.1%). The difference is too small to rely on.

## Files

| File | Purpose |
|---|---|
| `sql/01_schema.sql` | Nine linked tables with types, keys and checks |
| `sql/02_load.sql` | Loads the CSV files |
| `sql/03_views.sql` | One shared definition of "late", last review per order, one map point per zip prefix |
| `sql/04_questions.sql` | Eight business questions, answered in `reports/sql_answers.txt` |
| `sql/05_features.sql` | Model inputs, built with window functions and no future information |
| `src/train.py` | Month-by-month test |
| `src/charts.py` | Charts on this page |
| `src/dashboard_data.py` | Table behind the Power BI report, one row per order without IDs |
| `Late Delivery Report.pbix` | Power BI report, opens in Power BI Desktop |
| `tests/` | Unit tests, and a check that rebuilds the seller and region history for 400 orders in pandas |

## Run it

You need PostgreSQL 17 and Python 3.12. Download the [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and unzip it into `data/raw`. Then run these from the project folder:

```
pip install -r requirements.txt
createdb -U postgres olist
psql -U postgres -d olist -f sql/01_schema.sql -f sql/02_load.sql -f sql/03_views.sql -f sql/05_features.sql
psql -U postgres -d olist -c "\copy (SELECT * FROM olist.features ORDER BY purchased_at, order_id) TO 'data/features.csv' CSV HEADER"
psql -U postgres -d olist -f sql/04_questions.sql
python src/train.py
python src/charts.py
python src/dashboard_data.py
python -m unittest discover -s tests
python tests/check_features.py
```

## Data

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licensed CC BY-NC-SA 4.0. The raw files are not included in this repository. The Power BI report contains a table derived from them, without order, customer or seller IDs, and is shared under the same licence.

## License

The code is under the [MIT License](LICENSE). The data, and the Power BI report made from it, stay under CC BY-NC-SA 4.0.
