from delivery import calendar_delay
from contextlib import closing
import sqlite3, os
from pathlib import Path
DB=Path(os.getenv('OLIST_DB',str(Path(__file__).with_name('olist.db'))))
def ready():return DB.is_file()
def query(sql,args=()):
 with closing(sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True)) as c:
  c.row_factory=sqlite3.Row;return [dict(r) for r in c.execute(sql,args)]
def demo_customer():
 # Explicit demo persona, not authentication. Choose a customer with a late delivery.
 r=query("SELECT c.customer_unique_id,o.order_id FROM orders o JOIN customers c USING(customer_id) WHERE o.order_delivered_customer_date<>'' AND date(o.order_delivered_customer_date)>date(o.order_estimated_delivery_date) ORDER BY o.order_id LIMIT 1")
 return r[0] if r else None
def owned_order(order,owner):
 if not owner:return []
 records = query('''SELECT o.order_id AS id,o.order_status AS status,o.order_purchase_timestamp AS purchased,o.order_delivered_customer_date AS delivered,o.order_estimated_delivery_date AS estimated,CASE WHEN o.order_delivered_customer_date<>'' AND o.order_estimated_delivery_date<>'' THEN max(0,CAST(julianday(date(o.order_delivered_customer_date))-julianday(date(o.order_estimated_delivery_date)) AS INTEGER)) END AS days_late,(SELECT SUM(CAST(payment_value AS REAL)) FROM payments p WHERE p.order_id=o.order_id) AS amount,'BRL' AS currency,'Historical record; live status and delay reason unavailable' AS limitation FROM orders o JOIN customers c USING(customer_id) WHERE o.order_id=? AND c.customer_unique_id=?''',(order,owner))
 for record in records:record['days_late']=calendar_delay(record['delivered'],record['estimated'])
 return records





def catalog(text):
 # Only historical categories/prices, never inventory or named products.
 return query('''SELECT COALESCE(NULLIF(c.product_category_name_english,''),p.product_category_name) AS category,COUNT(*) AS historical_items,ROUND(MIN(CAST(i.price AS REAL)),2) AS min_price_brl,ROUND(MAX(CAST(i.price AS REAL)),2) AS max_price_brl FROM items i JOIN products p USING(product_id) LEFT JOIN categories c USING(product_category_name) WHERE p.product_category_name<>'' GROUP BY category ORDER BY historical_items DESC LIMIT 15''')
def review(order,owner):
 if not owned_order(order,owner):return []
 return query('SELECT review_score FROM reviews WHERE order_id=? LIMIT 5',(order,))
