"""Rebuild the pinned 36-month extract from the NHSBSA English Prescribing Data API."""
import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
API = "https://opendata.nhsbsa.net/api/3/action/datastore_search_sql"
REGIONS = {"Y56": "London", "Y58": "South West", "Y59": "South East"}
MONTHS = [f"{y}{m:02}" for y in range(2022, 2026) for m in range(1, 13)
          if "202207" <= f"{y}{m:02}" <= "202506"]
FIELDS = ["month", "region_code", "region", "icb_code", "items"]

def fetch_month(month):
    resource = f"EPD_{month}"
    sql = f"""SELECT YEAR_MONTH, REGIONAL_OFFICE_CODE, ICB_CODE, SUM(ITEMS) AS TOTAL_ITEMS
FROM `{resource}`
WHERE BNF_CHEMICAL_SUBSTANCE = '0212000B0'
AND REGIONAL_OFFICE_CODE IN ('Y56', 'Y58', 'Y59')
GROUP BY YEAR_MONTH, REGIONAL_OFFICE_CODE, ICB_CODE"""
    url = API + "?" + urlencode({"resource_id": resource, "sql": sql})
    for attempt in range(3):
        try:
            with urlopen(url, timeout=90) as response:
                payload = json.load(response)
            if not payload["success"]:
                raise ValueError(payload)
            result = payload["result"]
            records = result.get("records") if "records" in result else result["result"]["records"]
            rows = []
            for record in records:
                code = record["REGIONAL_OFFICE_CODE"]
                if str(record["YEAR_MONTH"]) != month or code not in REGIONS:
                    raise ValueError(f"Unexpected date or geography in {resource}")
                rows.append([f"{month[:4]}-{month[4:]}-01", code, REGIONS[code],
                             record["ICB_CODE"], int(record["TOTAL_ITEMS"])])
            if {row[1] for row in rows} != set(REGIONS):
                raise ValueError(f"Incomplete coverage in {resource}")
            if len({(r[1],r[3]) for r in rows}) != len(rows):
                raise ValueError(f"Repeated ICB group in {resource}")
            print(month, len(rows), flush=True)
            return sorted(rows)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)

def main():
    with ThreadPoolExecutor(max_workers=4) as pool:
        groups = list(pool.map(fetch_month, MONTHS))
    target = ROOT / "data" / "nhs_icb_items.csv"
    temp = target.with_suffix(".tmp")
    with temp.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(FIELDS)
        for group in groups:
            writer.writerows(group)
    temp.replace(target)

if __name__ == "__main__":
    main()
