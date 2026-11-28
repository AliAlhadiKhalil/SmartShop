import csv
import database as d
from import_data import FILES,load

def test_import_and_lookup(tmp_path,monkeypatch):
 oid='a'*32
 sample={'orders':[['order_id','customer_id','order_status','order_purchase_timestamp','order_delivered_customer_date','order_estimated_delivery_date'],[oid,'c','delivered','2018-01-01','2018-01-10','2018-01-07']], 'customers':[['customer_id','customer_unique_id'],['c','owner']], 'products':[['product_id','product_category_name'],['p','cat']], 'items':[['order_id','product_id','price'],[oid,'p','55']], 'payments':[['order_id','payment_value'],[oid,'60']], 'reviews':[['order_id','review_score'],[oid,'2']], 'sellers':[['seller_id'],['s']], 'geolocation':[['geolocation_zip_code_prefix'],['123']], 'categories':[['product_category_name','product_category_name_english'],['cat','electronics']]}
 for k,f in FILES.items():
  with (tmp_path/f).open('w',newline='') as out:csv.writer(out).writerows(sample[k])
 target=tmp_path/'olist.db';load(tmp_path,target);monkeypatch.setattr(d,'DB',target)
 assert d.demo_customer()['order_id']==oid
 assert d.owned_order(oid,'owner')[0]['days_late']==3
 assert d.owned_order(oid,'owner')[0]['amount']==60
 assert not d.owned_order(oid,'other')
 assert not d.owned_order(oid,None)
 assert d.catalog('electronics')[0]['category']=='electronics'
 assert d.review(oid,'owner')[0]['review_score']=='2'


