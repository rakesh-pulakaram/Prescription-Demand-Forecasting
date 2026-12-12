# Atorvastatin prescription demand across three NHS regions

A commercial analytics portfolio case study using an NHS Business Services Authority snapshot. The planning question is which region is growing fastest and how many dispensed prescription items to plan for in the next quarter. The analysis uses July 2022 to June 2025 data and treats June 2025 as the planning date.

## Open the project

- **Interactive dashboard** — Open `Prescription_Dashboard.html` in a browser. Select a region, inspect the monthly figures or print the all-region decision brief. The dashboard works offline.
- **Decision brief** — `Decision_Brief.pdf` gives the recommendation and supporting figures on one page.
- **Power BI** — Extract the whole ZIP first. In a current Windows edition of Power BI Desktop that supports PBIP and enhanced report format (PBIR), open `powerbi/Prescribing.pbip`. Keep the adjacent report and semantic model folders together. Select **Refresh** to populate the import model from its embedded snapshot. The report includes a region slicer, annual growth, quarter forecast, forecast error, a monthly trend and a region comparison. Desktop can save a PBIX copy. The desktop page uses a navy background, white panels, high-contrast titles and a continuous month axis. The phone layout stacks the same six visuals vertically. The report definitions passed schema validation. The Desktop application was unavailable during project verification.
- **CSV alternative** — `outputs/monthly.csv` and `outputs/regions.csv` open directly in Excel or Power BI. The first has one row per region-month. The second has one row per region with period totals and error metrics.

## What the analyst would tell a planning team

The South East led annual growth at **10.6%**, adding **909,212 items** in July 2024–June 2025 versus the preceding year. That accounts for 37.6% of the three regions' net increase. London recorded the largest forecast volume for July–September 2025 at **2,550,573 items**. The distinction matters when deciding where to investigate changing demand and where the largest absolute workload is expected.

| Region | Annual growth | Net additional items | Quarter forecast | Holdout MAE | Benchmark MAE |
|---|---:|---:|---:|---:|---:|
| London | 10.2% | 892,412 | 2,550,573 | 12,970 | 66,630 |
| South East | 10.6% | 909,212 | 2,504,824 | 13,291 | 61,493 |
| South West | 9.1% | 613,732 | 1,926,642 | 7,025 | 39,547 |

Use **6,982,039 items** as the combined planning estimate. Monitor the South East for continued growth and review London first when assessing overall volume requirements. Recent months and known dispensing-calendar changes should inform each subsequent review.

## Source and scope

The source is the [NHSBSA English Prescribing Data](https://www.nhsbsa.nhs.uk/prescription-data/prescribing-data/english-prescribing-data-epd) accessed through the [NHSBSA Open Data Portal](https://opendata.nhsbsa.net/dataset/english-prescribing-data-epd). The extraction script contains the exact SQL, resource aliases and API parameters. The monthly resources run from EPD_202207 through EPD_202506. Each query filters the BNF chemical substance code 0212000B0 (atorvastatin) and regional office codes Y56 (London), Y59 (South East) and Y58 (South West), then sums ITEMS by month, regional office and integrated care board (ICB). The attached snapshot has 648 ICB-month rows, covering 18 ICBs and 36 months. No patient-level records are used.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Source attribution applies to the included extract and derived results.

## Forecast design

1. Python aggregates ICB counts to 108 observed region-months and verifies the monthly sequence. The same month last year is the benchmark.
2. The second model starts with the same month last year and scales it by the ratio of items in the most recent three completed months to items in the matching three months a year earlier. For example, at the June 2025 cutoff, the July prediction equals July 2024 items times April–June 2025 items divided by April–June 2024 items. Each origin produces one three-month forecast without using information from the forecast quarter.
3. Each region has four validation origins ending March, June, September and December 2024. For each model, twelve absolute errors determine the validation MAE. The lower-MAE model is selected before opening the final holdout. All three regions selected the growth-adjusted forecast.
4. Using only history through March 2025, the chosen model predicts April–June 2025. Across nine region-months, MAE was **11,095 items**, versus **55,890** for the benchmark. Both models use the same forecast origin and observations. After evaluation, the chosen model uses history through June 2025 for the July–September planning forecast.
5. A separate base-R script aggregates the ICB snapshot and performs a full join to the Python results. It checks coverage and duplicates and confirms zero differences on all 108 totals. This checks aggregation consistency. The final quarter is a retrospective planning forecast, with no post-June observations used to score it here.

MAE is the mean absolute difference in items per region-month. WAPE divides total absolute error by total observed items. The all-region MAE in the dashboard averages nine regional monthly errors, so opposite regional errors cannot cancel. Growth contribution divides a region's change by the net change across all three regions.

## Interpretation limits

One item is a dispensed prescription item. Quantities per item vary, and one patient can have multiple items. Converting items to packs or revenue requires additional data. Region size, dispensing calendars and prescribing policy can affect comparisons. These data give no causal estimate of marketing effectiveness. Three holdout months offer limited evidence about accuracy across other seasons.

## Reproduce on Windows

Run these commands from the extracted project root in PowerShell. The bundled snapshot permits an offline rerun once pandas is installed.

```powershell
py -m pip install -r requirements.txt
py src/analyze.py
Rscript src/reconcile.R
py src/build_powerbi.py
```

The R check uses base R. To fetch the pinned 36-month snapshot again, run `py src/fetch_nhs.py` before the analysis. The remote provider may revise historical data. The prewritten brief and narrative describe the bundled snapshot.

| File | Contents |
|---|---|
| data/nhs_icb_items.csv | Source aggregates at month × region × ICB |
| outputs/monthly.csv | Observed items, holdout estimates, benchmark, future forecasts and absolute errors. Empty cells mark unavailable measures. |
| outputs/regions.csv | Annual volume, growth, growth contribution, validation MAE, holdout MAE and holdout WAPE |
| outputs/validation.csv | Date-stamped rolling predictions for each model and region |
| outputs/r_reconciliation.csv | Independent R sum, Python sum and difference for every observed region-month |
| src/build_powerbi.py | Rebuilds the native report, ten DAX measures and the import model from monthly.csv |
| src/dashboard_template.html | Interactive dashboard template populated by the Python analysis |

## Interview walkthrough

Start by describing why a regional growth rate and absolute volume answer different business questions. Show the South East and London results. Explain how the same-month benchmark handles seasonality, demonstrate the three-month growth adjustment, and describe why model selection happened before the holdout. Close by opening the R reconciliation and explaining what it validates. Reproduce the analysis and try changing a forecast assumption before presenting the project as evidence of your own skills.
