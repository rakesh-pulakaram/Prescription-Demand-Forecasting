"""Aggregate the snapshot, evaluate quarter-ahead models and rebuild reporting files."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
BASE = "Same month last year"
SCALED = "Seasonal with recent growth"
ORIGINS = (21, 24, 27, 30)

def predict(train, model):
    """Three direct predictions from one origin. No future observations enter training."""
    prior_year = train.iloc[-12:-9].to_numpy()
    factor = 1 if model == BASE else train.iloc[-3:].sum() / train.iloc[-15:-12].sum()
    return (prior_year * factor).round().astype(int)

def run():
    raw = pd.read_csv(ROOT / "data/nhs_icb_items.csv", parse_dates=["month"])
    keys = ["month", "region_code", "icb_code"]
    if (raw.isna().any().any() or raw.duplicated(keys).any() or (raw["items"] < 0).any()
            or not pd.api.types.is_integer_dtype(raw["items"])):
        raise ValueError("Missing, duplicate or invalid observations in the source extract")
    actual = raw.groupby(["region", "month"], as_index=False)["items"].sum()
    expected = pd.date_range("2022-07-01", periods=36, freq="MS")
    if set(actual.region) != {"London", "South East", "South West"}:
        raise ValueError("Unexpected region set")
    OUT.mkdir(exist_ok=True)
    report_rows, summaries, validation = [], [], []
    for region, group in actual.groupby("region"):
        y = group.set_index("month")["items"].sort_index()
        if not y.index.equals(expected):
            raise ValueError(f"Incomplete month sequence for {region}")
        scores = {}
        for model in [BASE, SCALED]:
            errors = []
            for origin in ORIGINS:
                observed = y.iloc[origin:origin+3]
                forecasts = predict(y.iloc[:origin], model)
                for month, obs, pred in zip(observed.index, observed, forecasts):
                    error = abs(obs - pred)
                    errors.append(error)
                    validation.append((region,model,y.index[origin-1],month,obs,pred,error))
            scores[model] = sum(errors) / len(errors)
        winner = min(scores, key=scores.get)
        tested = predict(y.iloc[:-3], winner)
        benchmark = predict(y.iloc[:-3], BASE)
        future = predict(y, winner)
        errors = abs(y.iloc[-3:].to_numpy() - tested)
        for index, (month, obs) in enumerate(y.items()):
            i = index - 33
            report_rows.append((region, month, obs, tested[i] if i >= 0 else None,
                                benchmark[i] if i >= 0 else None, None,
                                errors[i] if i >= 0 else None))
        for month, pred in zip(pd.date_range("2025-07-01", periods=3, freq="MS"), future):
            report_rows.append((region, month, None, None, None, pred, None))
        recent, previous = int(y.iloc[-12:].sum()), int(y.iloc[-24:-12].sum())
        summaries.append(dict(region=region, selected_model=winner, last_12m_items=recent,
            prior_12m_items=previous, change_items=recent-previous, growth=recent/previous-1,
            forecast_items=int(future.sum()), validation_mae=scores[winner],
            holdout_mae=float(errors.mean()), benchmark_mae=float(abs(y.iloc[-3:].to_numpy()-benchmark).mean()),
            holdout_wape=float(errors.sum()/y.iloc[-3:].sum())))
    summary = pd.DataFrame(summaries)
    summary["share_of_net_growth"] = summary.change_items / summary.change_items.sum()
    series = pd.DataFrame(report_rows, columns=["region","month","actual","backtest","baseline","forecast","abs_error"])
    for col in series.columns[2:]:
        series[col] = series[col].astype("Int64")
    series.to_csv(OUT/"monthly.csv", index=False)
    summary.to_csv(OUT/"regions.csv", index=False)
    pd.DataFrame(validation,columns=["region","model","training_end","target_month","actual","prediction","absolute_error"]).to_csv(OUT/"validation.csv",index=False)
    payload = {"rows": json.loads(series.to_json(orient="records",date_format="iso")),
               "regions": json.loads(summary.to_json(orient="records",double_precision=12))}
    template = (ROOT/"src/dashboard_template.html").read_text(encoding="utf-8")
    (ROOT/"Prescription_Dashboard.html").write_text(template.replace("__DATA__",json.dumps(payload, separators=(",",":"))),encoding="utf-8")

if __name__ == "__main__":
    run()
