"""Handy Chart（Windows）: 表・CSV から、Vega-Lite のグラフを作る。

使い方:
    HandyChart.exe

画面は Edge の WebView2。グラフの仕様（JSON）を作る部分は chartspec.py（画面に依存しない）。
描画は、同梱の Vega-Lite（vendor/）。共通部品は handy_core（Handy Core）。
"""
import base64
import os
import sys
import threading

from handy_core import clipboard, dialogs, runtime

import applog
import chartspec as C
import winplace

APP_NAME = "Handy Chart"
APP_VERSION = "0.4.1"
APP_TITLE = "%s v%s" % (APP_NAME, APP_VERSION)
APP_DIR = "HandyChart"
REPO_URL = "https://github.com/prismpepe/handy-chart"
MAX_FILE = 20_000_000

settings = runtime.Settings(APP_DIR)
applog.configure(os.path.join(os.path.dirname(settings.path()), "HandyChart.log"), True)
VENDOR = {"vega": "vega.min.js", "vega-lite": "vega-lite.min.js", "vega-embed": "vega-embed.min.js"}


PROJECT_FORMAT = "HandyChart-input"      # 入力データのファイルの種別（ほかの JSON や、別のアプリのデータを読み込まない）
PROJECT_VERSION = 1


def parse_project(text):
    """入力データのファイル（JSON）を読む。戻り値は (データ, エラーの文)。種別の印と版を確かめる。"""
    import json
    try:
        data = json.loads(text)
    except ValueError:
        return None, "JSON として読めません（壊れているか、別のファイルです）"
    if not isinstance(data, dict) or data.get("format") != PROJECT_FORMAT:
        return None, "Handy Chart の入力データではありません（別の JSON ファイルです）"
    v = data.get("version")
    if not isinstance(v, int) or v < 1:
        return None, "入力データの版を読めません"
    if v > PROJECT_VERSION:
        return None, "新しい版の Handy Chart で保存したデータです（このアプリを更新してください）"
    if data.get("kind") not in C.KINDS or not isinstance(data.get("text", ""), str):
        return None, "入力データの中身を読めません（図の種類が分かりません）"
    return data, ""


def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def kinds_info():
    # 横長の表（棒・折れ線・面）は、画面には「項目」の列だけを役割として渡す。2 列目から先は、系列の列（何列でも）
    def roles_of(d):
        if not d.get("wide"):
            return d["roles"]
        return d["roles"][1:2] if d.get("matrix") else d["roles"][:1]       # 横長の表は、1 列目の役割だけ（ヒートマップは「縦」の列）
    return [{"key": k, "label": d["label"], "wide": bool(d.get("wide")), "matrix": bool(d.get("matrix")),
             "heads": d.get("heads") or [roles_of(d)[0][1] + "（1 列目）", "系列 "] if d.get("wide") else [],
             "roles": [{"key": r[0], "label": r[1], "required": bool(r[2]), "type": r[3]} for r in roles_of(d)],
             # URL のデータは、生データ（1 行に 1 件）を前提に、役割ごとに列を選ぶ。集計できる図の印も添える
             "url_roles": [{"key": r[0], "label": r[1], "required": bool(r[2]), "type": r[3]} for r in d["roles"]],
             "url_ok": k not in C.NO_URL_KINDS, "agg_ok": k in C.AGG_KINDS, "fluid_ok": k not in C.NO_FLUID_KINDS, "fluid_hint": "aspect" if k in C.ASPECT_KINDS else ("panel" if k in C.PANEL_KINDS else ""),
             "opts": C.DEFAULT_OPTS[k]} for k, d in C.KINDS.items()]


def analyze(text, delimiter=None):
    """取り込む表（CSV・貼り付け）の、列ごとの種類と、1 行目が見出しかの推測を返す。"""
    rows = C.parse_table(text, delimiter)
    if not rows:
        return {"rows": 0, "ncols": 0, "has_header": False, "names": [], "types": [], "sample": [], "delimiter": ""}
    n = max(len(r) for r in rows)
    rows = [r + [""] * (n - len(r)) for r in rows]
    header = _guess_header(rows)
    body = rows[1:] if header else rows
    names = rows[0] if header else ["列%d" % (i + 1) for i in range(n)]
    types = [C.column_type([r[i] for r in body]) for i in range(n)]
    return {"rows": len(body), "ncols": n, "has_header": header, "names": names, "types": types, "sample": body[:5],
            "delimiter": delimiter or C.sniff_delimiter(text)}


def _guess_header(rows):
    """1 行目が見出しか。1 行目に数値・日付が 1 つも無く、2 行目に有れば、見出し。"""
    if len(rows) < 2:
        return False

    def has_value(row):
        return any(C.parse_number(c) is not None or C.parse_date(c) for c in row if c)
    return not has_value(rows[0]) and has_value(rows[1])


def table_rows(text, delimiter=None, has_header=None):
    """取り込む表を、見出しと本体に分ける。戻り値は (見出し, 本体)。"""
    rows = C.parse_table(text, delimiter)
    if not rows:
        return [], []
    n = max(len(r) for r in rows)
    rows = [r + [""] * (n - len(r)) for r in rows]
    h = _guess_header(rows) if has_header is None else bool(has_header)
    return (rows[0], rows[1:]) if h else (["列%d" % (i + 1) for i in range(n)], rows)


_PREFS_LOCK = threading.Lock()


class Api:
    def __init__(self):
        self._window = None
        self._vendor = {}

    def get_info(self):
        return {"name": APP_NAME, "version": APP_VERSION, "repo": REPO_URL}

    def get_notices(self):
        try:
            with open(resource_path("THIRD_PARTY_NOTICES.md"), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return "THIRD_PARTY_NOTICES.md を読めませんでした。"

    def get_vendor(self, name):
        """Vega・Vega-Lite・vega-embed の本体。画面が、起動時に 1 度だけ取りに来る。"""
        if name not in VENDOR:
            return ""
        if name not in self._vendor:
            with open(resource_path("vendor/" + VENDOR[name]), encoding="utf-8") as f:
                self._vendor[name] = f.read()
        return self._vendor[name]

    def get_kinds(self):
        return {"kinds": kinds_info(), "schemes": C.SCHEMES,
                "samples": {k: {"names": v[0], "rows": v[1]} for k, v in C.SAMPLES.items()}}

    def get_prefs(self):
        return settings.load().get("prefs", {})

    def set_prefs(self, prefs):
        if isinstance(prefs, dict):
            with _PREFS_LOCK:                                         # 画面から続けて呼ばれても、片方の保存が消えないように（読んで・書き換えて・書く間を、1 つずつにする）
                data = settings.load()
                merged = dict(data.get("prefs", {}))
                merged.update({k: v for k, v in prefs.items() if isinstance(k, str) and isinstance(v, (str, int, bool))})
                data["prefs"] = merged
                settings.save(data)
            if "log" in prefs:
                applog.set_enabled(prefs["log"])
                if prefs["log"]:
                    applog.log("ログを、オンにしました")
        return True

    def log(self, msg):
        """画面（JavaScript）の記録を、ログへ書く。"""
        applog.log("画面: %s" % (msg,))
        return True

    def log_info(self):
        """ログの置き場所と、オンかどうか。"""
        return {"path": applog.path(), "on": applog.enabled()}

    def open_log_folder(self):
        p = applog.path()
        if p and os.path.isdir(os.path.dirname(p)):
            os.startfile(os.path.dirname(p))
            return True
        return False

    def build(self, kind, names, rows, opts):
        return C.build(kind, names or [], rows or [], opts or {})

    def analyze(self, text):
        return analyze(text or "")

    def table_rows(self, text, has_header=None):
        h, b = table_rows(text or "", None, has_header)
        return {"names": h, "rows": b}

    def open_table(self):
        """CSV・TSV・テキストを、ファイルから読む。戻り値は {path, text, encoding}（取り消しなら path が空）か {error}。"""
        path = dialogs.pick_data(None)
        if not path:
            return {"path": ""}
        return self.read_table(path)

    def read_table(self, path):
        try:
            if os.path.getsize(path) > MAX_FILE:
                return {"error": "大きすぎるファイルです（20MB まで）"}
            with open(path, "rb") as f:
                data = f.read()
        except OSError as e:
            return {"error": "読み込めませんでした: %s" % e}
        text, enc = C.decode_bytes(data)
        if path.lower().endswith(".json"):
            try:
                text = C.json_to_csv(text)
            except ValueError as e:
                return {"error": "JSON を読み取れませんでした: %s" % e}
        return {"path": path, "name": os.path.basename(path), "text": text, "encoding": enc}

    def json_text(self, text):
        """ドラッグされた JSON の中身を、取り込み用の CSV 文字にする。"""
        try:
            return {"text": C.json_to_csv(text)}
        except ValueError as e:
            return {"error": "JSON を読み取れませんでした: %s" % e}

    def fetch_csv(self, url):
        """URL の CSV を、列の確認用に読む（図のデータは、表へ取り込まず、URL のまま使う）。戻り値は {name, text, encoding} か {error}。"""
        import urllib.request
        url = str(url or "").strip()
        if not C.URL_RE.match(url):
            return {"error": "http:// か https:// で始まる URL を指定してください"}
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "HandyChart"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read(MAX_FILE + 1)
        except Exception as e:
            return {"error": "読み込めませんでした: %s" % e}
        if len(data) > MAX_FILE:
            return {"error": "大きすぎるファイルです（20MB まで）"}
        text, enc = C.decode_bytes(data)
        if C.url_format(url) == "json":
            try:
                text = C.json_to_csv(text)
            except ValueError as e:
                return {"error": "JSON を読み取れませんでした: %s" % e}
        return {"name": url.rsplit("/", 1)[-1] or url, "text": text, "encoding": enc}

    def build_url(self, kind, url, cols, coltypes, opts, groups=None):
        return C.build_url(kind, url, cols or [], coltypes or [], opts or {}, groups or [])

    def copy_text(self, text):
        try:
            clipboard.set_text(str(text))
            return True
        except Exception:
            return False

    def read_text(self):
        try:
            return clipboard.get_text() or ""
        except Exception:
            return ""

    def open_input(self):
        """入力データ（JSON）を、ファイルから読み込む。戻り値は {path, data}（取り消しなら path が空）か {error}。"""
        path = dialogs.pick_data(None)
        if not path:
            return {"path": ""}
        try:
            if os.path.getsize(path) > MAX_FILE:
                return {"error": "大きすぎるファイルです（20MB まで）"}
            with open(path, "r", encoding="utf-8-sig") as f:
                text = f.read()
        except (OSError, UnicodeDecodeError) as e:
            return {"error": "読み込めませんでした: %s" % e}
        data, err = parse_project(text)
        if err:
            return {"error": err}
        return {"path": path, "data": data}

    def save_text(self, kind, name, text):
        if kind not in ("svg", "json", "md"):
            return {"error": "知らない形式です"}
        path = dialogs.pick_save(None, name or ("chart." + kind), kind)
        if not path:
            return {"path": ""}
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(str(text))
        except OSError as e:
            return {"error": "保存できませんでした: %s" % e}
        return {"path": path}

    def save_bytes(self, kind, name, data_b64):
        if kind != "png":
            return {"error": "知らない形式です"}
        try:
            data = base64.b64decode(str(data_b64), validate=True)
        except (ValueError, TypeError):
            return {"error": "画像のデータを読めませんでした"}
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            return {"error": "PNG の画像ではありません"}
        path = dialogs.pick_save(None, name or "chart.png", "png")
        if not path:
            return {"path": ""}
        try:
            with open(path, "wb") as f:
                f.write(data)
        except OSError as e:
            return {"error": "保存できませんでした: %s" % e}
        return {"path": path}

    def open_external(self, url):
        return runtime.open_external(url)


def build_html():
    with open(resource_path("ui.html"), encoding="utf-8") as f:
        return f.read().replace("__APP_VERSION__", APP_VERSION).replace("__APP_NAME__", APP_NAME)


def main():
    runtime.set_dpi_mode()
    import webview
    geo = settings.load().get("window") or {}
    place = winplace.initial_placement(geo)
    applog.configure(applog.path(), settings.load().get("prefs", {}).get("log", True) is not False)
    applog.log("起動: %s / Python %s / %s / %s" % (APP_TITLE, sys.version.split()[0], sys.platform, sys.executable))
    sys.excepthook = lambda t, v, tb: applog.log("未処理の例外: %s: %s" % (t.__name__, v))
    api = Api()
    window = webview.create_window(APP_TITLE, html=build_html(), js_api=api, min_size=(900, 560), **place)
    api._window = window
    window.events.loaded += lambda: (applog.log("画面を読み込みました"), winplace.restore(window, geo), applog.log("ウィンドウの位置と大きさを戻しました: %s" % (geo,)))
    window.events.closing += lambda: (applog.log("終了します"), winplace.save(window, settings))
    try:
        webview.start()
    except Exception as e:
        applog.log("webview.start が失敗: %s: %s" % (type(e).__name__, e))
        raise


if __name__ == "__main__":
    main()
