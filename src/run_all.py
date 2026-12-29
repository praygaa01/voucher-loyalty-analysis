"""Rebuild the whole project: python src/run_all.py  (about 2-3 minutes)"""
import time

import build_database, build_powerbi, charts, cohort, download_data, export_powerbi, incrementality, rfm, run_sql_analysis

STEPS = [("Get raw data", download_data), ("Clean data and build database", build_database), ("SQL analysis", run_sql_analysis),
         ("RFM segmentation", rfm), ("Cohort retention", cohort), ("Voucher incrementality", incrementality),
         ("Charts", charts), ("Power BI tables", export_powerbi), ("Power BI project", build_powerbi)]

if __name__ == "__main__":
    start = time.time()
    for i, (title, module) in enumerate(STEPS, 1):
        print(f"\n[{i}/{len(STEPS)}] {title}")
        module.main()
    print(f"\nFinished in {time.time() - start:.0f} seconds")
