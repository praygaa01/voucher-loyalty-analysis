"""Generate the Power BI project (.pbip): data model, DAX measures and four report pages.

Open dashboard/voucher_loyalty_dashboard.pbip in Power BI Desktop, press Refresh, then
File > Save as > .pbix. Existing files are never overwritten unless you pass --force,
because Power BI writes your own edits into the same files.
"""
import json
import shutil
import sys

import pandas as pd

from config import BLUE, GREY, INK, MUTED, ORANGE, POWERBI, ROOT

NAME = "voucher_loyalty_dashboard"
DASH = ROOT / "dashboard"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
DARKGREY = "#7B8494"

# ------------------------------------------------------------------ data model
TABLES = {   # Power BI table -> (csv file, {column: type})
    "DimDate": ("dim_date", {"date": "date", "month_no": "int", "month_name": "text", "week_start": "date",
                             "weekday": "text", "weekday_no": "int"}),
    "DimHousehold": ("dim_household", {"household_id": "int", "segment": "text", "segment_order": "int", "promo_group": "text",
                                       "r_score": "int", "f_score": "int", "m_score": "int", "recency_days": "int",
                                       "age": "text", "income": "text", "household_size": "text"}),
    "DimCampaign": ("dim_campaign", {"campaign_id": "int", "campaign_name": "text", "campaign_type": "text", "start_date": "date",
                                     "end_date": "date", "duration_days": "int", "fully_observed": "text"}),
    "FactBasket": ("fact_basket", {"basket_id": "int", "household_id": "int", "date": "date", "revenue": "dec", "items": "int",
                                   "loyalty_discount": "dec", "coupon_discount": "dec", "basket_type": "text", "campaign_period": "text"}),
    "FactMailing": ("fact_mailing", {"campaign_id": "int", "household_id": "int", "redemptions": "int", "redeemed": "int"}),
    "FactHouseholdMonth": ("fact_household_month", {"household_id": "int", "month": "date", "trips": "int", "repeat_buyer": "int",
                                                    "retained_next_month": "int"}),
    "ResCohort": ("res_cohort", {"cohort": "text", "cohort_order": "int", "months_since": "int", "active": "int", "cohort_size": "int"}),
    "ResLift": ("res_lift", {"comparison": "text", "step": "int", "usd_per_week": "dec", "ci_low": "dec", "ci_high": "dec"}),
    "ResEventStudy": ("res_event_study", {"week": "int", "window": "text", "group": "text", "spend": "dec"}),
    "ResAlreadyBuying": ("res_already_buying", {"coupon_scope": "text", "buyer_status": "text", "redemption_share": "dec"}),
    "ResPromoRetention": ("res_promo_retention", {"period": "text", "period_order": "int", "group": "text", "retention": "dec"}),
}
SORT_BY = {("DimDate", "month_name"): "month_no", ("DimDate", "weekday"): "weekday_no", ("DimHousehold", "segment"): "segment_order",
           ("DimCampaign", "campaign_name"): "campaign_id", ("ResCohort", "cohort"): "cohort_order",
           ("ResLift", "comparison"): "step", ("ResPromoRetention", "period"): "period_order"}
RELATIONSHIPS = [("FactBasket", "date", "DimDate", "date"), ("FactBasket", "household_id", "DimHousehold", "household_id"),
                 ("FactMailing", "household_id", "DimHousehold", "household_id"), ("FactMailing", "campaign_id", "DimCampaign", "campaign_id"),
                 ("FactHouseholdMonth", "household_id", "DimHousehold", "household_id"), ("FactHouseholdMonth", "month", "DimDate", "date")]
TMDL_TYPE = {"int": "int64", "dec": "double", "text": "string", "date": "dateTime"}
M_TYPE = {"int": "Int64.Type", "dec": "type number", "text": "type text", "date": "type date"}

USD0, USD2, PCT, NUM, DEC = r"\$#,0", r"\$#,0.00", "0.0%", "#,0", "#,0.0"
MEASURES = [  # folder, name, DAX, format, plain-language explanation
    ("1 Sales", "Total Revenue", "SUM ( FactBasket[revenue] )", USD0, "Adds up what the retailer received for all baskets in the current filter."),
    ("1 Sales", "Transactions", "COUNTROWS ( FactBasket )", NUM, "One row per shopping trip, so counting rows counts trips."),
    ("1 Sales", "Customers", "DISTINCTCOUNT ( FactBasket[household_id] )", NUM, "Each household is counted once, however often it shops."),
    ("1 Sales", "Avg Transaction Value", "DIVIDE ( [Total Revenue], [Transactions] )", USD2, "Revenue per trip. DIVIDE returns blank instead of an error when there are no trips."),
    ("1 Sales", "Avg Items per Basket", "AVERAGE ( FactBasket[items] )", DEC, "Average item count per trip. Fuel volume is excluded."),
    ("2 Customers", "Revenue per Customer", "DIVIDE ( [Total Revenue], [Customers] )", USD0, "Observed spending per household in the period. This is not a forecast of lifetime value."),
    ("2 Customers", "Trips per Customer", "DIVIDE ( [Transactions], [Customers] )", DEC, "Purchase frequency."),
    ("2 Customers", "Revenue Share", "DIVIDE ( [Total Revenue], CALCULATE ( [Total Revenue], ALL ( DimHousehold ) ) )", PCT, "This segment's revenue divided by revenue of all households. ALL removes the household filter for the denominator."),
    ("3 Retention", "Monthly Retention Rate", "AVERAGE ( FactHouseholdMonth[retained_next_month] )", PCT, "Of the households active in a month, the share that also bought in the next month. December is blank because January 2018 is not in the data."),
    ("3 Retention", "Repeat Purchase Rate", "AVERAGE ( FactHouseholdMonth[repeat_buyer] )", PCT, "Share of active households with two or more trips in the month."),
    ("3 Retention", "Cohort Retention", "DIVIDE ( SUM ( ResCohort[active] ), SUM ( ResCohort[cohort_size] ) )", "0%", "Households still buying N months after their first purchase, divided by the cohort's starting size."),
    ("3 Retention", "Adjusted Retention", "AVERAGE ( ResPromoRetention[retention] )", PCT, "Retention after weighting mailed and unmailed households to look alike. Calculated in Python."),
    ("4 Vouchers", "Mailings", "COUNTROWS ( FactMailing )", NUM, "One row per household per campaign received."),
    ("4 Vouchers", "Voucher Redemption Rate", "DIVIDE ( SUM ( FactMailing[redeemed] ), [Mailings] )", PCT, "Share of mailings where the household used at least one voucher. It follows segment and campaign filters but not the month filter, because a mailing has no single month."),
    ("4 Vouchers", "Redemptions", "SUM ( FactMailing[redemptions] )", NUM, "Number of campaign vouchers used."),
    ("4 Vouchers", "Voucher Transaction Share", 'DIVIDE ( CALCULATE ( [Transactions], FactBasket[basket_type] = "Voucher used" ), [Transactions] )', PCT, "CALCULATE recounts the trips, keeping only those with a voucher."),
    ("4 Vouchers", "Coupon Discount", "SUM ( FactBasket[coupon_discount] )", USD0, "Total value of coupon discounts."),
    ("4 Vouchers", "Loyalty Card Discount", "SUM ( FactBasket[loyalty_discount] )", USD0, "Total value of loyalty-card price cuts."),
    ("5 Incrementality", "Spending Difference", "SUM ( ResLift[usd_per_week] )", USD2, "USD per household per week. Read one comparison at a time: the rows must not be added together."),
    ("5 Incrementality", "CI Low", "SUM ( ResLift[ci_low] )", USD2, "Lower end of the 95% confidence interval."),
    ("5 Incrementality", "CI High", "SUM ( ResLift[ci_high] )", USD2, "Upper end of the 95% confidence interval."),
    ("5 Incrementality", "Weekly Spend", "AVERAGE ( ResEventStudy[spend] )", USD2, "Weighted weekly spending around campaign launch."),
    ("5 Incrementality", "Share of Redemptions", "SUM ( ResAlreadyBuying[redemption_share] )", "0%", "Split of redemptions between existing and new buyers of the product."),
]


def table_tmdl(table, csv, cols):
    out = [f"table {table}", ""]
    for c, t in cols.items():
        out += [f"\tcolumn {c}", f"\t\tdataType: {TMDL_TYPE[t]}"]
        if t == "date":
            out.append("\t\tformatString: yyyy-mm-dd")
        if c.endswith(("_id", "_order")) or c in ("month_no", "weekday_no", "step"):
            out.append("\t\tisHidden")
        out += ["\t\tsummarizeBy: none", f"\t\tsourceColumn: {c}"]
        if (table, c) in SORT_BY:
            out.append(f"\t\tsortByColumn: {SORT_BY[table, c]}")
        out.append("")
    types = ", ".join(f'{{"{c}", {M_TYPE[t]}}}' for c, t in cols.items())
    out += [f"\tpartition {table} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
            f'\t\t\t\t    Source = Csv.Document(File.Contents(DataFolder & "{csv}.csv"), [Delimiter = ",", Columns = {len(cols)}, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
            "\t\t\t\t    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
            f'\t\t\t\t    Typed = Table.TransformColumnTypes(Headers, {{{types}}}, "en-US")', "\t\t\t\tin", "\t\t\t\t    Typed", ""]
    return "\n".join(out)


def write_model(folder):
    d = folder / "definition"
    (d / "tables").mkdir(parents=True)
    put(folder / "definition.pbism", {"$schema": SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}})
    text(d / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
    refs = "\n".join(f"ref table {t}" for t in ["_Measures", *TABLES])
    text(d / "model.tmdl", "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n"
         "\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\nannotation __PBI_TimeIntelligenceEnabled = 0\n\n" + refs + "\n")
    folder_path = "D:\\Portofolio\\voucher-loyalty-analysis\\data\\processed\\powerbi\\"
    text(d / "expressions.tmdl", f'/// Folder that holds the exported CSV files. Must end with a backslash.\nexpression DataFolder = "{folder_path}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n')
    rel = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        rel += [f"relationship {ft}_{tt}", f"\tfromColumn: {ft}.{fc}", f"\ttoColumn: {tt}.{tc}", ""]
    text(d / "relationships.tmdl", "\n".join(rel))
    for t, (csv, cols) in TABLES.items():
        have = list(pd.read_csv(POWERBI / f"{csv}.csv", nrows=1).columns)
        assert have == list(cols), f"{csv}.csv columns changed: {have}"
        text(d / "tables" / f"{t}.tmdl", table_tmdl(t, csv, cols))
    m = ["table _Measures", ""]
    for fld, name, dax, fmt, doc in MEASURES:
        m += [f"\t/// {doc}", f"\tmeasure '{name}' = {dax}", f"\t\tformatString: {fmt}", f"\t\tdisplayFolder: {fld}", ""]
    m += ["\tcolumn placeholder", "\t\tdataType: string", "\t\tisHidden", "\t\tsummarizeBy: none", "\t\tsourceColumn: placeholder", "",
          "\tpartition _Measures = m", "\t\tmode: import", "\t\tsource = #table(type table [placeholder = text], {{\"\"}})", ""]
    text(d / "tables" / "_Measures.tmdl", "\n".join(m))


# ---------------------------------------------------------------------- report
def text(path, s):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(s, encoding="utf-8", newline="\n")


def put(path, obj):
    text(path, json.dumps(obj, indent=2))


def lit(v):
    s = ("true" if v else "false") if isinstance(v, bool) else f"{v}D" if isinstance(v, (int, float)) else "'" + v.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def color(c):
    return {"solid": {"color": lit(c)}}


def expr(f):
    """'Table.column' is a column, a bare name is a measure."""
    kind, (t, c) = ("Column", f.split(".")) if "." in f else ("Measure", ("_Measures", f))
    return {kind: {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}


def proj(f, label=None, active=True):
    t, c = f.split(".") if "." in f else ("_Measures", f)
    p = {"field": expr(f), "queryRef": f"{t}.{c}", "nativeQueryRef": label or c}
    if "." in f and active:
        p["active"] = True
    if label:
        p["displayName"] = label
    return p


def paint(field, colors):
    return [{"properties": {"fill": color(c)}, "selector": {"data": [{"scopeId": {"Comparison": {
        "ComparisonKind": 0, "Left": expr(field), "Right": lit(v)["expr"]}}}]}} for v, c in colors.items()]


class Page:
    def __init__(self, root, name, display):
        self.dir, self.n = root / "pages" / name, 0
        put(self.dir / "page.json", {"$schema": SCHEMA + "item/report/definition/page/1.0.0/schema.json", "name": name,
                                     "displayName": display, "displayOption": "FitToPage", "height": 720, "width": 1280})

    def add(self, kind, box, roles=None, title=None, objects=None, sort=None, container=None):
        self.n += 1
        vid = f"v{self.n:02d}_{kind}"
        x, y, w, h = box
        v = {"visualType": kind, "drillFilterOtherVisuals": True}
        if roles:
            v["query"] = {"queryState": {r: {"projections": [
                proj(*(f if isinstance(f, tuple) else (f,)), **({"active": False} if kind == "tableEx" else {})) for f in fs]} for r, fs in roles.items()}}
            if sort:
                v["query"]["sortDefinition"] = {"sort": [{"field": expr(sort[0]), "direction": sort[1]}], "isDefaultSort": False}
        if objects:
            v["objects"] = objects
        c = dict(container or {})
        if title:
            c["title"] = [{"properties": {"show": lit(True), "text": lit(title)}}]
        if c:
            v["visualContainerObjects"] = c
        put(self.dir / "visuals" / vid / "visual.json", {
            "$schema": SCHEMA + "item/report/definition/visualContainer/1.0.0/schema.json", "name": vid,
            "position": {"x": x, "y": y, "z": self.n * 100, "width": w, "height": h, "tabOrder": self.n * 100}, "visual": v})

    def header(self, title, takeaway, slicers):
        run = lambda s, size, col, w: {"textRuns": [{"value": s, "textStyle": {"fontSize": size, "color": col, "fontWeight": w}}]}
        self.add("textbox", (16, 8, 1248 - 178 * len(slicers), 76), objects={"general": [{"properties": {"paragraphs": [
            run(title, "18pt", INK, "bold"), run(takeaway, "11pt", MUTED, "normal")]}}]})
        for i, (f, label) in enumerate(slicers):
            self.add("slicer", (1264 - 178 * (len(slicers) - i) + 8, 10, 170, 72), {"Values": [(f, label)]},
                     objects={"data": [{"properties": {"mode": lit("Dropdown")}}],
                              "header": [{"properties": {"show": lit(True), "text": lit(label)}}]})

    def cards(self, measures, y=92, h=86):
        w = (1248 - 12 * (len(measures) - 1)) / len(measures)
        for i, m in enumerate(measures):
            self.add("card", (16 + i * (w + 12), y, w, h), {"Values": [m]})


def one(c):
    return {"dataPoint": [{"properties": {"defaultColor": color(c), "fill": color(c)}}]}


def labels(**extra):
    return {"labels": [{"properties": {"show": lit(True), **extra}}]}


def axis_titles(x=None, y=None, start=None):
    def ax(t, **k):
        p = {"showAxisTitle": lit(bool(t)), **k}
        if t:
            p["titleText"] = lit(t)
        return [{"properties": p}]
    return {"categoryAxis": ax(x), "valueAxis": ax(y, **({"start": lit(start)} if start is not None else {}))}


def write_report(folder):
    d = folder / "definition"
    put(folder / "definition.pbir", {"$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                     "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    put(d / "version.json", {"$schema": SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    # Power BI needs its own base theme next to our custom theme; without it every visual renders blank.
    base, made_with = "Fluent2-CY26SU12", {"visual": "2.16.0", "report": "3.5.0", "page": "2.4.0"}
    text(folder / "StaticResources" / "SharedResources" / "BaseThemes" / f"{base}.json",
         (ROOT / "src" / "assets" / f"{base}.json").read_text(encoding="utf-8-sig"))
    put(d / "report.json", {
        "$schema": SCHEMA + "item/report/definition/report/3.5.0/schema.json",
        "themeCollection": {"baseTheme": {"name": base, "reportVersionAtImport": made_with, "type": "SharedResources"},
                            "customTheme": {"name": "corporate_theme.json", "reportVersionAtImport": made_with, "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources", "items": [
                {"name": base, "path": f"BaseThemes/{base}.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": [
                {"name": "corporate_theme.json", "path": "corporate_theme.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                     "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True}})
    solid = lambda c: {"solid": {"color": c}}
    off = {"background": [{"show": False}], "border": [{"show": False}]}
    put(folder / "StaticResources" / "RegisteredResources" / "corporate_theme.json", {
        "name": "corporate_theme.json", "dataColors": [BLUE, ORANGE, "#1B998B", DARKGREY, "#7A5BA8", "#B4532A"],
        "background": "#FFFFFF", "foreground": INK, "tableAccent": BLUE, "minimum": "#EAF1F9", "maximum": BLUE,
        "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": INK},
                        "label": {"fontFace": "Segoe UI", "fontSize": 9, "color": MUTED},
                        "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 22, "color": INK}},
        "visualStyles": {
            "*": {"*": {"background": [{"show": True, "color": solid("#FFFFFF"), "transparency": 0}],
                        "border": [{"show": True, "color": solid("#E1E5EB"), "radius": 8}],
                        "title": [{"titleWrap": True, "fontSize": 11, "fontFamily": "Segoe UI Semibold", "fontColor": solid(INK)}],
                        "subTitle": [{"show": False}],
                        "padding": [{"left": 10, "top": 8, "right": 10, "bottom": 6}]}},
            "card": {"*": {"labels": [{"fontSize": 20, "labelDisplayUnits": 1}], "categoryLabels": [{"show": True, "fontSize": 10}],
                           "padding": [{"left": 4, "top": 4, "right": 4, "bottom": 4}]}},
            "lineChart": {"*": {"lineStyles": [{"lineChartType": "linear", "strokeWidth": 2, "showMarker": True, "markerSize": 5}]}},
            "clusteredBarChart": {"*": {"labels": [{"labelDisplayUnits": 1}]}},
            "tableEx": {"*": {"title": [{"show": True}], "subTitle": [{"show": False}]}},
            "pivotTable": {"*": {"title": [{"show": True}], "subTitle": [{"show": False}]}},
            "slicer": {"*": {"padding": [{"left": 8, "top": 4, "right": 8, "bottom": 4}]}},
            "page": {"*": {"background": [{"color": solid("#F3F5F8"), "transparency": 0}],
                           "outspace": [{"color": solid("#F3F5F8"), "transparency": 0}]}},
            "textbox": {"*": off}}})

    seg, promo, month = ("DimHousehold.segment", "Segment"), ("DimHousehold.promo_group", "Voucher group"), ("DimDate.month_name", "Month")
    kind = {"Voucher used": ORANGE, "No voucher": BLUE}
    pair = {"Mailed": BLUE, "Not mailed": DARKGREY}
    asc = lambda f: (f, "Ascending")

    p = Page(d, "p1_overview", "Executive Overview")
    p.header("Do vouchers drive purchases? Executive overview",
             "Vouchers appear in 6% of trips. They are bigger, but that is not proof of extra sales.", [month, seg, promo])
    p.cards(["Total Revenue", "Transactions", "Customers", "Avg Transaction Value", "Voucher Redemption Rate"])
    p.add("lineChart", (16, 190, 618, 256), {"Category": [month], "Y": ["Total Revenue"]}, "Monthly revenue", {**one(BLUE), **axis_titles(start=0)}, asc(month[0]))
    p.add("clusteredColumnChart", (646, 190, 618, 256), {"Category": [month], "Y": ["Transactions"]}, "Monthly transactions", {**one(BLUE), **axis_titles()}, asc(month[0]))
    p.add("clusteredBarChart", (16, 458, 404, 250), {"Category": [("FactBasket.basket_type", "Basket type")], "Y": ["Avg Transaction Value"]},
          "Average transaction value: voucher vs no voucher", {"dataPoint": paint("FactBasket.basket_type", kind), **labels(), **axis_titles()})
    p.add("lineChart", (432, 458, 404, 250), {"Category": [month], "Y": ["Voucher Transaction Share"]}, "Share of transactions using a voucher",
          {**one(ORANGE), **axis_titles(start=0)}, asc(month[0]))
    p.add("lineChart", (848, 458, 416, 250), {"Category": [month], "Y": ["Trips per Customer"]}, "Trips per active customer each month",
          {**one(BLUE), **axis_titles(start=0)}, asc(month[0]))

    p = Page(d, "p2_customers", "Customer Intelligence")
    p.header("Customer intelligence: who creates the value?",
             "Champions are 23% of households and half of revenue. At Risk households spend as much as Loyal ones but are slipping.", [month, promo])
    p.cards(["Customers", "Revenue per Customer", "Trips per Customer", "Avg Transaction Value"])
    bars = [("Customers", "Households by segment"), ("Revenue Share", "Share of revenue by segment"), ("Revenue per Customer", "Average spending per household"),
            ("Trips per Customer", "Purchase frequency (trips per household)")]
    for i, (m, t) in enumerate(bars):
        p.add("clusteredBarChart", (16 + (i % 2) * 418, 190 + (i // 2) * 264, 406, 252), {"Category": [seg], "Y": [m]}, t,
              {**one(BLUE), **labels(), **axis_titles()}, asc(seg[0]))
    p.add("tableEx", (852, 190, 412, 516), {"Values": [seg, "Customers", ("Revenue Share", "Revenue"), ("Avg Transaction Value", "Basket"),
          ("Voucher Redemption Rate", "Redeemed")]}, "Customer value by segment", sort=asc(seg[0]))

    p = Page(d, "p3_retention", "Retention & Loyalty")
    p.header("Retention and loyalty: do customers come back?",
             "About nine in ten active households return the next month. Households first seen later in the year drop off faster.", [seg, promo])
    p.cards(["Monthly Retention Rate", "Repeat Purchase Rate", "Trips per Customer"])
    heat = {"values": [{"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {"Input": expr("Cohort Retention"), "FillRule": {
        "linearGradient2": {"min": {"color": {"Literal": {"Value": "'#EAF1F9'"}}}, "max": {"color": {"Literal": {"Value": "'#7FB0E0'"}}},
                            "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'noColor'"}}}}}}}}}}},
        "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": "_Measures.Cohort Retention"}}],
        "subTotals": [{"properties": {"rowSubtotals": lit(False), "columnSubtotals": lit(False)}}]}
    p.add("pivotTable", (16, 190, 760, 256), {"Rows": [("ResCohort.cohort", "First purchase")], "Columns": [("ResCohort.months_since", "Months since")],
          "Values": ["Cohort Retention"]}, "Cohort retention by months since first purchase (cohorts of 40+ households, not filtered by slicers)", heat)
    p.add("lineChart", (788, 190, 476, 256), {"Category": [month], "Y": ["Monthly Retention Rate"]}, "Active households that return the next month",
          {**one(BLUE), **axis_titles(start=0)}, asc(month[0]))
    p.add("lineChart", (16, 458, 404, 250), {"Category": [month], "Y": ["Repeat Purchase Rate"]}, "Households with 2+ trips in the month",
          {**one(BLUE), **axis_titles(start=0)}, asc(month[0]))
    p.add("clusteredBarChart", (432, 458, 404, 250), {"Category": [seg], "Y": ["Monthly Retention Rate"]}, "Monthly retention by segment",
          {**one(BLUE), **labels(), **axis_titles()}, asc(seg[0]))
    p.add("lineChart", (848, 458, 416, 250), {"Category": [("ResPromoRetention.period", "Month")], "Y": ["Adjusted Retention"],
          "Series": [("ResPromoRetention.group", "Group")]}, "Still buying later: mailed vs similar unmailed (association only)",
          {"dataPoint": paint("ResPromoRetention.group", pair), **axis_titles(start=0)}, asc("ResPromoRetention.period"))

    steps = {"1. Before launch, all households": GREY, "2. During campaign, matched": GREY, "3. Change since launch, matched (lift)": ORANGE}
    p = Page(d, "p4_promotions", "Promotional Effectiveness")
    p.header("Promotional effectiveness: is the spending incremental?",
             "Estimated lift: +$0.69 per household per week, 95% interval -$0.59 to +$1.98. No clear evidence of extra spending.", [seg, ("DimCampaign.campaign_type", "Campaign type")])
    p.cards(["Mailings", "Redemptions", "Voucher Redemption Rate", "Coupon Discount", "Loyalty Card Discount"])
    p.add("clusteredBarChart", (16, 190, 470, 256), {"Category": [("ResLift.comparison", "Comparison")], "Y": ["Spending Difference"]},
          "Mailed minus unmailed, USD per household per week", {"dataPoint": paint("ResLift.comparison", steps), **labels(), **axis_titles()}, asc("ResLift.comparison"))
    p.add("lineChart", (498, 190, 470, 256), {"Category": [("ResEventStudy.week", "Week")], "Y": ["Weekly Spend"], "Series": [("ResEventStudy.group", "Group")]},
          "Weekly spend around launch (week 0): the gap comes first",
          {"dataPoint": paint("ResEventStudy.group", pair), **axis_titles("Weeks from launch", None, 0)}, asc("ResEventStudy.week"))
    p.add("clusteredBarChart", (980, 190, 284, 256), {"Category": [("FactBasket.basket_type", "Basket type")], "Y": ["Avg Transaction Value"]},
          "Average basket value", {"dataPoint": paint("FactBasket.basket_type", kind), **labels(), **axis_titles()})
    p.add("tableEx", (16, 458, 470, 250), {"Values": [("DimCampaign.campaign_name", "Campaign"), ("DimCampaign.campaign_type", "Type"), "Mailings",
          ("Voucher Redemption Rate", "Redemption rate"), "Redemptions"]}, "Campaign performance", sort=("Mailings", "Descending"))
    p.add("hundredPercentStackedBarChart", (498, 458, 470, 250), {"Category": [("ResAlreadyBuying.coupon_scope", "Coupon type")], "Y": ["Share of Redemptions"],
          "Series": [("ResAlreadyBuying.buyer_status", "Buyer")]}, "Was the household already buying the product?",
          {"dataPoint": paint("ResAlreadyBuying.buyer_status", {"Already buying": BLUE, "New to the product": ORANGE}), **labels(labelPrecision=lit(0)), **axis_titles()})
    p.add("clusteredBarChart", (980, 458, 284, 250), {"Category": [seg], "Y": ["Voucher Redemption Rate"]}, "Redemption rate per mailing",
          {**one(ORANGE), **labels(), **axis_titles()}, asc(seg[0]))

    put(d / "pages" / "pages.json", {"$schema": SCHEMA + "item/report/definition/pagesMetadata/1.0.0/schema.json",
                                     "pageOrder": ["p1_overview", "p2_customers", "p3_retention", "p4_promotions"], "activePageName": "p1_overview"})


def write_dax_doc():
    o = ["# DAX measures", "", "Every measure lives in the `_Measures` table, grouped in display folders. This file is generated from `src/build_powerbi.py`.", "",
         "**Measure vs column.** A column stores a value for every row. A *measure* is a formula that Power BI recalculates for whatever is selected "
         "(satu rumus, hasilnya mengikuti filter yang sedang aktif). That is why one `Total Revenue` measure works on every page.", "",
         "**`CALCULATE`** runs a measure again with a changed filter. **`DIVIDE`** divides safely when the denominator is zero.", ""]
    last = None
    for fld, name, dax, _, doc in MEASURES:
        if fld != last:
            o += [f"## {fld[2:]}", ""]
            last = fld
        o += [f"### {name}", "", "```dax", f"{name} = {dax}", "```", "", doc, ""]
    text(DASH / "dax_measures.md", "\n".join(o))


def main():
    write_dax_doc()
    pbip, folders = DASH / f"{NAME}.pbip", [DASH / f"{NAME}.Report", DASH / f"{NAME}.SemanticModel"]
    if pbip.exists() and "--force" not in sys.argv:
        print("  Power BI project already exists, left untouched (use --force to regenerate)")
        return
    for f in folders:
        shutil.rmtree(f, ignore_errors=True)
    write_report(folders[0])
    write_model(folders[1])
    put(pbip, {"$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
               "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    print(f"  wrote {pbip.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
