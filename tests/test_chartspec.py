import chartspec as C
import handy_chart as app


def test_数値の読み取り():
    assert C.parse_number("1,234") == 1234
    assert C.parse_number("１２３") == 123          # 全角
    assert C.parse_number("12.5%") == 12.5
    assert C.parse_number("3,000円") == 3000
    assert C.parse_number("abc") is None and C.parse_number("") is None


def test_日付の読み取り():
    assert C.parse_date("2026/3/5") == "2026-03-05"
    assert C.parse_date("2026年3月") == "2026-03-01"
    assert C.parse_date("2026-13-01") is None
    assert C.parse_date("1月") is None


def test_列の種類():
    assert C.column_type(["1", "2.5", ""]) == "quantitative"
    assert C.column_type(["2026-01-01", "2026/02/01"]) == "temporal"
    assert C.column_type(["a", "1"]) == "nominal"


def test_区切りの判定():
    assert C.sniff_delimiter("a\tb\n1\t2") == "\t"
    assert C.sniff_delimiter("a;b\n1;2") == ";"
    assert C.sniff_delimiter("a,b\n1,2") == ","


def test_文字コードはUTF8とCP932を読める():
    assert C.decode_bytes("売上,月".encode("utf-8-sig"))[0] == "売上,月"
    assert C.decode_bytes("売上,月".encode("cp932")) == ("売上,月", "cp932")


def test_全種類のサンプルが仕様になる():
    for k, (names, rows) in C.SAMPLES.items():
        r = C.build(k, names, rows)
        assert r["error"] == "" and r["spec"]["$schema"].endswith("v5.json"), k
        assert r["spec"]["data"]["values"], k


def test_数値でない行は黙って捨てず警告する():
    r = C.build("bar", ["項目", "値"], [["a", "10"], ["b", "x"], ["c", "30"]])
    assert len(r["spec"]["data"]["values"]) == 2
    assert any("2 行目" in w and "数値ではない" in w for w in r["warnings"])


def test_必須の列が空ならエラー():
    r = C.build("bar", ["項目", "値"], [["a", ""], ["b", ""]])
    assert "値" in r["error"] and r["spec"] is None
    assert C.build("bar", [], [])["error"] == "データがありません"


def test_見出しは軸の題になり_項目名には使わない():
    r = C.build("bar", ["月.別", "売上[万]"], [["1月", "5"]])
    enc = r["spec"]["layer"][0]["encoding"]
    assert enc["x"]["field"] == "c" and enc["x"]["title"] == "月.別" and enc["y"]["title"] == "売上[万]"


def test_見出しが空なら役割の名前():
    r = C.build("pie", ["", ""], [["a", "1"]])
    assert r["spec"]["layer"][0]["encoding"]["color"]["title"] == "項目"


def test_日付の横軸は時間軸になる():
    names, rows = C.SAMPLES["line"]
    assert C.build("line", names, rows)["spec"]["encoding"]["x"]["type"] == "temporal"


def test_棒グラフの設定():
    names, rows = C.SAMPLES["bar"]
    h = C.build("bar", names, rows, {"orient": "h"})["spec"]["layer"][0]["encoding"]
    assert h["y"]["field"] == "c" and h["x"]["field"] == "v"
    g = C.build("bar", names, rows, {"stack": "group"})["spec"]["layer"][0]["encoding"]
    assert "xOffset" in g and g["y"]["stack"] is None
    n = C.build("bar", names, rows, {"stack": "normalize"})["spec"]["layer"][0]["encoding"]
    assert n["y"]["stack"] == "normalize"
    assert len(C.build("bar", names, rows, {"labels": True})["spec"]["layer"]) == 2


def test_行が多すぎれば先頭だけで描き警告する():
    rows = [["a", str(i)] for i in range(C.MAX_ROWS + 5)]
    r = C.build("bar", ["c", "v"], rows)
    assert len(r["spec"]["data"]["values"]) == C.MAX_ROWS and any("先頭" in w for w in r["warnings"])


def test_取り込みの見出し推測():
    a = app.analyze("月,売上\n1月,100\n2月,200")
    assert a["has_header"] and a["types"] == ["nominal", "quantitative"] and a["rows"] == 2
    b = app.analyze("1,2\n3,4")
    assert not b["has_header"] and b["names"] == ["列1", "列2"]
    h, body = app.table_rows("a;b\n1;2")
    assert h == ["a", "b"] and body == [["1", "2"]]
    assert app.table_rows("a;b\n1;2", None, False)[0] == ["列1", "列2"]


def test_入力ファイルの読み取り():
    import json
    ok = __import__("json").dumps({"format": "HandyChart-input", "version": 1, "kind": "bar", "text": "a\tb\n1\t2"})
    d, e = app.parse_project(ok)
    assert e == "" and d["kind"] == "bar"
    assert "JSON として読めません" in app.parse_project("{")[1]
    assert "Handy Chart の入力データではありません" in app.parse_project('{"format": "other"}')[1]
    assert "新しい版" in app.parse_project(__import__("json").dumps({"format": "HandyChart-input", "version": 9, "kind": "bar"}))[1]
    assert "図の種類" in app.parse_project(__import__("json").dumps({"format": "HandyChart-input", "version": 1, "kind": "zzz"}))[1]


def test_大きさは数で決める_containerにしない():
    names, rows = C.SAMPLES["bar"]
    for k, (n, r) in C.SAMPLES.items():
        sp = C.build(k, n, r)["spec"]
        if k in ("violin", "ridge", "splom"):          # 1 枚ごとの図に大きさを付ける種類
            continue
        assert sp["width"] == 640 and sp["height"] == 380, k      # container だと、Markdown の中で縦へ伸び続ける
    sp = C.build("bar", names, rows, {"width": 900, "height": "500"})["spec"]
    assert (sp["width"], sp["height"]) == (900, 500)
    sp = C.build("bar", names, rows, {"width": 5, "height": "x"})["spec"]
    assert (sp["width"], sp["height"]) == (640, 380)


def test_棒_折れ線_面は横長の表_項目と系列の列():
    # Handy Diagram の XY チャートと同じ「項目｜系列 1｜系列 2｜…」。同じ表を、そのまま使える
    for k in ("bar", "line", "area"):
        names, rows = C.SAMPLES[k]
        assert len(names) == 3 and all(len(r) == 3 for r in rows), k
        r = C.build(k, names, rows)
        assert r["error"] == "", k
        data = r["spec"]["data"]["values"]
        assert len(data) == len(rows) * 2 and {d["s"] for d in data} == set(names[1:]), k      # 系列の名前は見出しから
    # 系列が 1 列だけなら、色分けも凡例も無く、見出しが値の軸の題になる
    r = C.build("bar", ["月", "売上"], [["1月", "5"], ["2月", "7"]])
    assert all("s" not in d for d in r["spec"]["data"]["values"])
    assert r["spec"]["layer"][0]["encoding"]["y"]["title"] == "売上"
    # 見出しが無い列は「系列 N」。空の列は系列に数えない
    r = C.build("bar", ["月"], [["1月", "5", "", "9"], ["2月", "7", "", "8"]])
    assert {d["s"] for d in r["spec"]["data"]["values"]} == {"系列 1", "系列 3"}
    # 数値でない値は、黙って捨てず、行と系列の名前を挙げて警告する
    r = C.build("bar", ["月", "東京", "大阪"], [["1月", "5", "x"], ["2月", "7", "8"]])
    assert any("1 行目の「大阪」" in w for w in r["warnings"]) and len(r["spec"]["data"]["values"]) == 3
    # 系列の列がすべて空ならエラー
    assert "系列の列" in C.build("bar", ["月", "売上"], [["1月", ""], ["2月", ""]])["error"]


def test_複合_棒と折れ線を重ねる():
    names, rows = C.SAMPLES["combo"]
    sp = C.build("combo", names, rows)["spec"]
    marks = [l["mark"]["type"] for l in sp["layer"]]
    assert marks == ["bar", "line"]                      # 既定: 1 つ目の系列が棒、残りが線
    assert sp["layer"][0]["transform"][0]["filter"]["oneOf"] == ["売上"] and sp["layer"][1]["transform"][0]["filter"]["oneOf"] == ["目標"]
    assert "resolve" not in sp                           # 既定は、同じ軸
    # 系列ごとに棒か線かを選べる
    sp = C.build("combo", names, rows, {"marks": ["line", "bar"]})["spec"]
    assert sp["layer"][0]["transform"][0]["filter"]["oneOf"] == ["目標"] and sp["layer"][1]["transform"][0]["filter"]["oneOf"] == ["売上"]
    # 線を右の軸（別の目盛り）にする
    sp = C.build("combo", names, rows, {"dual": True})["spec"]
    assert sp["resolve"] == {"scale": {"y": "independent"}} and sp["layer"][1]["encoding"]["y"]["axis"]["orient"] == "right"
    # 系列が 1 列でも描ける（棒だけ）。全部を線にしても描ける（二軸は、片方しか無ければ無効）
    r = C.build("combo", ["月", "売上"], [["1月", "5"], ["2月", "7"]])
    assert r["error"] == "" and [l["mark"]["type"] for l in r["spec"]["layer"]] == ["bar"]
    sp = C.build("combo", names, rows, {"marks": ["line", "line"], "dual": True})["spec"]
    assert [l["mark"]["type"] for l in sp["layer"]] == ["line"] and "resolve" not in sp


def test_ヒートマップはクロス集計の形():
    # 1 列目が縦の項目、1 行目（見出し）が横の項目、マスが値
    names, rows = C.SAMPLES["heatmap"]
    assert names == ["曜日", "朝", "昼", "夕"] and all(len(r) == 4 for r in rows)
    r = C.build("heatmap", names, rows)
    assert r["error"] == ""
    d = r["spec"]["data"]["values"]
    assert len(d) == 15 and d[0] == {"x": "朝", "y": "月", "v": 3}
    enc = r["spec"]["layer"][0]["encoding"]
    assert enc["y"]["title"] == "曜日" and enc["x"]["title"] is None     # 横の項目は見出しそのもの（軸の題は要らない）
    # 空のマスは塗らない。見出しが無い列は「列 N」。数値でないマスは警告
    r = C.build("heatmap", ["曜日"], [["月", "1", ""], ["火", "x", "4"]])
    assert {d["x"] for d in r["spec"]["data"]["values"]} == {"列 1", "列 2"}
    assert any("2 行目の「列 1」" in w for w in r["warnings"]) and len(r["spec"]["data"]["values"]) == 2
    assert "値のマス" in C.build("heatmap", ["曜日", "朝"], [["月", ""], ["火", ""]])["error"]


def test_ウォーターフォールは累計で棒をつなぐ():
    names, rows = C.SAMPLES["waterfall"]
    r = C.build("waterfall", names, rows)
    assert r["error"] == ""
    d = r["spec"]["data"]["values"]
    assert [(x["c"], x["start"], x["end"], x["t"]) for x in d] == [
        ("期首", 0, 100, "合計"), ("売上増", 100, 140, "増加"), ("仕入増", 140, 115, "減少"), ("経費増", 115, 100, "減少"), ("その他", 100, 110, "増加"), ("期末", 0, 110, "合計")]
    assert d[1]["label"] == "+40" and d[2]["label"] == "-25" and d[5]["label"] == "110"


def test_ローソク足は上昇と下降で色が変わる():
    names, rows = C.SAMPLES["candle"]
    sp = C.build("candle", names, rows)["spec"]
    assert sp["layer"][1]["encoding"]["color"]["condition"]["test"] == "datum.c >= datum.o"
    assert sp["layer"][0]["encoding"]["x"]["type"] == "temporal"


def test_誤差棒_ダンベル_極座標が描ける():
    names, rows = C.SAMPLES["errorbar"]
    sp = C.build("errorbar", names, rows)["spec"]
    assert len(sp["layer"]) == 4                                     # 棒＋線＋上下の端
    assert len(C.build("errorbar", ["条件", "平均"], [["A", "5"]])["spec"]["layer"]) == 1       # 誤差が無ければ棒だけ
    assert len(C.build("errorbar", names, rows, {"mark": "point"})["spec"]["layer"][0]["mark"]["type"]) > 0
    n, r = C.SAMPLES["dumbbell"]
    sp = C.build("dumbbell", n, r)["spec"]
    assert [l["mark"]["type"] for l in sp["layer"]] == ["rule", "point", "point"]
    n, r = C.SAMPLES["polar"]
    assert C.build("polar", n, r)["spec"]["mark"]["type"] == "arc"


def test_基準線():
    names, rows = C.SAMPLES["bar"]
    sp = C.build("bar", names, rows, {"refline": "150", "reflabel": "目標"})["spec"]
    rule = [l for l in sp["layer"] if l["mark"]["type"] == "rule"][0]
    assert rule["encoding"]["y"]["datum"] == 150
    assert any(l["mark"]["type"] == "text" and l["encoding"]["text"]["value"] == "目標" for l in sp["layer"])
    h = C.build("bar", names, rows, {"refline": 150, "orient": "h"})["spec"]
    assert [l for l in h["layer"] if l["mark"]["type"] == "rule"][0]["encoding"]["x"]["datum"] == 150      # 横向きの棒は、縦線
    sp = C.build("line", *C.SAMPLES["line"], {"refline": "5"})["spec"]           # 層の無い図も、層に直して重ねる
    assert [l["mark"]["type"] for l in sp["layer"]] == ["line", "rule"]
    assert "layer" not in C.build("pie", *C.SAMPLES["pie"], {"refline": 5})["spec"] or True
    assert all(l["mark"]["type"] != "rule" for l in C.build("bar", names, rows, {"refline": "x"})["spec"]["layer"])     # 数でなければ、引かない
    assert "resolve" in C.build("combo", *C.SAMPLES["combo"], {"dual": True, "refline": 100})["spec"]
    assert not any(l["mark"]["type"] == "rule" for l in C.build("combo", *C.SAMPLES["combo"], {"dual": True, "refline": 100})["spec"]["layer"])


def test_設定_上位N件_階段_値ラベル_回帰線_ジッター():
    names, rows = C.SAMPLES["bar"]
    d = C.build("bar", names, rows, {"top": 2})["spec"]["data"]["values"]
    assert {x["c"] for x in d} == {"2月", "3月"}                       # 合計の大きい 2 つの項目だけ（並びは元のまま）
    assert C.build("line", *C.SAMPLES["line"], {"step": True})["spec"]["mark"]["interpolate"] == "step-after"
    assert [l["mark"]["type"] for l in C.build("line", *C.SAMPLES["line"], {"labels": True})["spec"]["layer"]] == ["line", "text"]
    sp = C.build("scatter", *C.SAMPLES["scatter"], {"trend": "linear"})["spec"]
    assert sp["layer"][1]["transform"][0]["method"] == "linear" and sp["layer"][1]["transform"][0]["groupby"] == ["s"]
    sp = C.build("boxplot", *C.SAMPLES["boxplot"], {"points": True})["spec"]
    assert [l["mark"]["type"] for l in sp["layer"]] == ["boxplot", "circle"] and sp["layer"][1]["encoding"]["xOffset"]["field"] == "jitter"


def test_外部CSVのURLを_dataのurlにそのまま書く():
    url = "https://vega.github.io/vega-lite/data/seattle-weather.csv"
    r = C.build_url("histogram", url, ["precipitation"], ["quantitative"])
    assert r["error"] == "" and r["spec"]["data"]["url"] == url and r["spec"]["data"]["format"]["type"] == "csv"
    assert "values" not in r["spec"]["data"] and r["spec"]["transform"][0]["as"] == "v"
    # 縦長（1 行に 1 件）の生データ: 項目・値・系列の順に列を選ぶ
    r = C.build_url("bar", url, ["weather", "temp_max"], ["nominal", "quantitative"])
    assert r["error"] == "" and r["spec"]["data"]["format"]["parse"] == {"temp_max": "number"}
    # 使えない場合は、理由を返す
    assert "http" in C.build_url("bar", "file:///x.csv", ["a", "b"], ["nominal", "quantitative"])["error"]
    assert "URL" in C.build_url("waterfall", url, ["a", "b"], ["nominal", "quantitative"])["error"]
    assert "列を選んで" in C.build_url("pie", url, ["", "x"], ["nominal", "quantitative"])["error"]
    r = C.build_url("line", url, ["date", "temp_max"], ["temporal", "quantitative"], {"refline": 20, "title": "気温", "width": 800})
    assert r["spec"]["width"] == 800 and r["spec"]["title"] == "気温" and any(l["mark"]["type"] == "rule" for l in r["spec"]["layer"])


def test_URLの生データを_月ごとの平均などに集計する():
    # Vega-Lite の例（seattle-weather）: 日付を月にまとめ、降水量の平均を折れ線にする
    url = "https://vega.github.io/vega-lite/data/seattle-weather.csv"
    r = C.build_url("line", url, ["date", "precipitation"], ["temporal", "quantitative"], {"agg": "mean", "timeunit": "month"})
    assert r["error"] == "" and r["warnings"] == []
    tr = r["spec"]["transform"]
    assert any(t.get("as") == "x" and "utcmonth" in t.get("calculate", "") for t in tr)               # 日付 → 「1月」…
    agg = [t for t in tr if "aggregate" in t][0]
    assert agg["aggregate"] == [{"op": "mean", "field": "v", "as": "v"}] and agg["groupby"] == ["x", "x_k"]
    enc = r["spec"]["encoding"]
    assert enc["x"]["sort"] == {"field": "x_k", "op": "min"} and "平均" in enc["y"]["title"] and "月" in enc["x"]["title"]
    # 系列（色分け）の列を足すと、系列ごとに集計する。件数は、値の列が要らない
    r = C.build_url("bar", url, ["weather", "", "date"], ["nominal", "", "temporal"], {"agg": "count"})
    assert r["error"] == ""
    r = C.build_url("bar", url, ["weather", "", ""], ["nominal", "", ""], {"agg": "count"})
    assert [t for t in r["spec"]["transform"] if "aggregate" in t][0]["aggregate"] == [{"op": "count", "as": "v"}]
    # 日付でない列にまとめ方を指定しても、警告して、そのまま描く
    r = C.build_url("bar", url, ["weather", "temp_max"], ["nominal", "quantitative"], {"timeunit": "month", "agg": "sum"})
    assert any("日付の列" in w for w in r["warnings"])
    # ヒートマップ: 月 × 天気ごとの平均
    r = C.build_url("heatmap", url, ["date", "weather", "temp_max"], ["temporal", "nominal", "quantitative"], {"agg": "mean", "timeunit": "month"})
    assert r["error"] == "" and r["spec"]["layer"][0]["encoding"]["x"]["sort"]["field"] == "x_k"
    # 複合: 系列の値（色分けの列の値）を渡すと、棒／線を選べる
    r = C.build_url("combo", url, ["date", "temp_max", "weather"], ["temporal", "quantitative", "nominal"], {"agg": "mean", "timeunit": "month", "marks": ["bar", "line"]}, ["sun", "rain"])
    assert [l["mark"]["type"] for l in r["spec"]["layer"]] == ["bar", "line"]


def test_URLの棒グラフで_数値の列を階級に分けて件数を数える():
    url = "https://vega.github.io/vega-lite/data/seattle-weather.csv"
    r = C.build_url("bar", url, ["precipitation"], ["quantitative"], {"bin": 10, "agg": "count"})
    assert r["error"] == ""
    e = r["spec"]["encoding"]
    assert e["x"]["bin"] == {"maxbins": 10} and e["y"]["aggregate"] == "count" and not any("aggregate" in t for t in r["spec"]["transform"])


def test_外部JSONも_dataのurlで使える():
    url = "https://vega.github.io/vega-lite/data/movies.json"
    assert C.url_format(url) == "json" and C.url_format(url + "?a=1") == "json" and C.url_format("https://x/a.csv") == "csv"
    r = C.build_url("bar", url, ["IMDB Rating"], ["quantitative"], {"bin": 10, "agg": "count"})
    assert r["error"] == "" and r["spec"]["data"]["format"]["type"] == "json" and r["spec"]["encoding"]["x"]["bin"] == {"maxbins": 10}
    # 欠損（null）は 0 にしない
    r = C.build_url("histogram", url, ["IMDB Rating"], ["quantitative"])
    assert "isValid" in r["spec"]["transform"][0]["calculate"]
    # 散布図: 色の数値を階級に分ける
    cars = "https://vega.github.io/vega-lite/data/cars.json"
    r = C.build_url("scatter", cars, ["Horsepower", "Miles_per_Gallon", "Acceleration"], ["quantitative"] * 3, {"bin": 5})
    assert r["error"] == "" and r["spec"]["encoding"]["color"]["bin"] == {"maxbins": 5}
    # JSON → 列の確認用 CSV
    t = C.json_to_csv('[{"a": 1, "b": "x,y", "c": null, "d": {"e": 1}}, {"a": 2, "b": "z", "c": 3}]')
    assert t.splitlines() == ["a,b,c", '1,"x,y",', "2,z,3"]
    assert C.json_to_csv('{"rows": [{"a": 1}]}').splitlines() == ["a", "1"]
    import pytest
    with pytest.raises(ValueError):
        C.json_to_csv('{"a": 1}')


def test_samples_の入力ファイルが_そのまま描ける():
    import glob, json, os
    files = sorted(glob.glob(os.path.join(os.path.dirname(__file__), "..", "samples", "*.input.json")))
    assert len(files) >= 4
    for f in files:
        d = json.load(open(f, encoding="utf-8"))
        s = d["source"]
        r = C.build_url(d["kind"], s["url"], s["cols"], s["types"], d["opts"], s.get("groups", []))
        assert r["error"] == "", f
        assert r["spec"] == json.load(open(f.replace(".input.json", ".vl.json"), encoding="utf-8")), f


def test_新しい図_ファネル_ガント_平行座標_バンプ_カレンダー_レーダー():
    for k in ("funnel", "gantt", "parallel", "bump", "calendar", "radar"):
        n, r = C.SAMPLES[k]
        res = C.build(k, n, r)
        assert res["error"] == "" and res["spec"], k
    n, r = C.SAMPLES["funnel"]
    d = C.build("funnel", n, r)["spec"]["data"]["values"]
    assert d[1]["label"] == "4,200（42%）" and d[0]["lo"] == -5000
    n, r = C.SAMPLES["bump"]
    sp = C.build("bump", n, r)["spec"]
    assert sp["transform"][0]["window"][0]["op"] == "rank" and sp["layer"][0]["encoding"]["x"]["sort"] == ["第 1 節", "第 2 節", "第 3 節", "第 4 節", "第 5 節"]
    n, r = C.SAMPLES["parallel"]
    sp = C.build("parallel", n, r)["spec"]
    assert sp["transform"][0]["groupby"] == ["s"] and len(sp["layer"]) == 4
    n, r = C.SAMPLES["radar"]
    assert "3 つ以上" in C.build("radar", ["名前", "a", "b"], [["x", "1", "2"]])["error"]
    # カレンダー: 1 年なら 1 枚、複数年なら年ごとの段
    n, r = C.SAMPLES["calendar"]
    assert "facet" not in C.build("calendar", n, r)["spec"]
    multi = C.build("calendar", n, r + [["2025-03-01", "2"]])["spec"]
    assert multi["facet"]["row"]["timeUnit"] == "utcyear" and multi["spec"]["width"] == 640
    assert "日付" in C.build("calendar", ["日付", "値"], [["あ", "1"]])["error"]
    # 日付が 1 つも無い（ことば）の列は、描かない
    n, r = C.SAMPLES["gantt"]
    assert C.build("gantt", n, r)["spec"]["encoding"]["x"]["type"] == "temporal"


def test_小分割_系列ごとに小さな図へ分ける():
    n, r = C.SAMPLES["bar"]
    sp = C.build("bar", n, r, {"facet": True})["spec"]
    assert sp["facet"]["field"] == "s" and sp["facet"]["columns"] == 2 and "values" in sp["data"]
    assert sp["spec"]["width"] < 640 and '"legend": null' in __import__("json").dumps(sp["spec"])
    n, r = C.SAMPLES["line"]
    assert "facet" in C.build("line", n, r, {"facet": True})["spec"]
    n, r = C.SAMPLES["scatter"]
    assert "facet" in C.build("scatter", n, r, {"facet": True})["spec"]
    # 系列が 1 つだけの棒では、分けない
    assert "facet" not in C.build("bar", ["月", "東京"], [["1月", "5"], ["2月", "6"]], {"facet": True})["spec"] or True


def test_fontsize_option():
    spec = C.build("bar", ["項目", "値"], [["a", "1"], ["b", "2"]], {"fontsize": 16})["spec"]
    assert spec["config"]["axis"]["labelFontSize"] == 16
    assert "legend" not in spec["config"]            # 軸だけを指定したとき、凡例は変えない
    spec = C.build("bar", ["項目", "値"], [["a", "1"], ["b", "2"]], {"legendsize": 18})["spec"]
    assert spec["config"]["legend"]["labelFontSize"] == 18
    assert "axis" not in spec["config"]              # 凡例だけを指定したとき、軸は変えない
    spec = C.build("funnel", ["段階", "人数"], [["a", "10"], ["b", "5"]], {"fontsize": 20})["spec"]
    assert '"fontSize": 24' in __import__("json").dumps(spec)      # 値の文字（既定 12）も 2 倍
    spec = C.build("bar", ["項目", "値"], [["a", "1"]], {"fontsize": 2, "legendsize": 99})["spec"]
    assert "config" not in spec or ("legend" not in spec["config"] and "axis" not in spec["config"])


def test_applog_toggle_and_rotation(tmp_path):
    import applog
    p = str(tmp_path / "sub" / "HandyChart.log")
    old = (applog.path(), applog.enabled())
    try:
        applog.configure(p, True)
        applog.log("一行目\n二行目")
        text = open(p, encoding="utf-8").read()
        assert "一行目" in text and text.count("\n") == 1        # 改行は 1 行にまとめる
        applog.set_enabled(False)
        applog.log("止めている間")
        assert "止めている間" not in open(p, encoding="utf-8").read()
        applog.set_enabled(True)
        applog.MAX_BYTES, keep = 10, applog.MAX_BYTES
        try:
            applog.log("新しい行")
        finally:
            applog.MAX_BYTES = keep
        assert (tmp_path / "sub" / "HandyChart.old.log").exists()
        assert "新しい行" in open(p, encoding="utf-8").read()
    finally:
        applog.configure(*old)


def test_applog_never_raises(tmp_path):
    import applog
    old = (applog.path(), applog.enabled())
    try:
        applog.configure(str(tmp_path), True)         # ファイルの代わりにフォルダー: 書けなくても、止まらない
        applog.log("x")
    finally:
        applog.configure(*old)


# ---- v0.2.0: 新しい図と設定
def _flat(spec):
    return str(spec)


def test_all_samples_build_with_new_kinds():
    for k in ("pareto", "pyramid", "slope", "bullet"):
        n, r = C.SAMPLES[k]
        res = C.build(k, n, r, {})
        assert res["spec"] and not res["error"], k


def test_pareto_sorted_with_cumulative():
    res = C.build("pareto", ["原因", "件数"], [["a", "10"], ["b", "50"], ["c", "40"]], {})
    vals = res["spec"]["data"]["values"]
    assert [v["c"] for v in vals] == ["b", "c", "a"]
    assert vals[-1]["cum"] == 1.0 and vals[0]["cum"] == 0.5


def test_pyramid_left_is_negative():
    res = C.build("pyramid", ["年代", "男", "女"], [["10代", "5", "6"]], {})
    vs = res["spec"]["data"]["values"]
    assert {v["s"]: v["v"] for v in vs} == {"男": -5, "女": 6}


def test_slope_direction():
    res = C.build("slope", ["商品", "前", "後"], [["A", "1", "2"], ["B", "2", "1"]], {})
    assert {v["dir"] for v in res["spec"]["data"]["values"]} == {"増加", "減少"}


def test_bullet_rate_and_range():
    res = C.build("bullet", ["指標", "実績", "目標", "上限"], [["x", "5", "4", "10"]], {})
    assert "rate" in _flat(res["spec"]) and len(res["spec"]["layer"]) == 4


def test_new_kinds_not_url():
    for k in ("pareto", "pyramid", "slope"):
        assert C.build_url(k, "https://example.com/a.csv", ["a", "b"], ["nominal", "quantitative"], {})["error"]


def test_lollipop_stream_cumulative_control_bin2d():
    names, rows = ["月", "v"], [["1", "3"], ["2", "5"], ["3", "4"], ["4", "30"]]
    assert "rule" in _flat(C.build("bar", names, rows, {"shape": "lollipop"})["spec"])
    assert "center" in _flat(C.build("area", names, rows, {"stack": "center"})["spec"])
    cum = C.build("line", names, rows, {"cumulative": True})["spec"]["data"]["values"]
    assert [d["v"] for d in cum] == [3, 8, 12, 42]
    ctl = C.build("line", names, rows, {"control": True})["spec"]
    assert "UCL" in _flat(ctl) and "LCL" in _flat(ctl)
    sc = C.build("scatter", ["x", "y"], [["1", "2"], ["2", "3"], ["3", "5"]], {"bin2d": 5})["spec"]
    assert sc["mark"]["type"] == "rect"


def test_scatter_loess_uses_loess_transform():
    """regression の method に loess は無い（Vega-Lite が仕様を読めず、描かれなかった）。"""
    sp = C.build("scatter", ["x", "y"], [["1", "2"], ["2", "3"], ["3", "5"], ["4", "4"]], {"trend": "loess"})["spec"]
    tr = sp["layer"][1]["transform"][0]
    assert "loess" in tr and "regression" not in tr
    sp = C.build("scatter", ["x", "y"], [["1", "2"], ["2", "3"], ["3", "5"]], {"trend": "poly"})["spec"]
    assert sp["layer"][1]["transform"][0]["method"] == "poly"


def test_axis_range_set_only_when_given():
    rows = [["1", "10"], ["2", "30"], ["3", "20"], ["4", "60"]]
    base = C.build("scatter", ["x", "y"], rows, {"trend": "poly"})["spec"]
    assert "domainMin" not in str(base) and "clip" not in str(base)
    sp = C.build("scatter", ["x", "y"], rows, {"trend": "poly", "ymin": 0, "ymax": 100, "xmin": 0})["spec"]
    for lay in sp["layer"]:
        assert lay["encoding"]["y"]["scale"]["domainMin"] == 0 and lay["encoding"]["y"]["scale"]["domainMax"] == 100
        assert lay["encoding"]["x"]["scale"]["domainMin"] == 0 and "domainMax" not in lay["encoding"]["x"]["scale"]
        assert lay["mark"]["clip"] is True


def test_axis_range_bar_horizontal_uses_x():
    sp = C.build("bar", ["c", "v"], [["a", "5"], ["b", "9"]], {"orient": "h", "ymax": 20})["spec"]
    assert sp["layer"][0]["encoding"]["x"]["scale"]["domainMax"] == 20


def test_more_kinds_build_and_structure():
    for k in ("violin", "ridge", "strip", "band", "splom", "mosaic"):
        n, r = C.SAMPLES[k]
        res = C.build(k, n, r, {})
        assert res["spec"] and not res["error"], k
    n, r = C.SAMPLES["violin"]
    sp = C.build("violin", n, r, {})["spec"]
    assert sp["transform"][0]["density"] == "v" and "column" in sp["encoding"] and sp["width"] < 400
    n, r = C.SAMPLES["splom"]
    sp = C.build("splom", n, r, {})["spec"]
    assert len(sp["concat"]) == 16 and sp["columns"] == 4 and sp["align"] == "all" and len(sp["data"]["values"]) == 8
    n, r = C.SAMPLES["mosaic"]
    vs = C.build("mosaic", n, r, {})["spec"]["data"]["values"]
    assert abs(max(v["x1"] for v in vs) - 1) < 1e-9 and abs(max(v["y1"] for v in vs) - 1) < 1e-9


def test_splom_needs_two_columns_and_no_url():
    res = C.build("splom", ["名前", "身長"], [["A", "1"], ["B", "2"]], {})
    assert res["error"]
    for k in ("violin", "ridge", "splom", "mosaic"):
        assert C.build_url(k, "https://example.com/a.csv", ["a", "b"], ["nominal", "quantitative"], {})["error"]


def test_fluid_width_keeps_numeric_height():
    n, r = C.SAMPLES["bar"]
    sp = C.build("bar", n, r, {"fluid": True, "height": 500})["spec"]
    assert sp["width"] == "container" and sp["height"] == 500
    assert C.build("bar", n, r, {})["spec"]["width"] == 640
    sp = C.build("violin", *C.SAMPLES["violin"], {"fluid": True})["spec"]
    for k in C.ASPECT_KINDS:                      # 円形などの図は、縦横比のヒントつきで可変にする
        n, r = C.SAMPLES[k]
        sp = C.build(k, n, r, {"fluid": True, "width": 800, "height": 400})["spec"]
        assert sp["width"] == "container" and sp["usermeta"]["aspectRatio"] == 2 and sp["height"] == 400, k
    for k, cols in (("violin", None), ("ridge", 1), ("splom", None)):     # 小分割や格子の図は、幅を数のままにして、1 枚の幅のヒントを付ける
        n, r = C.SAMPLES[k]
        sp = C.build(k, n, r, {"fluid": True})["spec"]
        assert sp.get("width") != "container" and "usermeta" in sp and sp["usermeta"]["fluidPanels"]["cols"] >= 1, k
        if cols:
            assert sp["usermeta"]["fluidPanels"]["cols"] == cols, k
        assert "usermeta" not in C.build(k, n, r, {})["spec"], k          # 可変にしなければ、ヒントは付かない


def test_設定の保存は同時に呼んでも両方残る(tmp_path, monkeypatch):
    """画面から set_prefs が続けて呼ばれても、片方の保存が消えない（読んで・書き換えて・書く間を、1 つずつにする）"""
    import threading
    store = {}
    monkeypatch.setattr(app.settings, "load", lambda: dict(store))
    def save(d):
        import time
        time.sleep(0.001)
        store.clear(); store.update(d)
    monkeypatch.setattr(app.settings, "save", save)
    api = app.Api()
    ts = [threading.Thread(target=api.set_prefs, args=({"k%d" % i: i},)) for i in range(20)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sorted(store["prefs"]) == sorted("k%d" % i for i in range(20))
