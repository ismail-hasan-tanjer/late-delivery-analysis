"""Recompute the history features in pandas for 400 orders and compare them with the SQL ones."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
R=Path(__file__).resolve().parents[1]; raw=R/'data/raw'
f=pd.read_csv(R/'data/features.csv',parse_dates=['purchased_at','known_at']); f['is_late']=f.is_late.map({'t':1,'f':0})
o=pd.read_csv(raw/'olist_orders_dataset.csv',parse_dates=['order_purchase_timestamp','order_delivered_customer_date','order_estimated_delivery_date'])
o=o[(o.order_status=='delivered')&o.order_delivered_customer_date.notna()]
i=pd.read_csv(raw/'olist_order_items_dataset.csv').sort_values(['order_id','price','order_item_id'],ascending=[True,False,True]).drop_duplicates('order_id')
c=pd.read_csv(raw/'olist_customers_dataset.csv')
d=o.merge(i[['order_id','seller_id']],on='order_id').merge(c[['customer_id','customer_state']],on='customer_id')
d['late']=(d.order_delivered_customer_date.dt.normalize()>d.order_estimated_delivery_date).astype(int)
d['known']=np.minimum(d.order_delivered_customer_date,d.order_estimated_delivery_date+pd.Timedelta(days=1))
print('rows',len(f),len(d),'late equal',f.is_late.sum()==d.late.sum())
x=f.set_index('order_id'); bad=0
for q in d.sample(400,random_state=1).itertuples():
    t=q.order_purchase_timestamp; k=d[d.known<t]
    a=k[k.seller_id==q.seller_id]; b=k[(k.customer_state==q.customer_state)&(k.known>=t-pd.Timedelta(days=30))]; e=k[k.known>=t-pd.Timedelta(days=14)]
    w=x.loc[q.order_id]; want=[a.late.mean(),b.late.mean(),e.late.mean()]; got=[w.seller_late_rate,w.state_late_rate_30d,w.all_late_rate_14d]
    ok=len(a)==w.seller_known and np.allclose(want,got,equal_nan=True,atol=1e-9); bad+=not ok
    if not ok and bad<4: print(len(a),w.seller_known,want,got)
print('mismatches of 400:',bad)
sys.exit(bool(bad))
