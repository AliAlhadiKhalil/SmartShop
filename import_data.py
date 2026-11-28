from contextlib import closing
"""Import historical Olist CSVs into a separate read-only business database."""
import csv, sqlite3, argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
FILES={'orders':'olist_orders_dataset.csv','customers':'olist_customers_dataset.csv','products':'olist_products_dataset.csv','items':'olist_order_items_dataset.csv','payments':'olist_order_payments_dataset.csv','reviews':'olist_order_reviews_dataset.csv','sellers':'olist_sellers_dataset.csv','geolocation':'olist_geolocation_dataset.csv','categories':'product_category_name_translation.csv'}
def load(folder=ROOT/'data', target=ROOT/'olist.db'):
 folder,target=Path(folder),Path(target)
 for f in FILES.values():
  if not (folder/f).is_file():raise FileNotFoundError(folder/f)
 tmp=target.with_suffix('.building');tmp.unlink(missing_ok=True)
 try:
  with closing(sqlite3.connect(tmp)) as c, c:
   for table,filename in FILES.items():
    with (folder/filename).open(encoding='utf-8-sig',newline='') as f:
     reader=csv.reader(f); cols=next(reader); quoted=','.join('"'+x.replace('"','""')+'" TEXT' for x in cols)
     c.execute(f'CREATE TABLE {table} ({quoted})'); c.executemany(f'INSERT INTO {table} VALUES ({",".join("?" for _ in cols)})',reader)
    print(table,c.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0])
   for t,k in [('orders','order_id'),('orders','customer_id'),('customers','customer_id'),('customers','customer_unique_id'),('items','order_id'),('items','product_id'),('payments','order_id'),('products','product_id'),('reviews','order_id')]:c.execute(f'CREATE INDEX idx_{t}_{k} ON {t}({k})')
  tmp.replace(target)
 except Exception:
  tmp.unlink(missing_ok=True);raise
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=ROOT/'data');a=p.parse_args();load(a.data)
