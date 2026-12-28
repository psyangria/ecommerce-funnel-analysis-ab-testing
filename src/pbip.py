"""Write a Power BI project (.pbip): a data model in TMDL and a report in PBIR.

Only the file format lives here. What the dashboard contains is in src/powerbi.py.
Data is stored inside the model the way Power BI's own "Enter data" does it, so the project opens
without any file paths to fix. Refresh the model once after opening.

The .platform files let Microsoft Fabric load the project straight from a Git repository.
"""

from __future__ import annotations

import base64
import hashlib
import json
import shutil
import uuid
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
MEASURE_TABLE = "Key measures"  # "Measures" on its own is a reserved name in Power BI
M_TYPES = {"string": "type text", "int64": "Int64.Type", "double": "type number", "dateTime": "type date"}


def tag(*parts: object) -> str:
    """A stable ID, so rebuilding the project does not change every file."""
    return str(uuid.UUID(hashlib.md5("/".join(map(str, parts)).encode()).hexdigest()))


def quote(name: str) -> str:
    return name if name.isidentifier() else "'" + name.replace("'", "''") + "'"


# ---------------------------------------------------------------- data model


@dataclass
class Table:
    name: str
    data: pd.DataFrame | None = None  # stored data ...
    dax: str | None = None  # ... or a calculated table with one column called Value
    sort_by: dict[str, str] = field(default_factory=dict)
    formats: dict[str, str] = field(default_factory=dict)
    hidden: set[str] = field(default_factory=set)
    is_date: bool = False
    note: str = ""


@dataclass
class Measure:
    name: str
    dax: str
    format: str
    folder: str
    note: str


def column_type(series: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(series):
        return "dateTime"
    if pd.api.types.is_integer_dtype(series):
        return "int64"
    return "double" if pd.api.types.is_float_dtype(series) else "string"


def stored_data(df: pd.DataFrame) -> str:
    """Power Query for a table whose rows are compressed into the query itself."""
    def text(value: object, kind: str) -> str | None:
        if pd.isna(value):
            return None
        return value.strftime("%Y-%m-%d") if kind == "dateTime" else repr(float(value)) if kind == "double" else str(value)

    kinds = {c: column_type(df[c]) for c in df}
    rows = [[text(v, kinds[c]) for c, v in zip(df.columns, r, strict=True)] for r in df.itertuples(index=False)]
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)
    packed = packer.compress(json.dumps(rows, ensure_ascii=False).encode()) + packer.flush()
    fields = ", ".join(f'#"{c}" = _t' for c in df)
    types = ", ".join(f'{{"{c}", {M_TYPES[kinds[c]]}}}' for c in df)
    return "\n".join([
        "let",
        '    Source = Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText("' + base64.b64encode(packed).decode()
        + '", BinaryEncoding.Base64), Compression.Deflate)), let _t = ((type nullable text) meta [Serialized.Text = true])'
        + f" in type table [{fields}]),",
        f'    Typed = Table.TransformColumnTypes(Source, {{{types}}}, "en-US")',
        "in",
        "    Typed",
    ])


def unpack(query: str) -> list[list]:
    """The rows back out of stored_data, used by the tests."""
    packed = query.split('Binary.FromText("', 1)[1].split('"', 1)[0]
    return json.loads(zlib.decompress(base64.b64decode(packed), -15))


def indent(text: str, tabs: int) -> str:
    return "\n".join("\t" * tabs + line for line in text.splitlines())


def table_tmdl(t: Table, measures: list[Measure] = ()) -> str:
    out = [f"/// {t.note}"] if t.note else []
    out += [f"table {quote(t.name)}", f"\tlineageTag: {tag('table', t.name)}"]
    if t.is_date:
        out.append("\tdataCategory: Time")
    out.append("")
    for m in measures:
        out += [f"\t/// {m.note}", f"\tmeasure {quote(m.name)} =", indent(m.dax.strip(), 3),
                f"\t\tformatString: {m.format}", f"\t\tdisplayFolder: {m.folder}",
                f"\t\tlineageTag: {tag('measure', m.name)}", ""]
    if t.dax:
        out += ["\tcolumn Value", "\t\tformatString: 0%", f"\t\tlineageTag: {tag(t.name, 'Value')}",
                "\t\tsummarizeBy: none", "\t\tisNameInferred", "\t\tsourceColumn: [Value]", "",
                "\t\textendedProperty ParameterMetadata =", '\t\t\t\t{"version": 0}', "",
                f"\tpartition {quote(t.name)} = calculated", "\t\tmode: import", f"\t\tsource = {t.dax}", ""]
        return "\n".join(out)
    for c in t.data:
        kind = column_type(t.data[c])
        out += [f"\tcolumn {quote(c)}", f"\t\tdataType: {kind}"]
        if t.is_date and c == t.data.columns[0]:  # a table can only have one key
            out.append("\t\tisKey")
        if c in t.hidden:
            out.append("\t\tisHidden")
        if kind != "string":
            out.append(f"\t\tformatString: {t.formats.get(c, {'dateTime': 'd mmm yyyy', 'int64': '#,0'}.get(kind, '0.0'))}")
        out += [f"\t\tlineageTag: {tag(t.name, c)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {c}"]
        if c in t.sort_by:
            out.append(f"\t\tsortByColumn: {quote(t.sort_by[c])}")
        out += ["", "\t\tannotation SummarizationSetBy = User", ""]
    out += [f"\tpartition {quote(t.name)} = m", "\t\tmode: import", "\t\tsource =", indent(stored_data(t.data), 4), ""]
    return "\n".join(out)


# ---------------------------------------------------------------- report


def literal(value: object) -> dict:
    if isinstance(value, bool):
        text = str(value).lower()
    elif isinstance(value, int):
        text = f"{value}L"
    elif isinstance(value, float):
        text = f"{value:g}D"
    else:
        text = "'" + str(value).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": text}}}


def color(hex_code: str) -> dict:
    return {"solid": {"color": literal(hex_code)}}


def props(selector: dict | None = None, **values: object) -> dict:
    out = {"properties": {k: v if isinstance(v, dict) else literal(v) for k, v in values.items()}}
    return out | ({"selector": selector} if selector else {})


def col(table: str, name: str, label: str | None = None) -> dict:
    return _field("Column", table, name, label)


def mea(name: str, label: str | None = None) -> dict:
    return _field("Measure", MEASURE_TABLE, name, label)


def _field(kind: str, table: str, name: str, label: str | None) -> dict:
    out = {"field": {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}},
           "queryRef": f"{table}.{name}", "nativeQueryRef": label or name}
    return out | ({"displayName": label} if label else {})


@dataclass
class Visual:
    kind: str
    x: int
    y: int
    w: int
    h: int
    roles: dict[str, list[dict]] = field(default_factory=dict)
    title: str = ""
    subtitle: str = ""
    objects: dict = field(default_factory=dict)
    sort: tuple[dict, str] | None = None
    only: tuple[str, str, list] | None = None  # (table, column, values) shown by this visual
    alt: str = ""
    plain: bool = False  # no card background
    ignore_slicers: bool = False  # keep showing every value when a slicer on the page changes
    start: str | float = ""  # slicer only: the value selected when the report opens


def only_filter(table: str, column: str, values: list) -> dict:
    source = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": column}}
    return {"Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}], "Where": [
        {"Condition": {"In": {"Expressions": [source], "Values": [[literal(x)["expr"]] for x in values]}}}]}


def visual_json(v: Visual, page: str, n: int) -> tuple[str, dict]:
    name = tag(page, n, v.kind, v.title).replace("-", "")[:20]
    frame: dict = {
        "background": [props(show=not v.plain, **({} if v.plain else {"color": color("#FFFFFF"), "transparency": 0.0}))],
        "border": [props(show=not v.plain, **({} if v.plain else {"color": color("#E4E4E0"), "radius": 8.0}))],
        "visualHeader": [props(show=False)],
        "title": [props(show=bool(v.title), **({"text": v.title, "titleWrap": True, "fontSize": 12.0, "bold": True,
                                                "fontColor": color("#191919")} if v.title else {}))],
    }
    if v.subtitle:
        frame["subTitle"] = [props(show=True, text=v.subtitle, titleWrap=True, fontSize=9.0, fontColor=color("#666666"))]
    if v.alt or v.title:
        frame["general"] = [props(altText=v.alt or f"{v.title}. {v.subtitle}")]
    body: dict = {"visualType": v.kind}
    if v.roles:
        roles = {r: {"projections": [f | ({"active": True} if r in ("Category", "Rows") else {}) for f in fs]}
                 for r, fs in v.roles.items()}
        if v.kind == "slicer":
            roles["Values"]["projections"][0]["active"] = True
        body["query"] = {"queryState": roles}
        if v.sort:
            body["query"]["sortDefinition"] = {"sort": [{"field": v.sort[0]["field"], "direction": v.sort[1]}]}
    objects = dict(v.objects)
    if v.start:
        table, column = v.roles["Values"][0]["queryRef"].split(".", 1)
        objects["general"] = [{"properties": {"filter": {"filter": only_filter(table, column, [v.start])}}}]
    body |= {"objects": objects, "visualContainerObjects": frame, "drillFilterOtherVisuals": True}
    out = {"$schema": SCHEMA + "item/report/definition/visualContainer/2.0.0/schema.json", "name": name,
           "position": {"x": v.x, "y": v.y, "z": n * 1000, "width": v.w, "height": v.h, "tabOrder": n * 1000},
           "visual": body}
    if v.only:
        table, column, values = v.only
        out["filterConfig"] = {"filters": [{
            "name": tag(name, "filter").replace("-", "")[:20], "field": col(table, column)["field"],
            "type": "Categorical", "filter": only_filter(table, column, values)}]}
    return name, out


def write(root: Path, name: str, tables: list[Table], measures: list[Measure], links: list[tuple[str, str, str]],
          pages: list[tuple[str, list[Visual]]], theme: dict, base_theme: Path) -> None:
    """links: (many-side table, column on both sides, one-side table)."""
    def save(path: Path, content: dict | str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content, indent=2, ensure_ascii=False) + "\n")

    for part in ("SemanticModel", "Report"):
        shutil.rmtree(root / f"{name}.{part}", ignore_errors=True)
    save(root / f"{name}.pbip", {"$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                 "artifacts": [{"report": {"path": f"{name}.Report"}}],
                                 "settings": {"enableAutoRecovery": True}})
    for part in ("SemanticModel", "Report"):
        save(root / f"{name}.{part}" / ".platform", {
            "$schema": SCHEMA + "gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": part, "displayName": name}, "config": {"version": "2.0", "logicalId": tag(name, part)}})
    model = root / f"{name}.SemanticModel"
    save(model / "definition.pbism", {"$schema": SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json",
                                      "version": "4.2", "settings": {}})
    save(model / "definition" / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    everything = [*tables, Table(MEASURE_TABLE, pd.DataFrame({"Note": ["This table only holds measures"]}), hidden={"Note"})]
    save(model / "definition" / "model.tmdl", "\n".join([
        "model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
        "annotation __PBI_TimeIntelligenceEnabled = 0", "",
        *(f"ref table {quote(t.name)}" for t in everything), ""]))
    for t in everything:
        save(model / "definition" / "tables" / f"{t.name}.tmdl", table_tmdl(t, measures if t.name == MEASURE_TABLE else ()))
    save(model / "definition" / "relationships.tmdl", "\n".join(
        f"relationship {tag('link', many, column)}\n\tfromColumn: {quote(many)}.{quote(column)}\n"
        f"\ttoColumn: {quote(one)}.{quote(column)}\n" for many, column, one in links))

    report = root / f"{name}.Report"
    save(report / "definition.pbir", {"$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json",
                                      "version": "4.0",
                                      "datasetReference": {"byPath": {"path": f"../{name}.SemanticModel"}}})
    at = {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"}
    d = report / "definition"
    save(d / "version.json", {"$schema": SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json",
                              "version": "2.0.0"})
    save(d / "report.json", {
        "$schema": SCHEMA + "item/report/definition/report/3.0.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": at, "type": "SharedResources"},
            "customTheme": {"name": "theme.json", "reportVersionAtImport": at, "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources", "items": [
                {"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": [
                {"name": "theme.json", "path": "theme.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True}})
    save(report / "StaticResources" / "SharedResources" / "BaseThemes" / "CY24SU10.json", base_theme.read_text())
    save(report / "StaticResources" / "RegisteredResources" / "theme.json", theme)
    ids = [tag("page", title).replace("-", "")[:20] for title, _ in pages]
    save(d / "pages" / "pages.json", {"$schema": SCHEMA + "item/report/definition/pagesMetadata/1.0.0/schema.json",
                                      "pageOrder": ids, "activePageName": ids[0]})
    for page_id, (title, visuals) in zip(ids, pages, strict=True):
        made = [(v, *visual_json(v, page_id, n)) for n, v in enumerate(visuals, 1)]
        kept = [{"source": a, "target": b, "type": "NoFilter"}
                for v, a, _ in made if v.kind == "slicer" for w, b, _ in made if w.ignore_slicers]
        save(d / "pages" / page_id / "page.json", {
            "$schema": SCHEMA + "item/report/definition/page/2.0.0/schema.json", "name": page_id, "displayName": title,
            "displayOption": "FitToPage", "height": 720, "width": 1280,
            "objects": {"background": [props(color=color("#F6F6F4"), transparency=0.0)]},
            **({"visualInteractions": kept} if kept else {})})
        for _, visual_id, content in made:
            save(d / "pages" / page_id / "visuals" / visual_id / "visual.json", content)
