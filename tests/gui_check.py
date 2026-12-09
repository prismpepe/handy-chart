"""実際の画面（Edge WebView2 と Vega-Lite）で、グラフが描けるかを確かめる。

    ..\HandyDiagram\.venv\Scripts\python tests\gui_check.py

設定の置き場所は一時フォルダーへ向ける（利用者の設定を書き換えない）。
"""
import json
import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, '.')
os.environ['APPDATA'] = tempfile.mkdtemp(prefix='hc_appdata_')
import webview
import handy_chart as app
import handy_core.nodialog  # noqa: F401  OS のダイアログを出さない

api = app.Api()
w = webview.create_window('t', html=app.build_html(), js_api=api, width=1280, height=820, x=20, y=20)
api._window = w
results = []


def js(code):
    return w.evaluate_js(code)


def check(name, got, want):
    ok = got == want
    results.append(ok)
    print(('OK ' if ok else 'NG ') + name + ('' if ok else '\n    実際: %r\n    期待: %r' % (got, want)), flush=True)


def wait(code, timeout=30):
    t = time.time()
    while time.time() - t < timeout:
        try:
            if js(code):
                return True
        except Exception:
            pass
        time.sleep(.2)
    return False


def tab(k):
    js("document.querySelector('#tabs .tab[data-k=\"%s\"]').click(); null" % k)


def drawn(n=1):
    return wait("document.querySelectorAll('#chart svg').length >= 1 && !document.getElementById('perr').textContent", 20)


def drive():
    time.sleep(4)
    check("起動すると、棒グラフのサンプルが描かれる", drawn(), True)
    check("見出し（月・売上・店舗）が軸と凡例に出る", [t in js("document.getElementById('chart').textContent") for t in ('売上', '店舗', '東京', '大阪')], [True] * 4)
    for k in ('bar', 'line', 'area', 'scatter', 'pie', 'histogram', 'boxplot', 'heatmap'):
        tab(k); time.sleep(.6)
        ok = drawn()
        err = js("document.getElementById('perr').textContent")
        check("%s: サンプルが描かれる（エラー無し）" % k, [ok, err], [True, ''])
        check("%s: 仕様の JSON が出る" % k, js("JSON.parse(document.getElementById('spec').value).$schema.indexOf('vega-lite') > 0"), True)
    tab('bar'); time.sleep(.5)
    # 設定が効く
    js("var o = document.getElementById('opt_orient'); o.value = 'h'; o.dispatchEvent(new Event('change')); null"); time.sleep(.8)
    check("棒グラフ: 向きを横にすると、仕様が変わる", js("JSON.parse(document.getElementById('spec').value).layer[0].encoding.y.field"), 'c')
    js("var o = document.getElementById('opt_title'); o.value = '月別売上'; o.dispatchEvent(new Event('input')); null"); time.sleep(.8)
    check("表題が図に出る", '月別売上' in js("document.getElementById('chart').textContent"), True)
    # 表を編集する
    js("var i = document.querySelector('#grid input[data-r=\"0\"][data-c=\"1\"]'); i.value = '999'; i.dispatchEvent(new Event('input', {bubbles: true})); null"); time.sleep(.8)
    check("セルを直すと、仕様のデータに反映される", js("JSON.parse(document.getElementById('spec').value).data.values[0].v"), 999)
    check("元に戻す（Ctrl+Z 相当）で戻る", [js("st().undo.length === 0"), ], [True])   # 入力の途中は、まとめて 1 回
    time.sleep(1.4)
    js("undo(-1); null"); time.sleep(.8)
    check("元に戻すと、120 に戻る", js("JSON.parse(document.getElementById('spec').value).data.values[0].v"), 120)
    # CSV の取り込み
    tab('pie'); time.sleep(.5)
    js("openImport('部署,人数,メモ\\n営業,12,a\\n開発,20,b\\n総務,5,c', 'テスト', false); null"); time.sleep(1.2)
    check("取り込み: 列が読まれ、項目＝ことば・値＝数が既定で選ばれる", [js("document.getElementById('impInfo').textContent"), js("[...document.querySelectorAll('#impMap select')].map(s => s.value).join(',')")], ['3 行・3 列を読み取りました。', '0,1'])
    js("document.getElementById('impOk').click(); null"); time.sleep(1)
    check("取り込み: 表に入り、見出しが軸の題になる", [js("st().names.join(',')"), js("st().grid.length"), '部署' in js("document.getElementById('chart').textContent")], ['部署,人数', 3, True])
    # 数値でない行は警告
    js("var i = document.querySelector('#grid input[data-r=\"0\"][data-c=\"1\"]'); i.value = 'あ'; i.dispatchEvent(new Event('input', {bubbles: true})); null"); time.sleep(.8)
    check("数値でない行は、警告に出る", js("document.querySelectorAll('#warns .w').length"), 1)
    # PNG / SVG が作れる
    tab('line'); time.sleep(.5); drawn()
    js("window.__r = null; (async () => { window.__r = [(await view.toImageURL('png', 2)).startsWith('data:image/png'), (await view.toSVG()).startsWith('<svg')]; })(); null")
    wait("window.__r !== null", 15)
    check("PNG と SVG を作れる", js("window.__r"), [True, True])
    check("起動時の保存ボタンは押せる", js("document.getElementById('btnPng').disabled"), False)
    print('RESULT %d / %d' % (sum(results), len(results)), flush=True)
    w.destroy()


threading.Thread(target=drive, daemon=True).start()
webview.start()
