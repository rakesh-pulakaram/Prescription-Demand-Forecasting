"""Build a portable Power BI Project with an embedded snapshot and native visuals."""
import base64
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POWER = ROOT / "powerbi"
REPORT = POWER / "Prescribing.Report"
MODEL = POWER / "Prescribing.SemanticModel"
PAGE = REPORT / "definition/pages/RegionalReview"
URL = "https://developer.microsoft.com/json-schemas/fabric/item/report/"
TABLE = "Prescribing"
def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

def schema(part, version):
    return URL + "definition/" + part + "/" + version + "/schema.json"

names = ["Region", "Month", "Actual", "Holdout", "Benchmark", "Forecast", "Absolute error", "Annual period"]
measures = {
    "Observed items": ("SUM(Prescribing[Actual])", "#,0"),
    "Holdout prediction": ("SUM(Prescribing[Holdout])", "#,0"),
    "Benchmark prediction": ("SUM(Prescribing[Benchmark])", "#,0"),
    "Forecast items": ("SUM(Prescribing[Forecast])", "#,0"),
    "Holdout MAE": ("AVERAGE(Prescribing[Absolute error])", "#,0"),
    "Benchmark MAE": ("AVERAGEX(FILTER(Prescribing, NOT ISBLANK(Prescribing[Benchmark])), ABS(Prescribing[Actual] - Prescribing[Benchmark]))", "#,0"),
    "Latest annual items": ('CALCULATE([Observed items], Prescribing[Annual period] = "Latest")', "#,0"),
    "Previous annual items": ('CALCULATE([Observed items], Prescribing[Annual period] = "Previous")', "#,0"),
    "Added items": ("[Latest annual items] - [Previous annual items]", "#,0"),
    "Annual growth": ("DIVIDE([Added items], [Previous annual items])", "0.0%"),
}

def build_model():
    rows = []
    with (ROOT/"outputs/monthly.csv").open() as file:
        for entry in csv.DictReader(file):
            month = entry["month"][:7]
            period = ("Latest" if "2024-07" <= month <= "2025-06" else
                      "Previous" if "2023-07" <= month <= "2024-06" else "Other")
            rows.append([entry["region"], month] + [int(entry[key]) if entry[key] else None
                        for key in ["actual","backtest","baseline","forecast","abs_error"]] + [period])
    data = base64.b64encode(json.dumps(rows,separators=(",",":")).encode()).decode()
    types = ["text","text",*["nullable number"]*5,"text"]
    fields = ", ".join(f'#"{n}" = {t}' for n,t in zip(names,types))
    expression = [f'let Rows = Json.Document(Binary.FromText("{data}", BinaryEncoding.Base64)),',
                  f'    Source = #table(type table [{fields}], Rows),',
                  '    Dated = Table.AddColumn(Source, "Month start", each DateTime.From(Date.FromText([Month] & "-01", [Format="yyyy-MM-dd", Culture="en-US"])), type datetime)',
                  'in Dated']
    columns = [{"name":n,"dataType":("int64" if t=="nullable number" else "string"),
                "sourceColumn":n,"summarizeBy":"none"} for n,t in zip(names,types)]
    columns.append({"name":"Month start","dataType":"dateTime","formatString":"MMM yyyy",
                    "sourceColumn":"Month start","summarizeBy":"none"})
    table = {"name":TABLE,"columns":columns,"measures":[
        {"name":k,"expression":v[0],"formatString":v[1]} for k,v in measures.items()],
        "partitions":[{"name":"Snapshot","mode":"import","source":{"type":"m","expression":expression}}]}
    write(MODEL/"model.bim", {"name":"Prescribing","compatibilityLevel":1567,"model":{
        "culture":"en-US","defaultPowerBIDataSourceVersion":"powerBI_V3","tables":[table]}})
    write(MODEL/"definition.pbism", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json", "version":"1.0","settings":{}})

def field(name):
    kind = "Measure" if name in measures else "Column"
    return {kind:{"Expression":{"SourceRef":{"Entity":TABLE}},"Property":name}}

NAVY = "#142F48"
PAPER = "#FFFFFF"
INK = "#142C43"
SECONDARY = "#30465A"
GRID = "#C5D2DF"

def literal(value):
    if isinstance(value, bool):
        encoded = str(value).lower()
    elif isinstance(value, int):
        encoded = f"{value}D"
    else:
        encoded = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": encoded}}}

def style(**properties):
    result = {}
    for key, value in properties.items():
        if isinstance(value, str) and value.startswith("#"):
            result[key] = {"solid": {"color": literal(value)}}
        else:
            result[key] = literal(value)
    return [{"properties": result}]

def series_style(measure, **properties):
    entry = style(**properties)[0]
    entry["selector"] = {"metadata": TABLE + "." + measure}
    return entry

def formatting(typ):
    if typ == "slicer":
        return {"header":style(show=False), "items":style(textSize=14,fontColor=INK)}
    if typ == "card":
        return {"categoryLabels":style(show=False),
                "labels":style(color=INK,fontSize=34,bold=True,labelDisplayUnits=1)}
    if typ == "tableEx":
        return {"columnHeaders":style(backColor="#DCE8F3",fontColor=INK,fontSize=13,bold=True,wordWrap=True),
                "values":style(fontColorPrimary=INK,fontColorSecondary=INK,backColorPrimary=PAPER,
                               backColorSecondary="#F1F5F8",fontSize=14),
                "total":style(backColor="#DCE8F3",fontColor=INK,bold=True,fontSize=14),
                "grid":style(rowPadding=5,gridVertical=False,gridHorizontal=True,gridHorizontalColor=GRID)}
    series = [("Observed items","#005C70","solid","circle"),
              ("Holdout prediction","#68419A","dotted","diamond"),
              ("Forecast items","#973F0E","dashed","square")]
    return {"categoryAxis":style(axisType="Scalar",fontSize=13,labelColor=SECONDARY,showAxisTitle=False),
            "valueAxis":style(fontSize=13,labelColor=SECONDARY,showAxisTitle=False,
                              gridlineShow=True,gridlineColor=GRID),
            "legend":style(show=True,fontSize=13,labelColor=INK,showTitle=False),
            "dataPoint":[series_style(n,fill=color) for n,color,_,_ in series],
            "lineStyles":[series_style(n,strokeWidth=3,lineStyle=dash,showMarker=n!="Observed items",
                                       markerShape=marker,markerSize=6) for n,_,dash,marker in series]}

def visual(name, typ, heading, position, roles, index, mobile_position):
    x,y,w,h = position
    query = {"queryState":{role:{"projections":[{"field":field(n),"queryRef":TABLE+"."+n,
        "nativeQueryRef":n} for n in fields]} for role,fields in roles.items()}}
    if typ=="lineChart":
        query["sortDefinition"] = {"sort":[{"field":field("Month start"),"direction":"Ascending"}]}
    container = {"title":style(show=True,text=heading,fontColor=PAPER,background="#254967",
                               bold=True,fontSize=15,titleWrap=True),
                 "background":style(show=True,color=PAPER,transparency=0)}
    folder = PAGE/"visuals"/name
    write(folder/"visual.json",{"$schema":schema("visualContainer","2.1.0"),
        "name":name,"position":{"x":x,"y":y,"z":index,"height":h,"width":w,"tabOrder":index},
        "visual":{"visualType":typ,"query":query,"objects":formatting(typ),
                  "visualContainerObjects":container,"drillFilterOtherVisuals":True}})
    my,mh = mobile_position
    mobile={"$schema":schema("visualContainerMobileState","2.0.0"),
            "position":{"x":4,"y":my,"width":312,"height":mh,"z":index,"tabOrder":index}}
    if typ=="lineChart":
        mobile["objects"]={"legend":style(fontSize=10),"categoryAxis":style(fontSize=11),
                           "valueAxis":style(fontSize=11)}
    write(folder/"mobile.json",mobile)

def main():
    build_model()
    write(POWER/"Prescribing.pbip",{"$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json","version":"1.0","artifacts":[{"report":{"path":"Prescribing.Report"}}],"settings":{"enableAutoRecovery":True}})
    write(REPORT/"definition.pbir",{"$schema":URL+"definitionProperties/2.0.0/schema.json",
        "version":"4.0","datasetReference":{"byPath":{"path":"../Prescribing.SemanticModel"}}})
    write(REPORT/"definition/version.json",{"$schema":schema("versionMetadata","1.0.0"),"version":"2.0.0"})
    write(REPORT/"definition/report.json",{"$schema":schema("report","2.1.0"),"themeCollection":{}})
    write(PAGE.parent/"pages.json",{"$schema":schema("pagesMetadata","1.0.0"),"pageOrder":[PAGE.name],"activePageName":PAGE.name})
    write(PAGE/"page.json",{"$schema":schema("page","2.0.0"),"name":PAGE.name,"displayName":"Atorvastatin demand review",
         "displayOption":"FitToPage","height":700,"width":1120,
         "objects":{"background":style(color=NAVY,transparency=0)}})
    visuals = [
        ("Region","slicer","NHS region",(14,14,185,140),{"Values":["Region"]},(4,144)),
        ("Growth","card","Annual growth to Jun 2025",(209,14,281,140),{"Values":["Annual growth"]},(156,100)),
        ("Volume","card","Forecast items · Jul–Sep 2025",(500,14,318,140),{"Values":["Forecast items"]},(264,100)),
        ("Error","card","Holdout MAE / region-month",(828,14,278,140),{"Values":["Holdout MAE"]},(372,100)),
        ("Trend","lineChart","Atorvastatin prescription items by month",(14,164,1092,284),
         {"Category":["Month start"],"Y":["Observed items","Holdout prediction","Forecast items"]},(480,310)),
        ("Comparison","tableEx","Regional growth, forecast and holdout error",(14,458,1092,228),
         {"Values":["Region","Annual growth","Added items","Forecast items","Holdout MAE","Benchmark MAE"]},(798,252))]
    for index, (name, typ, heading, position, roles, mobile_position) in enumerate(visuals):
        visual(name, typ, heading, position, roles, index, mobile_position)

if __name__ == "__main__":
    main()
