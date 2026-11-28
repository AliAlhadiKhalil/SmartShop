# Historical dataset (not stored in Git)

Place the original Olist CSV files here to reproduce the historical demo:

- olist_orders_dataset.csv
- olist_customers_dataset.csv
- olist_products_dataset.csv
- olist_order_items_dataset.csv
- olist_order_payments_dataset.csv
- olist_order_reviews_dataset.csv
- olist_sellers_dataset.csv
- olist_geolocation_dataset.csv
- product_category_name_translation.csv

Use your existing Olist dataset or obtain the Brazilian E-Commerce Public Dataset by Olist from its original publisher. Follow the dataset's distribution terms. The repository intentionally excludes the CSVs and generated databases.

On a fresh setup, from the project root:

```powershell
.\.venv\Scripts\python.exe import_data.py
```

This builds `olist.db`. Do not rerun it merely to start the application: it replaces the historical target database on a successful import. When the database is absent, the application runs its small synthetic demo. The real-model historical evaluation requires the imported data.
