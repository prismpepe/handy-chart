"""表のデータから、Vega-Lite の仕様（JSON）を作る。

画面に依存しない（文字列・数値を受け取り、辞書を返す）。試験は tests/test_chartspec.py と、実際の画面
（tests/gui_check.py）。

**読み取れない行は、黙って捨てず、警告に出す**（図から消えたことに気づけなくなるため）。
データの列は、Vega-Lite の中では役割の名前（c・v・s など）で持つ。見出しの文字は、軸の題にだけ使う
（見出しに記号や空白があっても、Vega-Lite の項目名として壊れない）。
"""
import csv
import io
import json
import re
import unicodedata

SCHEMA = "https://vega.github.io/schema/vega-lite/v5.json"
DEFAULT_WIDTH, DEFAULT_HEIGHT = 640, 380
MAX_ROWS = 20000          # 超えると、描画が重くなる。切り捨てずに、その旨を警告して先頭だけ描く


# ---------------------------------------------------------------- 表の読み取り
def parse_table(text, delimiter=None):
    """タブ区切り（Excel からの貼り付け）・カンマ区切り・セミコロン区切りの文字を、行の一覧にする。空行は除く。"""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not text.strip():
        return []
    delim = delimiter or sniff_delimiter(text)
    rows = []
    for row in csv.reader(io.StringIO(text), delimiter=delim):
        cells = [c.strip() for c in row]
        if any(cells):
            rows.append(cells)
    return rows


def sniff_delimiter(text):
    """区切りの文字。タブがあればタブ、なければ、先頭の数行で、いちばん安定して現れるもの（, ; |）。"""
    if "\t" in text:
        return "\t"
    lines = [l for l in text.split("\n") if l.strip()][:20]
    best, best_n = ",", 0
    for d in (",", ";", "|"):
        counts = [l.count(d) for l in lines]
        if counts and min(counts) > 0 and len(set(counts)) == 1 and counts[0] > best_n:
            best, best_n = d, counts[0]
    if best_n == 0:                       # 揃って現れるものが無ければ、多く現れるほう
        best = max((",", ";", "|"), key=lambda d: sum(l.count(d) for l in lines))
    return best


def decode_bytes(data):
    """CSV などのバイト列を文字にする。UTF-8（BOM 付きも）を試し、だめなら CP932（Excel の「CSV」）。戻り値は (文字, 符号化の名前)。"""
    for enc in ("utf-8-sig", "cp932"):
        try:
            return data.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), "utf-8（読めない文字あり）"


_NUM = re.compile(r"^[-+]?(\d+(\.\d*)?|\.\d+)(e[-+]?\d+)?$", re.I)
_DATE_RES = [
    (re.compile(r"^(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?$"), lambda m: (m[1], m[2], m[3])),
    (re.compile(r"^(\d{4})[-/.年](\d{1,2})月?$"), lambda m: (m[1], m[2], "1")),
]


def parse_number(s):
    """数値の文字を数にする。全角・桁区切りのカンマ・末尾の % や 円 を許す。読めなければ None。"""
    t = unicodedata.normalize("NFKC", str(s)).strip().replace(",", "").replace(" ", "")
    for suf in ("%", "円", "人", "件", "個", "台", "点"):
        if t.endswith(suf):
            t = t[:-len(suf)]
            break
    if not t or not _NUM.match(t):
        return None
    v = float(t)
    return int(v) if v == int(v) and abs(v) < 1e15 and "." not in t and "e" not in t.lower() else v


def parse_date(s):
    """日付の文字を ISO（YYYY-MM-DD）にする。読めなければ None。"""
    t = unicodedata.normalize("NFKC", str(s)).strip()
    for rx, pick in _DATE_RES:
        m = rx.match(t)
        if m:
            y, mo, d = (int(x) for x in pick(m))
            if 1 <= mo <= 12 and 1 <= d <= 31:
                return "%04d-%02d-%02d" % (y, mo, d)
    return None


def column_type(values):
    """列の値の種類: quantitative（すべて数）・temporal（すべて日付）・nominal。空の値は数えない。"""
    vals = [v for v in values if str(v).strip() != ""]
    if not vals:
        return "nominal"
    if all(parse_number(v) is not None for v in vals):
        return "quantitative"
    if all(parse_date(v) is not None for v in vals):
        return "temporal"
    return "nominal"


# ---------------------------------------------------------------- 図の種類の定義
# roles: (記号, 表示名, 必須か, 値の種類)。値の種類: cat=ことば / num=数 / any=自由（数・日付・ことば）/ opt_num=数（省略可）
KINDS = {
    "bar": {"label": "棒グラフ", "wide": True, "roles": [("c", "項目", 1, "cat"), ("v", "値", 1, "num"), ("s", "系列", 0, "cat")]},
    "line": {"label": "折れ線", "wide": True, "roles": [("x", "項目", 1, "any"), ("v", "値", 1, "num"), ("s", "系列", 0, "cat")]},
    "area": {"label": "面グラフ", "wide": True, "roles": [("x", "項目", 1, "any"), ("v", "値", 1, "num"), ("s", "系列", 0, "cat")]},
    "combo": {"label": "棒＋折れ線", "wide": True, "roles": [("x", "項目", 1, "any"), ("v", "値", 1, "num"), ("s", "系列", 0, "cat")]},
    "scatter": {"label": "散布図", "roles": [("x", "横軸", 1, "num"), ("y", "縦軸", 1, "num"), ("s", "色分け", 0, "any"), ("z", "大きさ", 0, "num"), ("n", "名前", 0, "cat")]},
    "pie": {"label": "円グラフ", "roles": [("c", "項目", 1, "cat"), ("v", "値", 1, "num")]},
    "histogram": {"label": "ヒストグラム", "roles": [("v", "値", 1, "num")]},
    "boxplot": {"label": "箱ひげ図", "roles": [("c", "項目", 0, "cat"), ("v", "値", 1, "num")]},
    "heatmap": {"label": "ヒートマップ", "wide": True, "matrix": True, "heads": ["縦の項目（1 列目）", "横の項目 "], "roles": [("x", "横", 1, "cat"), ("y", "縦", 1, "cat"), ("v", "値", 1, "num")]},
    "candle": {"label": "ローソク足", "roles": [("d", "日付", 1, "any"), ("o", "始値", 1, "num"), ("h", "高値", 1, "num"), ("l", "安値", 1, "num"), ("c", "終値", 1, "num")]},
    "waterfall": {"label": "ウォーターフォール", "roles": [("c", "項目", 1, "cat"), ("v", "増減", 0, "num"), ("t", "合計", 0, "cat")]},
    "errorbar": {"label": "誤差棒", "roles": [("c", "項目", 1, "cat"), ("v", "値", 1, "num"), ("e", "誤差（±）", 0, "num")]},
    "dumbbell": {"label": "ダンベル", "roles": [("c", "項目", 1, "cat"), ("a", "前", 1, "num"), ("b", "後", 1, "num")]},
    "polar": {"label": "極座標（鶏頭図）", "roles": [("c", "項目", 1, "cat"), ("v", "値", 1, "num")]},
    "funnel": {"label": "ファネル", "roles": [("c", "段階", 1, "cat"), ("v", "人数", 1, "num")]},
    "gantt": {"label": "ガント", "roles": [("c", "タスク", 1, "cat"), ("a", "開始", 1, "any"), ("b", "終了", 1, "any"), ("s", "担当（色分け）", 0, "cat")]},
    "parallel": {"label": "平行座標", "wide": True, "heads": ["名前（1 列目）", "軸 "], "roles": [("c", "名前", 1, "cat"), ("v", "値", 1, "num"), ("s", "軸", 1, "cat")]},
    "bump": {"label": "バンプチャート", "wide": True, "heads": ["項目（1 列目）", "期間 "], "roles": [("c", "項目", 1, "cat"), ("v", "値", 1, "num"), ("s", "期間", 1, "cat")]},
    "calendar": {"label": "カレンダー", "roles": [("d", "日付", 1, "any"), ("v", "値", 0, "num")]},
    "violin": {"label": "バイオリン図", "roles": [("c", "項目", 0, "cat"), ("v", "値", 1, "num")]},
    "ridge": {"label": "リッジライン", "roles": [("c", "項目", 1, "cat"), ("v", "値", 1, "num")]},
    "strip": {"label": "ストリップ", "roles": [("c", "項目", 0, "cat"), ("v", "値", 1, "num")]},
    "band": {"label": "帯つき折れ線", "roles": [("x", "項目", 1, "any"), ("v", "値", 1, "num"), ("l", "下限", 1, "num"), ("h", "上限", 1, "num")]},
    "splom": {"label": "散布図行列", "wide": True, "heads": ["名前（1 列目）", "列 "], "roles": [("c", "名前", 1, "cat"), ("v", "値", 1, "num"), ("s", "列", 1, "cat")]},
    "mosaic": {"label": "モザイク図", "roles": [("c", "横の区分", 1, "cat"), ("s", "縦の区分", 1, "cat"), ("v", "値", 1, "num")]},
    "pareto": {"label": "パレート図", "roles": [("c", "項目", 1, "cat"), ("v", "件数", 1, "num")]},
    "pyramid": {"label": "人口ピラミッド", "roles": [("c", "区分", 1, "cat"), ("l", "左", 1, "num"), ("r", "右", 1, "num")]},
    "slope": {"label": "スロープチャート", "roles": [("c", "項目", 1, "cat"), ("a", "前", 1, "num"), ("b", "後", 1, "num")]},
    "bullet": {"label": "バレットチャート", "roles": [("c", "項目", 1, "cat"), ("v", "実績", 1, "num"), ("t", "目標", 1, "num"), ("m", "上限", 0, "num")]},
    "radar": {"label": "レーダー", "wide": True, "heads": ["名前（1 列目）", "軸 "], "roles": [("c", "名前", 1, "cat"), ("v", "値", 1, "num"), ("s", "軸", 1, "cat")]},
}

SCHEMES = ["tableau10", "category10", "set2", "pastel1", "dark2", "blues", "greens", "oranges", "reds", "viridis", "plasma", "turbo"]

DEFAULT_OPTS = {
    "bar": {"orient": "v", "stack": "zero", "sort": "none", "labels": False, "top": None, "shape": "bar"},
    "line": {"points": True, "smooth": False, "step": False, "labels": False, "cumulative": False, "control": False},
    "area": {"stack": "zero", "cumulative": False},
    "candle": {},
    "waterfall": {"labels": True},
    "errorbar": {"mark": "bar"},
    "dumbbell": {},
    "polar": {},
    "funnel": {},
    "gantt": {},
    "parallel": {},
    "bump": {},
    "calendar": {"agg": "sum", "yearrows": True},
    "radar": {"points": True},
    "pareto": {"ref80": True},
    "violin": {}, "ridge": {}, "strip": {}, "band": {}, "splom": {}, "mosaic": {"labels": False},
    "pyramid": {"labels": False},
    "slope": {},
    "bullet": {"labels": True},
    "combo": {"stack": "group", "dual": False, "marks": []},
    "scatter": {"trend": "none"},
    "pie": {"donut": False, "labels": True},
    "histogram": {"bins": 10},
    "boxplot": {"points": False},
    "heatmap": {"labels": False},
}


KEEP_SERIES_KINDS = ("combo", "parallel", "bump", "radar", "splom")        # 系列が 1 つでも、系列の名前を残す図


def _opt(opts, kind, key):
    o = opts.get(key) if isinstance(opts, dict) else None
    return DEFAULT_OPTS[kind][key] if o is None else o


# ---------------------------------------------------------------- 仕様を作る
def _widen(names, rows, keep_series=False):
    """棒・折れ線・面の表は「項目｜系列 1｜系列 2｜…」の横長（Handy Diagram の XY チャートと同じ。Excel の表のまま使える）。
    内部の「項目・値・系列」の縦長に直す。戻り値は (見出し, 行, 警告)。"""
    names = list(names or [])
    ncol = max([len(r) for r in rows] + [len(names), 2])
    cell = lambda r, j: (str(r[j]).strip() if j < len(r) and r[j] is not None else "")
    sname = lambda j: (names[j].strip() if j < len(names) and names[j] and names[j].strip() else "系列 %d" % j)
    series = [j for j in range(1, ncol) if any(cell(r, j) for r in rows)]
    item = (names[0].strip() if names and names[0] and names[0].strip() else "") or "項目"
    warns, out = [], []
    for ri, r in enumerate(rows):
        for j in series:
            raw = cell(r, j)
            if raw == "":
                continue
            if parse_number(raw) is None:
                warns.append("%d 行目の「%s」が数値ではないため、この値を除きました: %s" % (ri + 1, sname(j), raw[:20]))
                continue
            out.append([cell(r, 0), raw, sname(j) if len(series) > 1 or keep_series else ""])
    one = sname(series[0]) if len(series) == 1 and not keep_series else "値"
    return [item, one, "系列"], out, warns, [(j, sname(j)) for j in series]


def _matrix(names, rows):
    """ヒートマップの表は、クロス集計の形（1 列目が縦の項目、1 行目が横の項目、マスが値）。
    内部の「横｜縦｜値」の縦長に直す。戻り値は (見出し, 行, 警告)。"""
    names = list(names or [])
    ncol = max([len(r) for r in rows] + [len(names), 2])
    cell = lambda r, j: (str(r[j]).strip() if j < len(r) and r[j] is not None else "")
    cname = lambda j: (names[j].strip() if j < len(names) and names[j] and names[j].strip() else "列 %d" % j)
    cols = [j for j in range(1, ncol) if any(cell(r, j) for r in rows)]
    row_title = (names[0].strip() if names and names[0] and names[0].strip() else "") or "縦"
    warns, out = [], []
    for ri, r in enumerate(rows):
        for j in cols:
            raw = cell(r, j)
            if raw == "":
                continue
            if not cell(r, 0):
                warns.append("%d 行目は、行の名前（1 列目）が空のため、値を除きました" % (ri + 1))
                break
            if parse_number(raw) is None:
                warns.append("%d 行目の「%s」が数値ではないため、この値を除きました: %s" % (ri + 1, cname(j), raw[:20]))
                continue
            out.append([cname(j), cell(r, 0), raw])
    return ["横", row_title, "値"], out, warns


def build(kind, names, rows, opts=None):
    """kind: 図の種類 / names: 各列の見出し（空なら役割の名前）/ rows: 行の一覧（文字）/ opts: 設定。
    戻り値は {"spec": 辞書か None, "warnings": [...], "error": ""}。"""
    opts = opts or {}
    if kind not in KINDS:
        return _fail("知らない種類です: %s" % kind)
    roles = KINDS[kind]["roles"]
    warns = []
    if KINDS[kind].get("wide"):
        if rows and not any(str(v).strip() for r in rows for v in r[1:]):
            return _fail(("値のマス（2 列目から）" if KINDS[kind].get("matrix") else "系列の列（2 列目から）") + "に値がありません")
        if KINDS[kind].get("matrix"):
            names, rows, warns = _matrix(names, rows)
            opts = dict(opts, _matrix=True)
        else:
            names, rows, warns, snames = _widen(names, rows, keep_series=(kind in KEEP_SERIES_KINDS))
            opts = dict(opts, _series=snames)
        if not rows and warns:
            return {"spec": None, "warnings": warns, "error": "数値の読み取れる値がありません"}
    titles = {}
    for i, (key, label, req, vt) in enumerate(roles):
        n = (names[i] if i < len(names) else "") or ""
        titles[key] = n.strip() or label
    data = []
    types = {}
    cols = {key: [(r[i] if i < len(r) else "") for r in rows] for i, (key, *_r) in enumerate(roles)}
    for key, label, req, vt in roles:
        types[key] = column_type(cols[key]) if vt in ("any",) else {"num": "quantitative", "cat": "nominal"}[vt]
    used = [key for key, label, req, vt in roles if any(str(v).strip() for v in cols[key])]
    for key, label, req, vt in roles:
        if req and key not in used and rows:
            return _fail("「%s」の列に値がありません" % titles[key])
    if not rows:
        return _fail("データがありません")
    skipped = 0
    for ri, r in enumerate(rows):
        rec = {}
        ok = True
        for i, (key, label, req, vt) in enumerate(roles):
            raw = (r[i] if i < len(r) else "").strip()
            if raw == "":
                if req:
                    ok = False
                continue
            if types[key] == "quantitative":
                v = parse_number(raw)
                if v is None:
                    if req:
                        ok = False
                        warns.append("%d 行目の「%s」が数値ではないため、この行を除きました: %s" % (ri + 1, titles[key], raw[:20]))
                    continue
                rec[key] = v
            elif types[key] == "temporal":
                rec[key] = parse_date(raw) or raw
            else:
                rec[key] = raw
        if ok:
            data.append(rec)
        else:
            skipped += 1
    if skipped and not any("除きました" in w for w in warns):
        warns.append("必須の列が空の行が %d 行あり、除きました" % skipped)
    if not data:
        return _fail("描ける行がありません")
    if len(data) > MAX_ROWS:
        warns.append("行が多いため、先頭の %d 行だけで描きました（全 %d 行）" % (MAX_ROWS, len(data)))
        data = data[:MAX_ROWS]
    scheme = opts.get("scheme") if opts.get("scheme") in SCHEMES else None
    try:
        spec = _BUILDERS[kind](data, types, titles, used, opts, scheme)
    except Exception as e:        # 想定外の入力でも、画面を止めない
        return _fail("図を作れませんでした: %s" % e)
    spec.setdefault("data", {"values": data})
    return {"spec": _finish(kind, spec, opts), "warnings": warns, "error": ""}


BASE_FONT = 10          # Vega-Lite の軸の目盛りの既定の大きさ


def _font(v):
    """文字の大きさ（px）。6〜48 の数だけ受け付け、それ以外は None（指定なし）。"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(round(f)) if 6 <= f <= 48 else None


def _apply_fontsize(spec, opts):
    """軸（と表題・図の中の文字）と、凡例の文字の大きさを、別々に決める。"""
    f, g = _font(opts.get("fontsize")), _font(opts.get("legendsize"))
    if f is None and g is None:
        return
    cfg = spec.setdefault("config", {})
    if g is not None:
        cfg.setdefault("legend", {}).update({"labelFontSize": g, "titleFontSize": g + 1})
    if f is None:
        return
    cfg.setdefault("axis", {}).update({"labelFontSize": f, "titleFontSize": f + 1})
    cfg.setdefault("header", {}).update({"labelFontSize": f, "titleFontSize": f + 1})
    cfg.setdefault("title", {})["fontSize"] = f + 3
    ratio = f / BASE_FONT

    def walk(n):
        if isinstance(n, dict):
            m = n.get("mark")
            if isinstance(m, dict) and isinstance(m.get("fontSize"), (int, float)):
                m["fontSize"] = max(6, int(round(m["fontSize"] * ratio)))
            for x in n.values():
                walk(x)
        elif isinstance(n, list):
            for x in n:
                walk(x)
    walk(spec)


def _finish(kind, spec, opts):
    """どの入力でも共通の仕上げ: スキーマ・表題・大きさ・基準線。"""
    spec["$schema"] = SCHEMA
    t = str(opts.get("title") or "").strip()
    if t:
        spec["title"] = t
    _apply_fontsize(spec, opts)
    # 大きさは、画面いっぱい（container）にせず、数で決める。container のままだと、Markdown のエディターなど、
    # 高さが内容で決まる場所に貼ったときに、図が縦へ延々と伸びる（高さが高さを呼ぶ）
    W, H = _size(opts.get("width"), DEFAULT_WIDTH), _size(opts.get("height"), DEFAULT_HEIGHT)
    spec["autosize"] = {"type": "fit", "contains": "padding"}
    if "facet" in spec and "spec" in spec:            # 段に分けた図は、幅・高さを、1 枚ごとの図に付ける
        spec["spec"]["width"] = W
        spec["spec"]["height"] = int(spec.pop("_panel_height", H))
        return spec
    pw, ph = spec.pop("_panel_w", None), spec.pop("_panel_h", None)
    cols = spec.pop("_cols", 1)
    panels = bool(opts.get("fluid")) and kind in PANEL_KINDS
    if "concat" in spec:                              # 散布図行列: 幅・高さは、1 枚ごとの図に付けてある
        if panels:                                    # 1 枚の幅は、描く側が、枠の幅から決める（ヒントを知らない所では、数のまま）
            spec["usermeta"] = {"fluidPanels": {"cols": spec["columns"], "min": 90}}
        return spec
    spec["width"], spec["height"] = pw or W, ph or H
    enc = spec.get("encoding") or {}
    if "column" in enc or "row" in enc:               # 小分割（列・行）の図では、fit が使えない（図が広がってしまう）
        spec["autosize"] = {"type": "pad"}
    if panels:                                        # 小分割の図（バイオリン・リッジライン）: 幅は数のまま。1 枚の幅を、描く側が決める
        spec["usermeta"] = {"fluidPanels": {"cols": cols, "min": 80}}
    elif opts.get("fluid") and kind not in NO_FLUID_KINDS and not pw and not (opts.get("facet") and kind in FACET_KINDS):
        if kind in ASPECT_KINDS:                      # 縦横比のヒント。描く側が、枠の幅から高さを決める（ヒントを知らない所では、数の高さで描く）
            spec["usermeta"] = {"aspectRatio": round(W / H, 4)}
        spec["width"] = "container"                   # 横幅だけ可変（貼り先の幅いっぱい）。高さは数のまま（高さが内容で決まる場所で、伸び続けないように）
    spec = _apply_control(kind, spec, opts)
    spec = _apply_range(kind, spec, opts)
    spec = _apply_ref(kind, spec, opts)
    if opts.get("facet") and kind in FACET_KINDS:
        spec = _wrap_facet(spec, opts)
    return spec


FACET_KINDS = ("bar", "line", "area", "scatter")


def _uses_series(node):
    if isinstance(node, dict):
        if node.get("field") == "s":
            return True
        return any(_uses_series(v) for v in node.values())
    if isinstance(node, list):
        return any(_uses_series(v) for v in node)
    return False


def _hide_legend(node):
    if isinstance(node, dict):
        c = node.get("color")
        if isinstance(c, dict) and c.get("field") == "s":
            c["legend"] = None
        for v in node.values():
            _hide_legend(v)
    elif isinstance(node, list):
        for v in node:
            _hide_legend(v)


def _wrap_facet(spec, opts):
    """系列（色分け）ごとに、小さな図へ分ける。データと変換は外へ出し、見出しに系列の名前を出す。"""
    if not _uses_series(spec.get("encoding") or spec.get("layer")):
        return spec                      # 系列が無ければ、分けない
    names = opts.get("_series") or []
    cols = max(1, min(3, len(names) or 3))
    inner = {k: v for k, v in spec.items() if k not in ("$schema", "data", "transform", "title", "autosize", "width", "height")}
    _hide_legend(inner)
    inner["width"] = max(120, spec["width"] // cols - 60)
    inner["height"] = max(100, int(spec["height"] * 0.55))
    out = {"$schema": spec["$schema"], "data": spec["data"], "autosize": spec["autosize"],
           "facet": {"field": "s", "type": "nominal", "columns": cols, "title": None}, "spec": inner}
    if "transform" in spec:
        out["transform"] = spec["transform"]
    if "title" in spec:
        out["title"] = spec["title"]
    return out


URL_RE = re.compile(r"^https?://[^\s]+$", re.I)
NO_URL_KINDS = ("waterfall", "funnel", "radar", "pareto", "pyramid", "slope", "violin", "ridge", "splom", "mosaic")         # 累計を先に計算する図は、URL のデータのままでは描けない
AGG_KINDS = ("bar", "line", "area", "combo", "pie", "polar", "heatmap")      # 集計（合計・平均など）できる図
AGG_OPS = {"sum": "合計", "mean": "平均", "median": "中央値", "min": "最小", "max": "最大", "count": "件数"}
# 日付のまとめ方: (ラベルの式, 並べ替え用の数の式)。日付は UTC で数える（日付だけの文字は UTC として読まれ、地域によって日がずれないように）
TIME_UNITS = {
    "year": ("utcFormat(datum.%(s)s, '%%Y') + '年'", "utcyear(datum.%(s)s)"),
    "yearmonth": ("utcFormat(datum.%(s)s, '%%Y/%%m')", "utcyear(datum.%(s)s) * 100 + utcmonth(datum.%(s)s)"),
    "month": ("(utcmonth(datum.%(s)s) + 1) + '月'", "utcmonth(datum.%(s)s)"),
    "day": ("['日', '月', '火', '水', '木', '金', '土'][utcday(datum.%(s)s)] + '曜'", "utcday(datum.%(s)s)"),
    "hours": ("utchours(datum.%(s)s) + '時'", "utchours(datum.%(s)s)"),
}
TIME_UNIT_NAMES = {"year": "年", "yearmonth": "年月", "month": "月", "day": "曜日", "hours": "時"}


def _sort_by(spec, key):
    """まとめた日付（「1月」など）の軸を、文字の順ではなく、数の順（1 月、2 月…）に並べる。"""
    if isinstance(spec, dict):
        enc = spec.get("encoding")
        if isinstance(enc, dict):
            for ch in ("x", "y"):
                e = enc.get(ch)
                if isinstance(e, dict) and e.get("field") == key:
                    e["type"] = "ordinal"
                    e["sort"] = {"field": key + "_k", "op": "min"}
        for v in spec.values():
            _sort_by(v, key)
    elif isinstance(spec, list):
        for v in spec:
            _sort_by(v, key)


def url_format(url):
    """URL の末尾（? の前）が .json なら json、それ以外は csv として読む。"""
    return "json" if re.search(r"\.json$", str(url).split("?")[0].split("#")[0], re.I) else "csv"


def json_to_csv(text):
    """外部の JSON（レコードの配列、または、配列を 1 つ持つオブジェクト）を、列の確認用の CSV 文字にする。入れ子の値は読み飛ばす。"""
    data = json.loads(text)
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        if len(lists) != 1:
            raise ValueError("レコードの配列（[{...}, {...}]）の形の JSON だけに対応しています")
        data = lists[0]
    if not isinstance(data, list) or not data or not all(isinstance(r, dict) for r in data[:50]):
        raise ValueError("レコードの配列（[{...}, {...}]）の形の JSON だけに対応しています")
    cols = []
    for r in data[:300]:
        for k, v in r.items():
            if k not in cols and not isinstance(v, (dict, list)):
                cols.append(k)
    out = io.StringIO()
    w = csv.writer(out, lineterminator=chr(10))
    w.writerow(cols)
    for r in data:
        w.writerow(["" if r.get(c) is None else r.get(c) for c in cols])
    return out.getvalue()


def _bin_count(opts):
    try:
        return max(0, min(int(opts.get("bin") or 0), 100))
    except (TypeError, ValueError):
        return 0


def build_url(kind, url, cols, coltypes, opts=None, groups=None):
    """外部の CSV（URL）を、data の url にそのまま書く仕様を作る。表に取り込まない（Markdown に貼っても、同じ URL から読む）。
    cols: 役割の順の列名（使わない役割は空）。coltypes: 各列の種類。opts の agg（集計）・timeunit（日付のまとめ方）で、
    生データを、月ごとの平均などに集計して描ける。groups: 複合で、系列（色分けの列）に出てくる値の一覧。"""
    opts = dict(opts or {})
    if kind not in KINDS:
        return _fail("知らない種類です: %s" % kind)
    if kind in NO_URL_KINDS:
        return _fail("この図は、URL のデータには対応していません（表に取り込んでください）")
    if not URL_RE.match(str(url or "").strip()):
        return _fail("http:// か https:// で始まる URL を指定してください")
    url = url.strip()
    roles = KINDS[kind]["roles"]
    cols = [c or "" for c in (cols or [])]
    ctype = {c: t for c, t in zip(cols, coltypes or []) if c}
    q = lambda c: "datum[%s]" % json.dumps(c, ensure_ascii=False)
    ok_num = lambda f: "isValid(datum[%s]) && isFinite(datum[%s])" % (json.dumps(f), json.dumps(f))
    agg = opts.get("agg") if kind in AGG_KINDS and opts.get("agg") in AGG_OPS else None
    tu = opts.get("timeunit") if kind in AGG_KINDS and opts.get("timeunit") in TIME_UNITS else None
    nbin = _bin_count(opts) if kind == "bar" else 0
    nbin_color = _bin_count(opts) if kind == "scatter" else 0
    fmt = url_format(url)
    warns, transform, titles, types, used, targets = [], [], {}, {}, [], []
    parse = {c: ("number" if t == "quantitative" else "date") for c, t in ctype.items() if t in ("quantitative", "temporal")}
    for key, label, req, vt in roles:
        titles[key] = label
    for i, (key, label, req, vt) in enumerate(roles):
        col = cols[i] if i < len(cols) else ""
        if not col:
            if req and not (agg == "count" and key == "v"):
                return _fail("「%s」の列を選んでください" % label)
            continue
        used.append(key)
        titles[key] = col
        typ = {"num": "quantitative", "cat": "nominal"}.get(vt) or ctype.get(col, "nominal")
        if nbin and key == "c" and ctype.get(col) == "quantitative":
            typ = "quantitative"
        types[key] = typ
        if typ == "quantitative":
            transform.append({"calculate": "isValid(%s) ? toNumber(%s) : null" % (q(col), q(col)), "as": key})
            if req:
                transform.append({"filter": ok_num(key)})
        elif tu and key != "v" and ctype.get(col) == "temporal":       # 日付を「月」などにまとめる（並べ替え用の数も作る）
            targets.append(key)
            transform.append({"calculate": q(col), "as": key + "0"})
            transform.append({"calculate": TIME_UNITS[tu][0] % {"s": key + "0"}, "as": key})
            transform.append({"calculate": TIME_UNITS[tu][1] % {"s": key + "0"}, "as": key + "_k"})
            types[key] = "nominal"
            titles[key] = "%s（%s）" % (col, TIME_UNIT_NAMES[tu])
        else:
            transform.append({"calculate": q(col), "as": key})
    if nbin and types.get("c") == "quantitative":        # 横軸の数値を階級に分けて、数える（集計は、図の側でする）
        transform = [t for t in transform if "aggregate" not in t]
        y = {"aggregate": "count", "type": "quantitative", "title": "件数"}
        if agg and agg != "count" and "v" in used:
            y = {"aggregate": agg, "field": "v", "type": "quantitative", "title": "%s の%s" % (titles.get("v", "値"), AGG_OPS[agg])}
        enc = {"x": {"field": "c", "type": "quantitative", "bin": {"maxbins": nbin}, "title": titles["c"]}, "y": y}
        if "s" in used:
            enc["color"] = {"field": "s", "type": "nominal", "title": titles.get("s", "系列")}
        spec = {"mark": {"type": "bar", "tooltip": True}, "encoding": enc, "data": {"url": url, "format": {"type": fmt, **({"parse": parse} if parse else {})}}, "transform": transform}
        return {"spec": _finish(kind, spec, opts), "warnings": warns, "error": ""}
    if tu and not targets:
        warns.append("日付のまとめ方は、日付の列にだけ使えます（日付の列が選ばれていません）")
    if agg and "v" in [k for k, *_r in roles]:
        keys = [k for k in used if k != "v"]
        if agg == "count":
            transform.append({"aggregate": [{"op": "count", "as": "v"}], "groupby": keys + [k + "_k" for k in targets]})
            titles["v"] = "件数"
        else:
            transform.append({"aggregate": [{"op": agg, "field": "v", "as": "v"}], "groupby": keys + [k + "_k" for k in targets]})
            titles["v"] = "%s の%s" % (titles.get("v", "値"), AGG_OPS[agg])
        types["v"] = "quantitative"
        if "v" not in used:
            used.append("v")
    elif agg:
        warns.append("この図では、集計は使えません")
    for key, *_r in roles:
        types.setdefault(key, "nominal")
    if kind == "combo":              # 系列ごとに棒か線かを選ぶため、系列の名前（色分けの列の値）を渡す
        if "s" in used:
            names = [str(g) for g in (groups or [])][:12]
            if not names:
                return _fail("複合では、色分け（系列）の列の値を読み取れませんでした")
        else:
            names = [titles["v"]]
            transform.append({"calculate": json.dumps(titles["v"], ensure_ascii=False), "as": "s"})
            used.append("s")
        opts["_series"] = [(i + 1, n) for i, n in enumerate(names)]
    try:
        spec = _BUILDERS[kind]([], types, titles, used, opts, None)
    except Exception as e:
        return _fail("図を作れませんでした: %s" % e)
    for key in targets:
        _sort_by(spec, key)
    if kind == "scatter" and nbin_color and types.get("s") == "quantitative" and "color" in spec.get("encoding", {}):
        spec["encoding"]["color"]["bin"] = {"maxbins": nbin_color}          # 色の数値を階級に分ける
    spec["data"] = {"url": url, "format": {"type": fmt, **({"parse": parse} if parse else {})}}
    spec["transform"] = transform + spec.get("transform", [])
    return {"spec": _finish(kind, spec, opts), "warnings": warns, "error": ""}


REF_KINDS = ("bar", "line", "area", "scatter", "combo")


def _apply_ref(kind, spec, opts):
    """基準線（目標線）: 値を 1 つ指定すると、点線を引く。向きが横の棒は縦線。二軸の複合には付けない。"""
    raw = opts.get("refline")
    v = parse_number(raw) if raw not in (None, "") else None
    if v is None or kind not in REF_KINDS or (kind == "combo" and spec.get("resolve")):
        return spec
    horiz = kind == "bar" and _opt(opts, "bar", "orient") == "h"
    ch = "x" if horiz else "y"
    if "layer" not in spec:
        spec["layer"] = [{k: spec.pop(k) for k in ("mark", "encoding", "transform") if k in spec}]
    color = "#d62728"
    spec["layer"].append({"mark": {"type": "rule", "strokeDash": [6, 4], "color": color, "strokeWidth": 1.5},
                          "encoding": {ch: {"datum": v, "type": "quantitative"}}})
    label = str(opts.get("reflabel") or "").strip()
    if label:
        if horiz:
            enc = {"x": {"datum": v, "type": "quantitative"}, "y": {"value": 0}}
            mark = {"type": "text", "align": "left", "baseline": "top", "dx": 4, "color": color}
        else:
            enc = {"y": {"datum": v, "type": "quantitative"}, "x": {"value": spec["width"]}}
            mark = {"type": "text", "align": "right", "baseline": "bottom", "dy": -4, "color": color}
        enc["text"] = {"value": label}
        spec["layer"].append({"mark": mark, "encoding": enc})
    return spec


ASPECT_KINDS = ("pie", "polar", "radar", "slope")        # 円形などの図: 幅いっぱいにするときは、縦横比を保つ（描く側が、幅から高さを決める）
PANEL_KINDS = ("violin", "ridge", "splom")             # 小分割・格子の図: 幅いっぱいにするときは、1 枚の幅を描く側が決める（usermeta.fluidPanels）
NO_FLUID_KINDS = ()        # 円形の図・小分割や格子の図は、横幅を可変にできない（広げても大きくならない／はみ出す）
RANGE_KINDS = ("scatter", "bar", "line", "area", "combo")


def _apply_range(kind, spec, opts):
    """軸の範囲（最小・最大）を決める。設定した側だけ固定し、範囲の外へ出る線・棒は切る。
    散布図は xmin/xmax と ymin/ymax。そのほかは、値の軸（横向きの棒は横軸）を ymin/ymax で。"""
    if kind not in RANGE_KINDS or (kind == "combo" and spec.get("resolve")):
        return spec
    horiz = kind == "bar" and _opt(opts, "bar", "orient") == "h"
    chans = {"x": ("xmin", "xmax"), "y": ("ymin", "ymax")} if kind == "scatter" else {("x" if horiz else "y"): ("ymin", "ymax")}
    num = lambda k: parse_number(opts.get(k)) if opts.get(k) not in (None, "") else None
    touched = False

    def walk(node):
        nonlocal touched
        if not isinstance(node, dict):
            return
        enc = node.get("encoding")
        if isinstance(enc, dict):
            for ch, (kmin, kmax) in chans.items():
                e = enc.get(ch)
                lo, hi = num(kmin), num(kmax)
                if isinstance(e, dict) and e.get("type") == "quantitative" and ("field" in e or "datum" in e) and (lo is not None or hi is not None):
                    sc = dict(e.get("scale") or {})
                    if lo is not None:
                        sc["domainMin"] = lo
                    if hi is not None:
                        sc["domainMax"] = hi
                    sc["nice"] = False
                    e["scale"] = sc
                    touched = True
                    m = node.get("mark")
                    if isinstance(m, str):
                        node["mark"] = m = {"type": m}
                    if isinstance(m, dict):
                        m["clip"] = True
        for sub in node.get("layer", []):
            walk(sub)
    walk(spec)
    return spec


def _apply_control(kind, spec, opts):
    """管理図の線: 折れ線に、平均（実線）と ±3σ（点線）を引き、外れた点を赤にする。"""
    c = opts.get("_control")
    if kind != "line" or not c:
        return spec
    m, ucl, lcl = c
    if "layer" not in spec:
        spec["layer"] = [{k: spec.pop(k) for k in ("mark", "encoding", "transform") if k in spec}]
    enc0 = spec["layer"][0]["encoding"]
    xy = {"x": enc0["x"], "y": {k: v for k, v in enc0["y"].items() if k in ("field", "type")}}
    fmt = lambda v: _num_text(round(v, 2))
    for name, v, dash, color in (("CL", m, None, "#6c7a89"), ("UCL", ucl, [6, 4], "#d62728"), ("LCL", lcl, [6, 4], "#d62728")):
        rule = {"type": "rule", "color": color, "strokeWidth": 1.5}
        if dash:
            rule["strokeDash"] = dash
        spec["layer"].append({"mark": rule, "encoding": {"y": {"datum": v, "type": "quantitative"}}})
        spec["layer"].append({"mark": {"type": "text", "align": "right", "baseline": "bottom", "dy": -3, "color": color, "fontSize": 11},
                              "encoding": {"y": {"datum": v, "type": "quantitative"}, "x": {"value": spec["width"]}, "text": {"value": "%s %s" % (name, fmt(v))}}})
    spec["layer"].append({"mark": {"type": "point", "filled": True, "size": 90, "color": "#d62728", "opacity": 1},
                          "transform": [{"filter": "datum.v > %r || datum.v < %r" % (ucl, lcl)}], "encoding": xy})
    return spec


def _size(v, default):
    """図の幅・高さ（画素）。100〜4000 の数だけ受け付け、それ以外は既定。"""
    try:
        n = int(v)
    except (TypeError, ValueError):
        return default
    return n if 100 <= n <= 4000 else default


def _fail(msg):
    return {"spec": None, "warnings": [], "error": msg}


def _color(field, typ, title, scheme, legend=True):
    c = {"field": field, "type": typ, "title": title}
    if scheme:
        c["scale"] = {"scheme": scheme}
    if not legend:
        c["legend"] = None
    return c


def _axis_type(types, key):
    return types.get(key, "nominal")


def _x_enc(field, typ, title, sort=None):
    e = {"field": field, "type": typ, "title": title}
    if typ == "nominal":
        e["axis"] = {"labelAngle": 0, "labelLimit": 160}
        if sort:
            e["sort"] = sort
    return e


def _top_n(data, n):
    """項目ごとの合計が大きい順に、上位 n 件の項目だけ残す（並びは、元の順）。"""
    tot = {}
    for d in data:
        tot[d["c"]] = tot.get(d["c"], 0) + d.get("v", 0)
    keep = set(sorted(tot, key=lambda k: -tot[k])[:n])
    return [d for d in data if d["c"] in keep]


def _bar(data, types, titles, used, opts, scheme):
    top = parse_number(opts.get("top")) if opts.get("top") not in (None, "") else None
    if top and top >= 1:
        data[:] = _top_n(data, int(top))
    horiz = _opt(opts, "bar", "orient") == "h"
    stack = _opt(opts, "bar", "stack")
    sort = {"none": None, "desc": "-y" if not horiz else "-x", "asc": "y" if not horiz else "x"}.get(_opt(opts, "bar", "sort"))
    cat = _x_enc("c", "nominal", titles["c"], sort)
    val = {"field": "v", "type": "quantitative", "title": titles["v"]}
    enc = {"x": cat, "y": val} if not horiz else {"y": {**cat, "axis": {"labelLimit": 160}}, "x": val}
    has_s = "s" in used
    if has_s:
        enc["color"] = _color("s", "nominal", titles["s"], scheme)
        if stack == "group":
            enc["xOffset" if not horiz else "yOffset"] = {"field": "s"}
            val["stack"] = None
        elif stack == "normalize":
            val["stack"] = "normalize"
            val["axis"] = {"format": "%"}
    elif scheme:
        enc["color"] = _color("c", "nominal", titles["c"], scheme, legend=False)
    layer = [{"mark": {"type": "bar", "tooltip": True}, "encoding": enc}]
    if _opt(opts, "bar", "shape") == "lollipop":          # 棒の代わりに、線と点（積み上げは、できないので、系列は横に並べる）
        enc = {k: v for k, v in enc.items()}
        vkey = "y" if not horiz else "x"
        enc[vkey] = {**val, "stack": None}
        if has_s and stack != "group":
            enc["xOffset" if not horiz else "yOffset"] = {"field": "s"}
        stem = {**{k: v for k, v in enc.items() if k != "color"}, ("y2" if not horiz else "x2"): {"datum": 0}}
        if has_s:
            stem["color"] = enc["color"]
        layer = [{"mark": {"type": "rule", "strokeWidth": 2, "tooltip": True}, "encoding": stem},
                 {"mark": {"type": "point", "filled": True, "size": 90, "opacity": 1, "tooltip": True}, "encoding": enc}]
        stack = "group"
    if _opt(opts, "bar", "labels"):
        t_enc = {k: v for k, v in enc.items() if k in ("x", "y", "xOffset", "yOffset")}
        t_enc["text"] = {"field": "v", "type": "quantitative"}
        stacked = has_s and stack in ("zero", "normalize")
        if stacked:              # 積み上げは、棒の中央に、白い字で
            t_enc["color"] = {"value": "white"}
            layer.append({"mark": {"type": "text", "baseline": "middle", "fontSize": 11}, "encoding": t_enc})
        else:                    # それ以外は、棒の先に
            layer.append({"mark": {"type": "text", "dy": 0 if horiz else -6, "dx": 14 if horiz else 0, "fontSize": 11}, "encoding": t_enc})
    return {"layer": layer}


def _line(data, types, titles, used, opts, scheme, area=False):
    kind = "area" if area else "line"
    xt = types["x"]
    x = {"field": "x", "type": xt if xt != "nominal" else "ordinal", "title": titles["x"]}
    if x["type"] == "ordinal":
        x["axis"] = {"labelAngle": 0, "labelLimit": 160}
        x["sort"] = None                  # 入力の並びのまま（アルファベット順に並べ替えない）
    y = {"field": "v", "type": "quantitative", "title": titles["v"]}
    enc = {"x": x, "y": y}
    if "s" in used:
        enc["color"] = _color("s", "nominal", titles["s"], scheme)
    mark = {"type": kind, "tooltip": True}
    transform = []
    if _opt(opts, kind, "cumulative"):                       # 累積（系列ごとに、上から順に足していく）
        y["title"] = "累積 " + titles["v"]
        if data:
            run = {}
            for d in data:
                k = d.get("s")
                run[k] = run.get(k, 0) + d["v"]
                d["v"] = round(run[k], 10)
        else:                                                 # URL のデータは、x の順に足す
            transform.append({"window": [{"op": "sum", "field": "v", "as": "v"}], "sort": [{"field": "x"}], "groupby": ["s"] if "s" in used else [],
                              "frame": [None, 0]})
    if not area and data and _opt(opts, "line", "control") and not _opt(opts, "line", "cumulative"):
        vs = [d["v"] for d in data]
        m = sum(vs) / len(vs)
        sd = (sum((v - m) ** 2 for v in vs) / (len(vs) - 1)) ** 0.5 if len(vs) > 1 else 0
        opts["_control"] = (m, m + 3 * sd, m - 3 * sd)
    if area:
        stack = _opt(opts, "area", "stack")
        if stack == "center":                                 # ストリームグラフ（中央を基準に、上下へ積む）
            y["stack"] = "center"
            y["axis"] = None
            mark["line"] = False
        elif stack == "normalize":
            y["stack"] = "normalize"
            y["axis"] = {"format": "%"}
        elif stack == "none":
            y["stack"] = None
            mark["opacity"] = 0.5
        if stack != "center":
            mark["line"] = True
    else:
        if _opt(opts, "line", "points"):
            mark["point"] = True
        if _opt(opts, "line", "step"):
            mark["interpolate"] = "step-after"
        elif _opt(opts, "line", "smooth"):
            mark["interpolate"] = "monotone"
        if _opt(opts, "line", "labels"):
            return {"layer": [{"mark": mark, "encoding": enc},
                              {"mark": {"type": "text", "dy": -9, "fontSize": 11}, "encoding": {**enc, "text": {"field": "v", "type": "quantitative"}}}]}
    if transform:
        return {"mark": mark, "encoding": enc, "transform": transform}
    return {"mark": mark, "encoding": enc}


def _area(data, types, titles, used, opts, scheme):
    return _line(data, types, titles, used, opts, scheme, area=True)


def _scatter(data, types, titles, used, opts, scheme):
    nb = _bin_count({"bin": opts.get("bin2d")})
    if nb >= 2:                    # 点を、四角いマスに分けて、数える（点が重なって見えないときに）
        return {"mark": {"type": "rect", "tooltip": True},
                "encoding": {"x": {"field": "x", "type": "quantitative", "bin": {"maxbins": nb}, "title": titles["x"]},
                             "y": {"field": "y", "type": "quantitative", "bin": {"maxbins": nb}, "title": titles["y"]},
                             "color": {"aggregate": "count", "type": "quantitative", "title": "件数", "scale": {"scheme": scheme or "blues"}}}}
    enc = {"x": {"field": "x", "type": "quantitative", "title": titles["x"], "scale": {"zero": False}},
           "y": {"field": "y", "type": "quantitative", "title": titles["y"], "scale": {"zero": False}}}
    if "s" in used:
        st = column_type([str(d.get("s", "")) for d in data if "s" in d])
        enc["color"] = _color("s", "quantitative" if st == "quantitative" else "nominal", titles["s"], scheme)
    if "z" in used:
        enc["size"] = {"field": "z", "type": "quantitative", "title": titles["z"]}
    if "n" in used:
        enc["tooltip"] = [{"field": k, "type": "quantitative" if k in "xyz" else "nominal", "title": titles[k]} for k in ("n", "x", "y", "s", "z") if k in used]
    points = {"mark": {"type": "point", "filled": True, "tooltip": "n" not in used, "opacity": 0.75}, "encoding": enc}
    trend = _opt(opts, "scatter", "trend")
    if trend not in ("linear", "loess", "poly"):
        return points
    if trend == "loess":          # なめらかな曲線は、regression の方式ではなく、別の変換（loess）
        reg = {"loess": "y", "on": "x"}
    else:
        reg = {"regression": "y", "on": "x", "method": trend}
        if trend == "poly":
            reg["order"] = 2
    if "s" in used and enc["color"]["type"] == "nominal":
        reg["groupby"] = ["s"]
    line_enc = {"x": enc["x"], "y": enc["y"]}
    if "color" in enc and enc["color"]["type"] == "nominal":
        line_enc["color"] = {**enc["color"], "legend": None}
    return {"layer": [points, {"transform": [reg], "mark": {"type": "line", "size": 2}, "encoding": line_enc}]}


def _pie(data, types, titles, used, opts, scheme):
    enc = {"theta": {"field": "v", "type": "quantitative", "stack": True},
           "color": _color("c", "nominal", titles["c"], scheme)}
    mark = {"type": "arc", "tooltip": True}
    if _opt(opts, "pie", "donut"):
        mark["innerRadius"] = 60
    layers = [{"mark": mark, "encoding": enc}]
    if _opt(opts, "pie", "labels"):
        layers.append({"mark": {"type": "text", "radius": 110 if not mark.get("innerRadius") else 130, "fontSize": 12},
                       "encoding": {"theta": {"field": "v", "type": "quantitative", "stack": True}, "text": {"field": "c", "type": "nominal"}}})
    return {"layer": layers, "view": {"stroke": None}}


def _histogram(data, types, titles, used, opts, scheme):
    bins = max(2, min(int(_opt(opts, "histogram", "bins") or 10), 100))
    return {"mark": {"type": "bar", "tooltip": True},
            "encoding": {"x": {"field": "v", "type": "quantitative", "bin": {"maxbins": bins}, "title": titles["v"]},
                         "y": {"aggregate": "count", "title": "件数"}}}


def _boxplot(data, types, titles, used, opts, scheme):
    enc = {"y": {"field": "v", "type": "quantitative", "title": titles["v"], "scale": {"zero": False}}}
    if "c" in used:
        enc["x"] = {"field": "c", "type": "nominal", "title": titles["c"], "axis": {"labelAngle": 0}}
        if scheme:
            enc["color"] = _color("c", "nominal", titles["c"], scheme, legend=False)
    box = {"mark": {"type": "boxplot", "extent": 1.5, "tooltip": True}, "encoding": enc}
    if not _opt(opts, "boxplot", "points"):
        return box
    pts_enc = {"y": enc["y"], "color": {"value": "#555"}}
    if "x" in enc:
        pts_enc["x"] = {k: v for k, v in enc["x"].items() if k != "title"}
        pts_enc["xOffset"] = {"field": "jitter", "type": "quantitative", "scale": {"domain": [-1, 1]}}
    else:
        pts_enc["x"] = {"field": "jitter", "type": "quantitative", "scale": {"domain": [-1, 1]}, "axis": None}
    pts = {"transform": [{"calculate": "random()*2-1", "as": "jitter"}],
           "mark": {"type": "circle", "size": 18, "opacity": 0.5}, "encoding": pts_enc}
    return {"layer": [{**box, "encoding": {k: v for k, v in enc.items()}}, pts]}


def _heatmap(data, types, titles, used, opts, scheme):
    enc = {"x": {"field": "x", "type": "nominal", "title": None if opts.get("_matrix") else titles["x"], "axis": {"labelAngle": 0}, "sort": None},
           "y": {"field": "y", "type": "nominal", "title": titles["y"], "sort": None},
           "color": {"field": "v", "type": "quantitative", "title": titles["v"], "scale": {"scheme": scheme or "blues"}}}
    layers = [{"mark": {"type": "rect", "tooltip": True}, "encoding": enc}]
    if _opt(opts, "heatmap", "labels"):
        layers.append({"mark": {"type": "text", "fontSize": 11}, "encoding": {"x": enc["x"], "y": enc["y"], "text": {"field": "v", "type": "quantitative"},
                                                                              "color": {"condition": {"test": "datum.v > 0", "value": "black"}, "value": "black"}}})
    return {"layer": layers}


UP, DOWN = "#e0463d", "#2f7fc1"          # ローソク足: 上昇は赤、下降は青（日本の慣例）
GAIN, LOSS, TOTAL = "#2e9e5b", "#d9534f", "#6c7a89"


def _candle(data, types, titles, used, opts, scheme):
    xt = types["d"]
    x = {"field": "d", "type": "temporal" if xt == "temporal" else "ordinal", "title": titles["d"]}
    if x["type"] == "ordinal":
        x["axis"] = {"labelAngle": 0}
        x["sort"] = None
    color = {"condition": {"test": "datum.c >= datum.o", "value": UP}, "value": DOWN}
    tip = [{"field": k, "type": "temporal" if k == "d" and xt == "temporal" else ("ordinal" if k == "d" else "quantitative"), "title": titles[k]} for k in ("d", "o", "h", "l", "c")]
    width = _size(opts.get("width"), DEFAULT_WIDTH)
    size = max(2, min(20, int(width * 0.6 / max(1, len(data) or 60))))
    y = lambda f, title=None: {"field": f, "type": "quantitative", "scale": {"zero": False}, **({"title": title} if title else {})}
    return {"layer": [
        {"mark": {"type": "rule"}, "encoding": {"x": x, "y": y("l", "価格"), "y2": {"field": "h"}, "color": color, "tooltip": tip}},
        {"mark": {"type": "bar", "size": size}, "encoding": {"x": x, "y": y("o", "価格"), "y2": {"field": "c"}, "color": color, "tooltip": tip}}]}


def _waterfall(data, types, titles, used, opts, scheme):
    out, running = [], 0
    for d in data:
        if "t" in d:                       # 「合計」の印がある行は、0 からの棒。増減が空ならそこまでの累計、あればその値（期首など）
            start, end, kind = 0, d.get("v", running), "合計"
            running = end
        elif "v" not in d:                 # 増減が空の行（合計の印も無い）は、描かない
            continue
        else:
            start, end = running, running + d["v"]
            running = end
            kind = "増加" if d["v"] >= 0 else "減少"
        label = ("%+g" % d["v"]) if kind != "合計" else ("%g" % end)
        out.append({"c": d["c"], "start": start, "end": end, "top": max(start, end), "t": kind, "label": label})
    x = {"field": "c", "type": "ordinal", "title": titles["c"], "sort": None, "axis": {"labelAngle": 0, "labelLimit": 160}}
    y = {"field": "start", "type": "quantitative", "title": titles["v"]}
    color = {"field": "t", "type": "nominal", "title": "種類", "scale": {"domain": ["増加", "減少", "合計"], "range": [GAIN, LOSS, TOTAL]}}
    layers = [{"mark": {"type": "bar", "tooltip": True}, "encoding": {"x": x, "y": y, "y2": {"field": "end"}, "color": color}}]
    if _opt(opts, "waterfall", "labels"):
        layers.append({"mark": {"type": "text", "dy": -6, "fontSize": 11}, "encoding": {"x": x, "y": {"field": "top", "type": "quantitative"}, "text": {"field": "label", "type": "nominal"}}})
    return {"data": {"values": out}, "layer": layers}


def _errorbar(data, types, titles, used, opts, scheme):
    x = _x_enc("c", "nominal", titles["c"])
    y = {"field": "v", "type": "quantitative", "title": titles["v"]}
    mark = {"type": "point", "filled": True, "size": 90, "tooltip": True} if _opt(opts, "errorbar", "mark") == "point" else {"type": "bar", "tooltip": True}
    layers = [{"mark": mark, "encoding": {"x": x, "y": y}}]
    if "e" in used:
        rng = [{"calculate": "datum.v - datum.e", "as": "lo"}, {"calculate": "datum.v + datum.e", "as": "hi"}]
        ylo, yhi = {"field": "lo", "type": "quantitative"}, {"field": "hi", "type": "quantitative"}
        layers.append({"transform": rng, "mark": {"type": "rule", "strokeWidth": 2}, "encoding": {"x": x, "y": ylo, "y2": {"field": "hi"}}})
        layers.append({"transform": rng, "mark": {"type": "tick", "size": 14, "thickness": 2}, "encoding": {"x": x, "y": ylo}})
        layers.append({"transform": rng, "mark": {"type": "tick", "size": 14, "thickness": 2}, "encoding": {"x": x, "y": yhi}})
    return {"layer": layers}


def _dumbbell(data, types, titles, used, opts, scheme):
    a, b = titles["a"], titles["b"]
    ycat = {"field": "c", "type": "nominal", "title": titles["c"], "sort": None}
    col = {"scale": {"domain": [a, b], "range": ["#9aa5b1", "#1f6feb"]}, "title": "時点", "type": "nominal"}
    xa = {"field": "a", "type": "quantitative", "title": "値", "scale": {"zero": False}}
    return {"layer": [
        {"mark": {"type": "rule", "color": "#c5ccd3", "strokeWidth": 3}, "encoding": {"y": ycat, "x": xa, "x2": {"field": "b"}}},
        {"mark": {"type": "point", "filled": True, "size": 110, "opacity": 1, "tooltip": True}, "encoding": {"y": ycat, "x": xa, "color": {**col, "datum": a}}},
        {"mark": {"type": "point", "filled": True, "size": 110, "opacity": 1, "tooltip": True}, "encoding": {"y": ycat, "x": {**xa, "field": "b"}, "color": {**col, "datum": b}}}]}


def _polar(data, types, titles, used, opts, scheme):
    return {"transform": [{"calculate": "1", "as": "k"}],
            "mark": {"type": "arc", "tooltip": True, "stroke": "#fff", "innerRadius": 15},
            "encoding": {"theta": {"field": "k", "type": "quantitative", "stack": True},
                         "radius": {"field": "v", "type": "quantitative", "scale": {"type": "sqrt", "zero": True, "rangeMin": 20}, "title": titles["v"]},
                         "color": _color("c", "nominal", titles["c"], scheme)},
            "view": {"stroke": None}}


def _combo(data, types, titles, used, opts, scheme):
    """棒と折れ線の重ね合わせ。系列ごとに棒か線かを選ぶ。線を右の軸（別の目盛り）にもできる。"""
    series = opts.get("_series") or []
    marks = opts.get("marks") if isinstance(opts.get("marks"), list) else []
    pick = lambda j, i: marks[j - 1] if 0 < j <= len(marks) and marks[j - 1] in ("bar", "line") else ("bar" if i == 0 else "line")
    kind_of = {name: pick(j, i) for i, (j, name) in enumerate(series)}
    names = [n for _j, n in series]
    bars = [n for n in names if kind_of[n] == "bar"]
    lines = [n for n in names if kind_of[n] == "line"]
    xt = types["x"]
    x = {"field": "x", "type": "temporal" if xt == "temporal" else "ordinal", "title": titles["x"]}
    if x["type"] == "ordinal":
        x["axis"] = {"labelAngle": 0, "labelLimit": 160}
        x["sort"] = None
    color = {"field": "s", "type": "nominal", "title": titles["s"], "scale": {"domain": names}}
    dual = bool(_opt(opts, "combo", "dual")) and bars and lines
    layers = []
    if bars:
        yb = {"field": "v", "type": "quantitative", "title": ", ".join(bars) if dual else titles["v"]}
        enc = {"x": x, "y": yb, "color": color}
        if len(bars) > 1:
            if _opt(opts, "combo", "stack") == "group":
                enc["xOffset"] = {"field": "s"}
                yb["stack"] = None
        layers.append({"transform": [{"filter": {"field": "s", "oneOf": bars}}], "mark": {"type": "bar", "tooltip": True}, "encoding": enc})
    if lines:
        yl = {"field": "v", "type": "quantitative", "title": ", ".join(lines) if dual else titles["v"]}
        if dual:
            yl["axis"] = {"orient": "right"}
        elif bars:
            yl["scale"] = {"zero": True}
        layers.append({"transform": [{"filter": {"field": "s", "oneOf": lines}}], "mark": {"type": "line", "point": True, "tooltip": True},
                       "encoding": {"x": x, "y": yl, "color": color}})
    spec = {"layer": layers}
    if dual:
        spec["resolve"] = {"scale": {"y": "independent"}}
    return spec


def _num_text(v):
    return ("{:,}".format(int(v)) if float(v).is_integer() else "{:,.2f}".format(v).rstrip("0").rstrip("."))


def _funnel(data, types, titles, used, opts, scheme):
    first = data[0]["v"] or 1
    vals = []
    for i, d in enumerate(data):
        vals.append({"c": d["c"], "v": d["v"], "lo": -d["v"] / 2, "hi": d["v"] / 2, "i": i, "zero": 0,
                     "label": "%s（%s%%）" % (_num_text(d["v"]), _num_text(round(d["v"] / first * 100, 1)))})
    y = {"field": "c", "type": "ordinal", "title": None, "sort": {"field": "i", "op": "min"}, "axis": {"labelLimit": 160}}
    top = max(d["v"] for d in data) or 1
    bars = {"mark": {"type": "bar", "tooltip": True}, "encoding": {"y": y, "x": {"field": "lo", "type": "quantitative", "axis": None, "scale": {"domain": [-top / 2, top * 0.9]}}, "x2": {"field": "hi"},
                                                                    "color": _color("c", "nominal", titles["c"], scheme, legend=False)}}
    text = {"mark": {"type": "text", "fontSize": 12, "align": "left", "dx": 6, "color": "#333"},
            "encoding": {"y": y, "x": {"field": "hi", "type": "quantitative"}, "text": {"field": "label", "type": "nominal"}}}
    return {"data": {"values": vals}, "layer": [bars, text]}


def _gantt(data, types, titles, used, opts, scheme):
    xt = "temporal" if types.get("a") == "temporal" else "quantitative"
    if xt == "temporal" and types.get("b") != "temporal":
        raise ValueError("開始が日付なら、終了にも日付を入れてください")
    x = {"field": "a", "type": xt, "title": None}
    enc = {"y": {"field": "c", "type": "nominal", "title": None, "sort": None, "axis": {"labelLimit": 200}},
           "x": x, "x2": {"field": "b"},
           "tooltip": [{"field": "c", "type": "nominal", "title": titles["c"]}, {"field": "a", "type": xt, "title": titles["a"]}, {"field": "b", "type": xt, "title": titles["b"]}]}
    if "s" in used:
        enc["color"] = _color("s", "nominal", titles["s"], scheme)
    return {"mark": {"type": "bar", "cornerRadius": 3, "height": {"band": 0.6}}, "encoding": enc}


def _parallel(data, types, titles, used, opts, scheme):
    series = [n for _j, n in (opts.get("_series") or [])]
    xs = {"field": "s", "type": "ordinal", "title": None, "sort": series or None, "axis": {"labelAngle": 0, "labelLimit": 120, "orient": "top"}}
    names = []
    for d in data:
        if d["c"] not in names:
            names.append(d["c"])
    colored = len(names) <= 12
    line_enc = {"x": xs, "y": {"field": "n", "type": "quantitative", "axis": None}, "detail": {"field": "c", "type": "nominal"},
                "tooltip": [{"field": "c", "type": "nominal", "title": titles["c"]}, {"field": "s", "type": "nominal", "title": "軸"}, {"field": "v", "type": "quantitative", "title": titles["v"]}]}
    if colored:
        line_enc["color"] = _color("c", "nominal", titles["c"], scheme)
    lines = {"mark": {"type": "line", "opacity": 0.75, "strokeWidth": 2, "point": True}, "encoding": line_enc}
    rule = {"mark": {"type": "rule", "color": "#888"}, "encoding": {"x": xs}}
    ends = lambda op, y, dy: {"transform": [{"aggregate": [{"op": op, "field": "v", "as": "e"}], "groupby": ["s"]}],
                              "mark": {"type": "text", "fontSize": 10, "color": "#666", "dy": dy},
                              "encoding": {"x": xs, "y": {"datum": y, "type": "quantitative"}, "text": {"field": "e", "type": "quantitative", "format": ",.4~g"}}}
    return {"transform": [{"joinaggregate": [{"op": "min", "field": "v", "as": "mn"}, {"op": "max", "field": "v", "as": "mx"}], "groupby": ["s"]},
                          {"calculate": "datum.mx == datum.mn ? 0.5 : (datum.v - datum.mn) / (datum.mx - datum.mn)", "as": "n"}],
            "layer": [rule, lines, ends("max", 1, -8), ends("min", 0, 10)]}


def _bump(data, types, titles, used, opts, scheme):
    periods = [n for _j, n in (opts.get("_series") or [])]
    x = {"field": "s", "type": "ordinal", "title": None, "sort": periods or None, "axis": {"labelAngle": 0}}
    y = {"field": "r", "type": "quantitative", "title": "順位", "scale": {"reverse": True, "domainMin": 1, "nice": False, "padding": 12}, "axis": {"tickMinStep": 1, "format": "d"}}
    color = _color("c", "nominal", titles["c"], scheme)
    base = {"x": x, "y": y, "color": color}
    return {"transform": [{"window": [{"op": "rank", "as": "r"}], "sort": [{"field": "v", "order": "descending"}], "groupby": ["s"]}],
            "layer": [{"mark": {"type": "line", "strokeWidth": 3, "opacity": 0.85}, "encoding": dict(base, detail={"field": "c", "type": "nominal"})},
                      {"mark": {"type": "circle", "size": 380, "opacity": 1, "tooltip": True}, "encoding": dict(base, tooltip=[{"field": "c", "type": "nominal", "title": titles["c"]}, {"field": "s", "type": "nominal", "title": "期間"}, {"field": "v", "type": "quantitative", "title": titles["v"]}, {"field": "r", "type": "quantitative", "title": "順位"}])},
                      {"mark": {"type": "text", "color": "white", "fontSize": 11, "fontWeight": "bold"}, "encoding": {"x": x, "y": y, "text": {"field": "r", "type": "quantitative"}}}]}


DAY_LABEL = "['日', '月', '火', '水', '木', '金', '土'][utcday(datum.value)]"


def _calendar(data, types, titles, used, opts, scheme):
    if types.get("d") != "temporal":
        raise ValueError("日付の列に、日付（2026-01-31 など）を入れてください")
    agg = _opt(opts, "calendar", "agg")
    agg = agg if agg in ("sum", "mean", "max", "min", "count") else "sum"
    if "v" not in used:
        agg = "count"
    years = sorted({str(d["d"])[:4] for d in data if "d" in d}) if data else []
    split = bool(_opt(opts, "calendar", "yearrows")) and (len(years) > 1 or not data)
    color = {"aggregate": agg, "type": "quantitative", "title": titles["v"] if agg != "count" else "件数", "scale": {"scheme": scheme or "greens"}}
    if agg != "count":
        color["field"] = "v"
    week = "utcweek" if split else "utcyearweek"
    enc = {"x": {"field": "d", "timeUnit": week, "type": "ordinal", "title": None, "axis": {"labelAngle": 0, "format": "%m月", "labelOverlap": True, "grid": False}},
           "y": {"field": "d", "timeUnit": "utcday", "type": "ordinal", "title": None, "axis": {"labelExpr": DAY_LABEL, "grid": False}},
           "color": color, "tooltip": [{"field": "d", "timeUnit": "utcyearmonthdate", "type": "temporal", "title": titles["d"]}] + ([{"field": "v", "aggregate": agg, "type": "quantitative", "title": titles["v"]}] if agg != "count" else [{"aggregate": "count", "type": "quantitative", "title": "件数"}])}
    inner = {"mark": {"type": "rect", "stroke": "white", "strokeWidth": 1}, "encoding": enc}
    if not split:
        return inner
    inner["height"] = 110
    return {"facet": {"row": {"field": "d", "timeUnit": "utcyear", "type": "ordinal", "title": None, "header": {"labelAngle": 0, "labelAlign": "left"}}}, "spec": inner,
            "_panel_height": 110, "resolve": {"scale": {"x": "shared"}}}


def _radar(data, types, titles, used, opts, scheme):
    axes = [n for _j, n in (opts.get("_series") or [])]
    n = len(axes)
    if n < 3:
        raise ValueError("レーダーは、軸（2 列目から）が 3 つ以上必要です")
    top = max(d["v"] for d in data) or 1
    import math
    pos = lambda r, k: (r * math.sin(2 * math.pi * k / n), r * math.cos(2 * math.pi * k / n))
    W, H = _size(opts.get("width"), DEFAULT_WIDTH), _size(opts.get("height"), DEFAULT_HEIGHT)
    R = W / H
    xs = {"type": "quantitative", "axis": None, "scale": {"domain": [-1.45 * R, 1.45 * R]}}
    ys = {"type": "quantitative", "axis": None, "scale": {"domain": [-1.45, 1.45]}}
    grid = []
    for lv in (0.25, 0.5, 0.75, 1.0):
        for k in range(n + 1):
            x, y = pos(lv, k % n)
            grid.append({"g": "%g" % lv, "k": k, "x": x, "y": y})
    spokes = []
    for k in range(n):
        spokes += [{"k": k, "p": 0, "x": 0, "y": 0}, {"k": k, "p": 1, "x": pos(1, k)[0], "y": pos(1, k)[1]}]
    labels = [{"label": axes[k], "x": pos(1.18, k)[0], "y": pos(1.18, k)[1]} for k in range(n)]
    rings = [{"k": k, "g": "%g" % lv, "x": pos(lv, k)[0], "y": pos(lv, k)[1], "t": _num_text(top * lv)} for lv in (0.5, 1.0) for k in [0]]
    pts = []
    order = {name: k for k, name in enumerate(axes)}
    for d in data:
        k = order.get(d["s"])
        if k is None:
            continue
        x, y = pos(d["v"] / top, k)
        pts.append({"c": d["c"], "s": d["s"], "v": d["v"], "k": k, "x": x, "y": y})
    polys = []
    names = []
    for q in pts:
        if q["c"] not in names:
            names.append(q["c"])
    for nm in names:
        mine = sorted([q for q in pts if q["c"] == nm], key=lambda q: q["k"])
        polys += mine + ([dict(mine[0], k=n)] if mine else [])
    color = _color("c", "nominal", titles["c"], scheme)
    layers = [
        {"data": {"values": grid}, "mark": {"type": "line", "color": "#d0d0d0", "strokeWidth": 1}, "encoding": {"x": dict(xs, field="x"), "y": dict(ys, field="y"), "detail": {"field": "g", "type": "nominal"}, "order": {"field": "k", "type": "quantitative"}}},
        {"data": {"values": spokes}, "mark": {"type": "line", "color": "#d0d0d0", "strokeWidth": 1}, "encoding": {"x": dict(xs, field="x"), "y": dict(ys, field="y"), "detail": {"field": "k", "type": "nominal"}, "order": {"field": "p", "type": "quantitative"}}},
        {"data": {"values": labels}, "mark": {"type": "text", "fontSize": 12}, "encoding": {"x": dict(xs, field="x"), "y": dict(ys, field="y"), "text": {"field": "label", "type": "nominal"}}},
        {"data": {"values": rings}, "mark": {"type": "text", "fontSize": 9, "color": "#888", "dx": 14, "dy": -4}, "encoding": {"x": dict(xs, field="x"), "y": dict(ys, field="y"), "text": {"field": "t", "type": "nominal"}}},
        {"data": {"values": polys}, "mark": {"type": "line", "strokeWidth": 2.5, "opacity": 0.9}, "encoding": {"x": dict(xs, field="x"), "y": dict(ys, field="y"), "color": color, "detail": {"field": "c", "type": "nominal"}, "order": {"field": "k", "type": "quantitative"}}}]
    if _opt(opts, "radar", "points"):
        layers.append({"data": {"values": pts}, "mark": {"type": "point", "filled": True, "size": 60, "tooltip": True}, "encoding": {"x": dict(xs, field="x"), "y": dict(ys, field="y"), "color": color,
                       "tooltip": [{"field": "c", "type": "nominal", "title": titles["c"]}, {"field": "s", "type": "nominal", "title": "軸"}, {"field": "v", "type": "quantitative", "title": titles["v"]}]}})
    return {"layer": layers, "config": {"view": {"stroke": None}}}


def _pareto(data, types, titles, used, opts, scheme):
    """件数の大きい順の棒と、累積比率の線（右の軸、0〜100%）。左の軸の最大を合計にそろえるので、線の終わりが棒の合計の高さと重なる。"""
    tot = {}
    for d in data:
        tot[d["c"]] = tot.get(d["c"], 0) + d["v"]
    items = sorted(tot.items(), key=lambda kv: -kv[1])
    total = sum(v for _c, v in items) or 1
    run, vals = 0, []
    for i, (c, v) in enumerate(items):
        run += v
        vals.append({"c": c, "v": v, "cum": round(run / total, 4), "i": i})
    x = {"field": "c", "type": "ordinal", "title": titles["c"], "sort": {"field": "i", "op": "min"}, "axis": {"labelAngle": 0, "labelLimit": 160}}
    bars = {"mark": {"type": "bar", "tooltip": True, "color": "#4c78a8"},
            "encoding": {"x": x, "y": {"field": "v", "type": "quantitative", "title": titles["v"], "scale": {"domain": [0, total]}}}}
    cum = {"field": "cum", "type": "quantitative", "title": "累積比率", "scale": {"domain": [0, 1]}, "axis": {"format": "%", "orient": "right"}}
    line = {"mark": {"type": "line", "point": True, "tooltip": True, "color": "#e45756"}, "encoding": {"x": x, "y": cum}}
    right = [line]
    if _opt(opts, "pareto", "ref80"):
        right.append({"mark": {"type": "rule", "strokeDash": [4, 4], "color": "#999"}, "encoding": {"y": {"datum": 0.8, "type": "quantitative"}}})
    return {"data": {"values": vals}, "layer": [bars, {"layer": right}], "resolve": {"scale": {"y": "independent"}}}


def _pyramid(data, types, titles, used, opts, scheme):
    """左右に向かい合う棒（人口ピラミッド）。左の値は負にして描き、軸の数は絶対値で出す。"""
    l, r = titles["l"], titles["r"]
    vals, m = [], 0
    for i, d in enumerate(data):
        lv, rv = d.get("l", 0), d.get("r", 0)
        m = max(m, lv, rv)
        vals.append({"c": d["c"], "i": i, "s": l, "v": -lv, "a": lv})
        vals.append({"c": d["c"], "i": i, "s": r, "v": rv, "a": rv})
    m = m or 1
    y = {"field": "c", "type": "ordinal", "title": titles["c"], "sort": {"field": "i", "op": "min"}, "axis": {"labelLimit": 160}}
    x = {"field": "v", "type": "quantitative", "title": "%s ← → %s" % (l, r), "scale": {"domain": [-m, m], "nice": True}, "axis": {"labelExpr": "abs(datum.value)"}}
    color = {"field": "s", "type": "nominal", "title": None, "scale": {"domain": [l, r], "range": ["#4c78a8", "#e45756"]}}
    layers = [{"mark": {"type": "bar", "tooltip": True}, "encoding": {"y": y, "x": x, "color": color,
                                                                       "tooltip": [{"field": "c", "type": "nominal", "title": titles["c"]}, {"field": "s", "type": "nominal", "title": "側"}, {"field": "a", "type": "quantitative", "title": "値"}]}}]
    if _opt(opts, "pyramid", "labels"):
        layers.append({"mark": {"type": "text", "fontSize": 11, "align": {"expr": "datum.v < 0 ? 'right' : 'left'"}, "dx": {"expr": "datum.v < 0 ? -4 : 4"}},
                       "encoding": {"y": y, "x": {"field": "v", "type": "quantitative"}, "text": {"field": "a", "type": "quantitative"}}})
    return {"data": {"values": vals}, "layer": layers}


def _slope(data, types, titles, used, opts, scheme):
    """2 時点の値を結ぶ線（スロープチャート）。増えた線・減った線で色を分け、両端に名前と値を書く。"""
    a, b = titles["a"], titles["b"]
    vals = []
    for d in data:
        dr = "増加" if d["b"] > d["a"] else ("減少" if d["b"] < d["a"] else "変化なし")
        vals.append({"c": d["c"], "t": a, "v": d["a"], "dir": dr, "lab": "%s %s" % (d["c"], _num_text(d["a"]))})
        vals.append({"c": d["c"], "t": b, "v": d["b"], "dir": dr, "lab": "%s %s" % (_num_text(d["b"]), d["c"])})
    x = {"field": "t", "type": "ordinal", "title": None, "sort": [a, b], "axis": {"labelAngle": 0, "orient": "top"}, "scale": {"padding": 1.2}}
    y = {"field": "v", "type": "quantitative", "title": None, "scale": {"zero": False}, "axis": None}
    color = {"field": "dir", "type": "nominal", "title": "変化", "scale": {"domain": ["増加", "減少", "変化なし"], "range": ["#1f6feb", "#d9534f", "#9aa5b1"]}}
    return {"data": {"values": vals}, "layer": [
        {"mark": {"type": "line", "strokeWidth": 2, "tooltip": True}, "encoding": {"x": x, "y": y, "color": color, "detail": {"field": "c", "type": "nominal"}}},
        {"mark": {"type": "point", "filled": True, "size": 70, "opacity": 1}, "encoding": {"x": x, "y": y, "color": color}},
        {"transform": [{"filter": {"field": "t", "equal": a}}], "mark": {"type": "text", "align": "right", "dx": -8, "fontSize": 11},
         "encoding": {"x": x, "y": y, "text": {"field": "lab", "type": "nominal"}, "color": color}},
        {"transform": [{"filter": {"field": "t", "equal": b}}], "mark": {"type": "text", "align": "left", "dx": 8, "fontSize": 11},
         "encoding": {"x": x, "y": y, "text": {"field": "lab", "type": "nominal"}, "color": color}}]}


def _bullet(data, types, titles, used, opts, scheme):
    """バレットチャート: 上限（背景の帯）・実績（棒）・目標（赤い目印）。"""
    ycat = {"field": "c", "type": "nominal", "title": None, "sort": None, "axis": {"labelLimit": 160}}
    xt = lambda f: {"field": f, "type": "quantitative", "title": titles["v"], "axis": {"grid": False}}
    tip = [{"field": "c", "type": "nominal", "title": titles["c"]}, {"field": "v", "type": "quantitative", "title": titles["v"]},
           {"field": "t", "type": "quantitative", "title": titles["t"]}, {"field": "rate", "type": "quantitative", "title": "達成率", "format": ".0%"}]
    layers = []
    if "m" in used:
        layers.append({"mark": {"type": "bar", "color": "#e6e9ed", "height": {"band": 0.75}}, "encoding": {"y": ycat, "x": xt("m")}})
    layers.append({"mark": {"type": "bar", "color": "#4c78a8", "height": {"band": 0.32}, "tooltip": True}, "encoding": {"y": ycat, "x": xt("v"), "tooltip": tip}})
    layers.append({"mark": {"type": "tick", "color": "#d62728", "thickness": 3, "size": 26, "tooltip": True}, "encoding": {"y": ycat, "x": xt("t"), "tooltip": tip}})
    if _opt(opts, "bullet", "labels"):
        layers.append({"mark": {"type": "text", "align": "left", "dx": 6, "dy": -14, "fontSize": 11},
                       "encoding": {"y": ycat, "x": xt("v"), "text": {"field": "rate", "type": "quantitative", "format": ".0%"}}})
    return {"transform": [{"calculate": "datum.t ? datum.v / datum.t : null", "as": "rate"}], "layer": layers}


def _density_t(groupby):
    t = {"density": "v", "as": ["v", "density"], "steps": 80}
    if groupby:
        t["groupby"] = groupby
    return t


def _ncat(data, key="c"):
    return len({d.get(key) for d in data}) or 1


def _violin(data, types, titles, used, opts, scheme):
    """バイオリン図: 分布の形（密度）を、左右対称の面で見る。"""
    has_c = "c" in used
    pw = max(80, int(_size(opts.get("width"), DEFAULT_WIDTH) / _ncat(data)) - 24)
    enc = {"y": {"field": "v", "type": "quantitative", "title": titles["v"], "scale": {"zero": False}},
           "x": {"field": "density", "type": "quantitative", "stack": "center", "impute": None, "title": None,
                 "axis": {"labels": False, "values": [0], "grid": False, "ticks": False}}}
    if has_c:
        enc["column"] = {"field": "c", "type": "nominal", "title": titles["c"], "header": {"labelOrient": "bottom", "labelPadding": 6, "labelAngle": 0, "titleOrient": "bottom"}}
        enc["color"] = _color("c", "nominal", titles["c"], scheme, legend=False)
    return {"transform": [_density_t(["c"] if has_c else None)], "mark": {"type": "area", "orient": "horizontal", "opacity": 0.85},
            "encoding": enc, "_panel_w": pw, "_cols": _ncat(data) if has_c else 1, "config": {"view": {"stroke": None}}}


def _ridge(data, types, titles, used, opts, scheme):
    """リッジライン: 項目ごとの分布を、縦に少し重ねて並べる。"""
    n = _ncat(data)
    ph = max(36, int(2 * _size(opts.get("height"), DEFAULT_HEIGHT) / (n + 1)))
    return {"transform": [_density_t(["c"])], "mark": {"type": "area", "fillOpacity": 0.8, "stroke": "#fff", "strokeWidth": 1.2, "interpolate": "monotone"},
            "encoding": {"x": {"field": "v", "type": "quantitative", "title": titles["v"], "scale": {"zero": False}},
                         "y": {"field": "density", "type": "quantitative", "axis": None, "title": None},
                         "row": {"field": "c", "type": "nominal", "title": None, "header": {"labelAngle": 0, "labelAlign": "left", "labelPadding": 6}},
                         "color": _color("c", "nominal", titles["c"], scheme, legend=False)},
            "_panel_h": ph, "spacing": -int(ph * 0.5), "config": {"view": {"stroke": None}}}


def _strip(data, types, titles, used, opts, scheme):
    """ストリップ: 1 件ずつの値を点で並べる（横にばらして、重なりを避ける）。項目ごとに、中央値の印も付ける。"""
    y = {"field": "v", "type": "quantitative", "title": titles["v"], "scale": {"zero": False}}
    jit = {"field": "jitter", "type": "quantitative", "scale": {"domain": [-1, 1]}}
    pts = {"transform": [{"calculate": "random()*2-1", "as": "jitter"}], "mark": {"type": "circle", "size": 50, "opacity": 0.6}}
    if "c" not in used:
        pts["encoding"] = {"y": y, "x": {**jit, "axis": None}}
        return {**pts, "config": {"view": {"stroke": None}}}
    x = {"field": "c", "type": "nominal", "title": titles["c"], "axis": {"labelAngle": 0, "labelLimit": 160}}
    pts["encoding"] = {"y": y, "x": x, "xOffset": jit, "color": _color("c", "nominal", titles["c"], scheme, legend=False)}
    med = {"mark": {"type": "tick", "color": "#222", "thickness": 2.5, "size": 40}, "encoding": {"x": x, "y": {**y, "aggregate": "median"}}}
    return {"layer": [pts, med]}


def _band(data, types, titles, used, opts, scheme):
    """帯つき折れ線: 値の線と、下限〜上限の帯（信頼区間・予測の幅など）。"""
    xt = types["x"]
    x = {"field": "x", "type": xt if xt != "nominal" else "ordinal", "title": titles["x"]}
    if x["type"] == "ordinal":
        x["axis"] = {"labelAngle": 0, "labelLimit": 160}
        x["sort"] = None
    y = {"field": "v", "type": "quantitative", "title": titles["v"], "scale": {"zero": False}}
    tip = [{"field": "x", "type": x["type"], "title": titles["x"]}] + [{"field": k, "type": "quantitative", "title": titles[k]} for k in ("l", "v", "h")]
    return {"layer": [
        {"mark": {"type": "area", "opacity": 0.25, "color": "#4c78a8"}, "encoding": {"x": x, "y": {"field": "l", "type": "quantitative", "title": titles["v"], "scale": {"zero": False}}, "y2": {"field": "h"}}},
        {"mark": {"type": "line", "point": True, "color": "#4c78a8", "tooltip": True}, "encoding": {"x": x, "y": y, "tooltip": tip}}]}


def _splom(data, types, titles, used, opts, scheme):
    """散布図行列: 数値の列どうしの散布図を、縦横に並べる（最大 6 列）。対角には、その列の分布（棒）を置く。
    列の名前は日本語などを含むので、内部では f0, f1… の名前で持つ（Vega-Lite は、日本語の名前から内部名を作ると重複する）。"""
    series = [n for _j, n in (opts.get("_series") or [])][:6]
    n = len(series)
    if n < 2:
        raise ValueError("列は 2 つ以上必要です")
    keys = {s: "f%d" % i for i, s in enumerate(series)}
    rows, seen = {}, {}
    for d in data:
        s = d.get("s")
        if s not in keys:
            continue
        i = seen.get(s, 0)
        seen[s] = i + 1
        rec = rows.setdefault((d["c"], i), {"c": d["c"]})
        rec[keys[s]] = d["v"]
    pw = max(90, min(230, int(_size(opts.get("width"), DEFAULT_WIDTH) / n) - 40))
    q = lambda f, title: {"field": f, "type": "quantitative", "scale": {"zero": False}, "title": title}
    grid = []
    for r, ys in enumerate(series):
        line = []
        for c, xs in enumerate(series):
            xt = xs if r == n - 1 else None            # 軸の題は、外側（下の行・左の列）にだけ付ける
            yt = ys if c == 0 else None
            if r == c:
                unit = {"mark": {"type": "bar", "color": "#9aa5b1"},
                        "encoding": {"x": {"field": keys[xs], "type": "quantitative", "bin": {"maxbins": 8}, "title": xt},
                                     "y": {"aggregate": "count", "type": "quantitative", "title": yt or None, "axis": {"labels": False, "ticks": False}}}}
            else:
                unit = {"mark": {"type": "point", "filled": True, "size": 36, "opacity": 0.65},
                        "encoding": {"x": q(keys[xs], xt), "y": q(keys[ys], yt), "tooltip": {"field": "c", "type": "nominal", "title": titles["c"]}}}
            unit["width"] = unit["height"] = pw
            grid.append(unit)
    # 1 つの格子（列数 n）に並べ、全ての図の枠をそろえる（行ごとに軸の幅が違っても、ずれない）
    return {"data": {"values": list(rows.values())}, "concat": grid, "columns": n, "align": "all", "spacing": 12}


def _mosaic(data, types, titles, used, opts, scheme):
    """モザイク図（マリメッコ）: 横幅が横の区分の合計、縦が縦の区分の割合。"""
    cats, subs, cell = [], [], {}
    for d in data:
        if d["c"] not in cats:
            cats.append(d["c"])
        if d["s"] not in subs:
            subs.append(d["s"])
        cell[(d["c"], d["s"])] = cell.get((d["c"], d["s"]), 0) + d["v"]
    tot = {c: sum(cell.get((c, s), 0) for s in subs) for c in cats}
    gt = sum(tot.values()) or 1
    vals, labels, x0 = [], [], 0.0
    for c in cats:
        x1 = x0 + tot[c] / gt
        y0 = 0.0
        for s in subs:
            v = cell.get((c, s), 0)
            if not v:
                continue
            y1 = y0 + v / (tot[c] or 1)
            vals.append({"c": c, "s": s, "v": v, "x0": x0, "x1": x1, "y0": y0, "y1": y1, "xm": (x0 + x1) / 2, "ym": (y0 + y1) / 2,
                         "pct": "%s%%" % _num_text(round(v / (tot[c] or 1) * 100, 1))})
            y0 = y1
        labels.append({"c": c, "xm": (x0 + x1) / 2, "lab": "%s（%s%%）" % (c, _num_text(round(tot[c] / gt * 100, 1)))})
        x0 = x1
    q = lambda f, **kw: {"field": f, "type": "quantitative", **kw}
    tip = [{"field": "c", "type": "nominal", "title": titles["c"]}, {"field": "s", "type": "nominal", "title": titles["s"]}, q("v", title=titles["v"]), {"field": "pct", "type": "nominal", "title": "割合"}]
    layers = [{"mark": {"type": "rect", "stroke": "#fff", "strokeWidth": 1.5, "tooltip": True},
               "encoding": {"x": q("x0", axis=None, scale={"domain": [0, 1], "nice": False}), "x2": {"field": "x1"}, "y": q("y0", title="割合", axis={"format": "%"}, scale={"domain": [0, 1], "nice": False}), "y2": {"field": "y1"},
                            "color": _color("s", "nominal", titles["s"], scheme), "tooltip": tip}}]
    if _opt(opts, "mosaic", "labels"):
        layers.append({"mark": {"type": "text", "fontSize": 11, "color": "#fff"}, "encoding": {"x": q("xm", axis=None), "y": q("ym"), "text": {"field": "pct", "type": "nominal"}}})
    layers.append({"data": {"values": labels}, "mark": {"type": "text", "baseline": "bottom", "dy": -4, "fontSize": 11},
                   "encoding": {"x": q("xm", axis=None, scale={"domain": [0, 1], "nice": False}), "y": {"datum": 1, "type": "quantitative"}, "text": {"field": "lab", "type": "nominal"}}})
    return {"data": {"values": vals}, "layer": layers, "config": {"view": {"stroke": None}}}


_BUILDERS = {"violin": _violin, "ridge": _ridge, "strip": _strip, "band": _band, "splom": _splom, "mosaic": _mosaic, "pareto": _pareto, "pyramid": _pyramid, "slope": _slope, "bullet": _bullet, "candle": _candle, "waterfall": _waterfall, "errorbar": _errorbar, "dumbbell": _dumbbell, "polar": _polar, "funnel": _funnel, "gantt": _gantt, "parallel": _parallel, "bump": _bump, "calendar": _calendar, "radar": _radar,
             "bar": _bar, "combo": _combo, "line": _line, "area": _area, "scatter": _scatter, "pie": _pie,
             "histogram": _histogram, "boxplot": _boxplot, "heatmap": _heatmap}


# ---------------------------------------------------------------- 見本
SAMPLES = {
    "bar": (["月", "東京", "大阪"], [["1月", "120", "90"], ["2月", "150", "110"], ["3月", "180", "130"]]),
    "line": (["日付", "東京", "札幌"], [["2026-01-01", "5", "-2"], ["2026-02-01", "6", "-1"], ["2026-03-01", "10", "3"], ["2026-04-01", "15", "9"]]),
    "area": (["月", "検索", "広告"], [["1月", "100", "40"], ["2月", "130", "60"], ["3月", "160", "50"]]),
    "combo": (["月", "売上", "目標"], [["1月", "120", "130"], ["2月", "150", "140"], ["3月", "180", "160"], ["4月", "160", "170"]]),
    "candle": (["日付", "始値", "高値", "安値", "終値"], [["2026-04-01", "100", "108", "98", "106"], ["2026-04-02", "106", "110", "103", "104"], ["2026-04-03", "104", "112", "102", "111"], ["2026-04-06", "111", "114", "107", "108"], ["2026-04-07", "108", "109", "100", "101"], ["2026-04-08", "101", "107", "99", "105"], ["2026-04-09", "105", "113", "104", "112"]]),
    "waterfall": (["項目", "増減", "合計"], [["期首", "100", "合計"], ["売上増", "40", ""], ["仕入増", "-25", ""], ["経費増", "-15", ""], ["その他", "10", ""], ["期末", "", "合計"]]),
    "errorbar": (["条件", "平均", "誤差"], [["A", "52", "6"], ["B", "61", "4"], ["C", "48", "8"], ["D", "70", "5"]]),
    "dumbbell": (["部署", "昨年", "今年"], [["営業", "62", "75"], ["開発", "70", "68"], ["総務", "55", "63"], ["製造", "48", "72"]]),
    "funnel": (["段階", "人数"], [["訪問", "10000"], ["会員登録", "4200"], ["カートに追加", "2100"], ["購入", "800"], ["リピート", "320"]]),
    "gantt": (["タスク", "開始", "終了", "担当"], [["要件定義", "2026-04-01", "2026-04-14", "企画"], ["設計", "2026-04-10", "2026-05-08", "開発"], ["実装", "2026-05-01", "2026-06-12", "開発"], ["テスト", "2026-06-08", "2026-06-26", "品質"], ["リリース", "2026-06-24", "2026-07-03", "企画"]]),
    "parallel": (["名前", "価格", "性能", "軽さ", "電池", "デザイン"], [["A 機", "80", "70", "60", "90", "50"], ["B 機", "120", "95", "40", "60", "80"], ["C 機", "60", "50", "85", "75", "65"], ["D 機", "100", "85", "70", "50", "95"]]),
    "bump": (["チーム", "第 1 節", "第 2 節", "第 3 節", "第 4 節", "第 5 節"], [["赤", "30", "25", "35", "20", "40"], ["青", "28", "30", "22", "32", "30"], ["緑", "20", "33", "30", "35", "28"], ["黄", "15", "18", "26", "22", "35"]]),
    "calendar": (["日付", "件数"], [["2026-01-%02d" % d, str((d * 7) % 5 + 1)] for d in range(1, 29)] + [["2026-02-%02d" % d, str((d * 3) % 6)] for d in range(1, 29)]),
    "violin": (["クラス", "点数"], [[c, str(v)] for c, vs in (("A", (52, 58, 61, 63, 65, 66, 68, 70, 72, 74, 78, 85)), ("B", (35, 40, 44, 50, 52, 58, 63, 70, 74, 80, 84, 90)), ("C", (60, 62, 64, 65, 66, 67, 68, 69, 70, 72, 75, 77))) for v in vs]),
    "ridge": (["月", "気温"], [[c, str(v)] for c, vs in (("1月", (-2, 0, 1, 2, 3, 4, 5, 6, 8)), ("4月", (8, 10, 12, 13, 14, 15, 17, 19, 21)), ("7月", (22, 24, 26, 27, 28, 29, 30, 32, 35)), ("10月", (10, 12, 14, 15, 16, 18, 19, 21, 23))) for v in vs]),
    "strip": (["クラス", "点数"], [[c, str(v)] for c, vs in (("A", (55, 62, 70, 74, 78, 85, 90)), ("B", (40, 58, 65, 68, 72, 75, 95)), ("C", (60, 64, 66, 70, 71, 73, 76))) for v in vs]),
    "band": (["月", "予測", "下限", "上限"], [["1月", "100", "90", "110"], ["2月", "108", "94", "122"], ["3月", "115", "97", "133"], ["4月", "126", "102", "150"], ["5月", "133", "104", "162"], ["6月", "145", "109", "181"]]),
    "splom": (["名前", "身長", "体重", "足の大きさ", "年齢"], [["A", "150", "48", "23.0", "20"], ["B", "158", "52", "24.0", "34"], ["C", "163", "58", "24.5", "28"], ["D", "170", "66", "26.0", "41"], ["E", "175", "72", "26.5", "25"], ["F", "180", "78", "27.5", "38"], ["G", "155", "50", "23.5", "31"], ["H", "168", "63", "25.5", "45"]]),
    "mosaic": (["地域", "商品", "売上"], [["東", "A", "40"], ["東", "B", "30"], ["東", "C", "10"], ["西", "A", "20"], ["西", "B", "35"], ["西", "C", "25"], ["南", "A", "10"], ["南", "B", "15"], ["南", "C", "25"]]),
    "pareto": (["不具合の原因", "件数"], [["寸法ずれ", "48"], ["傷", "27"], ["色むら", "12"], ["欠け", "8"], ["汚れ", "5"], ["その他", "3"]]),
    "pyramid": (["年代", "男", "女"], [["70 歳以上", "180", "240"], ["60 代", "210", "230"], ["50 代", "260", "265"], ["40 代", "300", "290"], ["30 代", "270", "260"], ["20 代", "240", "235"], ["10 代", "200", "190"]]),
    "slope": (["商品", "昨年", "今年"], [["A", "40", "55"], ["B", "62", "58"], ["C", "30", "30"], ["D", "75", "90"], ["E", "50", "35"]]),
    "bullet": (["指標", "実績", "目標", "上限"], [["売上（百万円）", "270", "250", "300"], ["利益（百万円）", "22", "30", "40"], ["新規顧客（件）", "85", "80", "120"], ["満足度（点）", "4.1", "4.5", "5"]]),
    "radar": (["名前", "攻撃", "守備", "速さ", "技術", "体力"], [["選手 A", "80", "60", "90", "70", "75"], ["選手 B", "65", "85", "55", "80", "90"]]),
    "polar": (["月", "雨量"], [["1月", "40"], ["2月", "35"], ["3月", "60"], ["4月", "90"], ["5月", "120"], ["6月", "180"], ["7月", "150"], ["8月", "130"], ["9月", "170"], ["10月", "100"], ["11月", "60"], ["12月", "45"]]),
    "scatter": (["身長", "体重", "区分"], [["150", "48", "A"], ["158", "52", "A"], ["163", "58", "B"], ["170", "66", "B"], ["175", "72", "B"], ["180", "78", "A"], ["155", "50", "A"], ["168", "63", "B"]]),
    "pie": (["部門", "人数"], [["営業", "12"], ["開発", "20"], ["総務", "5"], ["製造", "18"]]),
    "histogram": (["点数"], [[str(v)] for v in (45, 52, 58, 60, 62, 65, 66, 68, 70, 71, 72, 73, 75, 76, 78, 80, 82, 85, 88, 92, 95)]),
    "boxplot": (["クラス", "点数"], [[c, str(v)] for c, vs in (("A", (55, 62, 70, 74, 78, 85, 90)), ("B", (40, 58, 65, 68, 72, 75, 95)), ("C", (60, 64, 66, 70, 71, 73, 76))) for v in vs]),
    "heatmap": (["曜日", "朝", "昼", "夕"], [["月", "3", "9", "5"], ["火", "4", "8", "6"], ["水", "2", "7", "4"], ["木", "5", "11", "7"], ["金", "8", "15", "12"]]),
}
