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


KINDS_ALL = ('bar', 'combo', 'line', 'area', 'scatter', 'pie', 'histogram', 'boxplot', 'heatmap', 'candle', 'waterfall', 'errorbar', 'dumbbell', 'polar', 'funnel', 'gantt', 'parallel', 'bump', 'calendar', 'radar', 'pareto', 'pyramid', 'slope', 'bullet', 'violin', 'ridge', 'strip', 'band', 'splom', 'mosaic')


def drive():
    time.sleep(4)
    check("起動すると、棒グラフのサンプルが描かれる", drawn(), True)
    check("見出し（月・東京・大阪）が、軸の題と、系列の名前（凡例）に出る", [t in js("document.getElementById('chart').textContent") for t in ('月', '系列', '東京', '大阪')], [True] * 4)
    for k in ('bar', 'combo', 'line', 'area', 'scatter', 'pie', 'histogram', 'boxplot', 'heatmap', 'candle', 'waterfall', 'errorbar', 'dumbbell', 'polar', 'funnel', 'gantt', 'parallel', 'bump', 'calendar', 'radar', 'pareto', 'pyramid', 'slope', 'bullet', 'violin', 'ridge', 'strip', 'band', 'splom', 'mosaic'):
        tab(k); time.sleep(.6)
        ok = drawn()
        err = js("document.getElementById('perr').textContent")
        check("%s: サンプルが描かれる（エラー無し）" % k, [ok, err], [True, ''])
        check("%s: 仕様の JSON が出る" % k, js("JSON.parse(document.getElementById('code').value).$schema.indexOf('vega-lite') > 0"), True)
    for k in KINDS_ALL:
        if k in ('splom', 'violin', 'ridge'):
            continue
        tab(k); time.sleep(.5)
        js("var o = document.getElementById('opt_width'); o.value = '900'; o.dispatchEvent(new Event('input')); var q = document.getElementById('opt_height'); q.value = '500'; q.dispatchEvent(new Event('input')); null"); time.sleep(.9)
        check("%s: 幅・高さを変えると、コードにも、画面の図にも反映される" % k, js("(() => { const c = JSON.parse(document.getElementById('code').value); const s = document.querySelector('#chart svg'); return [c.width + 'x' + c.height, Math.round(s.getBoundingClientRect().width) + 'x' + Math.round(s.getBoundingClientRect().height)].join('|'); })()"), '900x500|900x500')
        js("document.getElementById('sizeReset').click(); null"); time.sleep(.3)
    for k in KINDS_ALL:
        tab(k); time.sleep(.5)
        if k in ('splom', 'violin', 'ridge') or not js("!!document.getElementById('opt_fluid')"):
            continue
        js("var o = document.getElementById('opt_fluid'); o.checked = true; o.dispatchEvent(new Event('change')); null"); time.sleep(.9)
        ext = js("(() => { const s = document.querySelector('#chart svg'), r = s.getBoundingClientRect(); let lo = 1e9, hi = -1e9; s.querySelectorAll('.mark-rect path, .mark-arc path, .mark-symbol path, .mark-line path, .mark-area path, .mark-rule line, .mark-rect rect, .mark-bar path').forEach(e => { const b = e.getBoundingClientRect(); if (b.width + b.height > 0) { lo = Math.min(lo, b.left); hi = Math.max(hi, b.right); } }); return Math.round((hi - lo)) + '/' + Math.round(r.width); })()")
        a_, b_ = [int(x) for x in ext.split("/")]
        check("%s: 横幅を可変にすると、図が枠の幅いっぱいに広がる" % k, a_ >= 0.6 * b_, True)
        js("document.getElementById('sizeReset').click(); null"); time.sleep(.3)
    for k in ('pie', 'polar', 'radar', 'slope'):
        tab(k); time.sleep(.6)
        js("var o = document.getElementById('opt_fluid'); o.checked = true; o.dispatchEvent(new Event('change')); null"); time.sleep(1.0)
        check("%s: 横幅を可変にすると、枠の幅いっぱいに広がり、縦横比（640:380）を保つ" % k, js("(() => { const r = document.querySelector('#chart svg').getBoundingClientRect(), c = document.getElementById('chart').clientWidth; return Math.abs(r.width - c) < 6 && Math.abs(r.width / r.height - 640 / 380) < 0.05; })()"), True)
        js("document.getElementById('sizeReset').click(); null"); time.sleep(.3)
    for k in ('violin', 'ridge', 'splom'):
        tab(k); time.sleep(.6)
        js("var o = document.getElementById('opt_fluid'); o.checked = true; o.dispatchEvent(new Event('change')); null"); time.sleep(1.6)
        check("%s: 横幅を可変にすると、1 枚の幅が決まり、図が枠の幅いっぱいに広がる（はみ出さない）" % k, js("(() => { const r = document.querySelector('#chart svg').getBoundingClientRect(), e = document.getElementById('chart'); return Math.abs(r.width - e.clientWidth) < 8 && e.scrollWidth <= e.clientWidth + 2; })()"), True)
        check("%s: コードの幅は数のままで、ヒント（fluidPanels）が付く" % k, js("(() => { const c = JSON.parse(document.getElementById('code').value); return typeof c.width !== 'string' && !!(c.usermeta && c.usermeta.fluidPanels); })()"), True)
        js("document.getElementById('sizeReset').click(); null"); time.sleep(.3)
    tab('bar'); time.sleep(.5)
    js("var o = document.getElementById('opt_fluid'); o.checked = true; o.dispatchEvent(new Event('change')); null"); time.sleep(1)
    check("横幅を可変にすると、コードの width が container になり、高さは数のまま。幅の欄は使えない", js("(() => { const c = JSON.parse(document.getElementById('code').value); return [c.width, c.height, document.getElementById('opt_width').disabled].join('|'); })()"), 'container|380|true')
    check("横幅を可変にしても、PNG を書き出せる状態（図が描かれている）", drawn(), True)
    check("横幅を可変にすると、画面の図が、枠の幅いっぱいに広がる", js("(() => { const s = document.querySelector('#chart svg').getBoundingClientRect().width, c = document.getElementById('chart').getBoundingClientRect().width; return s > 700 && Math.abs(s - c) < 40; })()"), True)
    js("window.__w = null; withExportView(function(v){ return v.toSVG(); }).then(function(x){ var m = /width=\"(\\d+)\"/.exec(x); window.__w = m ? +m[1] : -1; }); null")
    wait("window.__w !== null", 15)
    check("横幅が可変でも、SVG・PNG に書き出すときは、数の幅（640）になる", js("window.__w"), 640)
    js("document.getElementById('sizeReset').click(); null"); time.sleep(.5)
    check("「既定の大きさに戻す」で、可変も解除される", js("[JSON.parse(document.getElementById('code').value).width, document.getElementById('opt_fluid').checked].join('|')"), '640|false')
    check("可変を外すと、画面の図は、指定の大きさ（640 × 380）で描かれる", js("(() => { const r = document.querySelector('#chart svg').getBoundingClientRect(); return Math.round(r.width) + 'x' + Math.round(r.height); })()"), '640x380')
    tab('splom'); time.sleep(.8)
    check("散布図行列: 高さの欄は無い（効かないので）。幅は有る", js("[!!document.getElementById('opt_height'), !!document.getElementById('opt_width')]"), [False, True])
    tab('bar'); time.sleep(.5)
    # 設定が効く
    js("var o = document.getElementById('opt_orient'); o.value = 'h'; o.dispatchEvent(new Event('change')); null"); time.sleep(.8)
    check("棒グラフ: 向きを横にすると、仕様が変わる", js("JSON.parse(document.getElementById('code').value).layer[0].encoding.y.field"), 'c')
    js("var o = document.getElementById('opt_title'); o.value = '月別売上'; o.dispatchEvent(new Event('input')); null"); time.sleep(.8)
    check("表題が図に出る", '月別売上' in js("document.getElementById('chart').textContent"), True)
    # 表を編集する（1 行目は見出しなので、データは 1 行目から）
    js("var i = document.querySelector('#grid input[data-r=\"1\"][data-c=\"1\"]'); i.value = '999'; i.dispatchEvent(new Event('input', {bubbles: true})); null"); time.sleep(.8)
    check("セルを直すと、仕様のデータに反映される", js("JSON.parse(document.getElementById('code').value).data.values[0].v"), 999)
    js("undoStep(-1); null"); time.sleep(.8)
    check("元に戻すと、120 に戻る", js("JSON.parse(document.getElementById('code').value).data.values[0].v"), 120)
    js("undoStep(1); null"); time.sleep(.5)
    check("やり直すと、999", js("JSON.parse(document.getElementById('code').value).data.values[0].v"), 999)
    js("undoStep(-1); null"); time.sleep(.5)
    # 見出し行
    js("var o = document.getElementById('opt_orient'); o.value = 'v'; o.dispatchEvent(new Event('change')); null"); time.sleep(.8)
    check("1 行目は見出し: 見出しの文字が軸の題になり、系列の名前になる", [js("JSON.parse(document.getElementById('code').value).layer[0].encoding.x.title"), js("[...new Set(JSON.parse(document.getElementById('code').value).data.values.map(d => d.s))].join(',')")], ['月', '東京,大阪'])
    js("var h = document.getElementById('hasHeader'); h.checked = false; h.dispatchEvent(new Event('change')); null"); time.sleep(.8)
    check("見出しにしないと、題は役割の名前になり、見出し行もデータになる", [js("JSON.parse(document.getElementById('code').value).layer[0].encoding.y.title"), js("JSON.parse(document.getElementById('code').value).data.values.length")], ['値', 6])
    js("var h = document.getElementById('hasHeader'); h.checked = true; h.dispatchEvent(new Event('change')); null"); time.sleep(.5)
    # 行の操作
    js("selectGridRows(1, 2); rowDuplicate(rowTable); null"); time.sleep(.6)
    check("行の複製: 選んだ 2 行が、すぐ下に複製される", [js("grid.length"), js("grid[3].join('|') === grid[1].join('|')")], [6, True])
    js("undoStep(-1); null"); time.sleep(.4)
    check("行の複製を、元に戻せる", js("grid.length"), 4)
    js("selectGridRows(2, 2); rowMove(rowTable, -1); null"); time.sleep(.4)
    check("行の移動: 上へ動く", js("grid[1][0]"), '2月')
    js("undoStep(-1); selectGridRows(1, 1); rowDelete(rowTable); null"); time.sleep(.4)
    check("行の削除", js("grid.length"), 3)
    js("undoStep(-1); null"); time.sleep(.3)
    js("selectGridRows(1, 1); rowInsert(rowTable); null"); time.sleep(.3)
    check("行の挿入: 選んだ行の上に、空の行が入る", [js("grid.length"), js("grid[1].join('') === ''")], [5, True])
    js("undoStep(-1); null"); time.sleep(.3)
    # セルの範囲
    js("setCellSel({r0: 1, c0: 0, r1: 2, c1: 1}); cellClear(); null"); time.sleep(.5)
    check("セルの範囲を消せる", [js("grid[1][0] + grid[1][1] + grid[2][0]")], [''])
    js("undoStep(-1); null"); time.sleep(.3)
    check("範囲の消去を、元に戻せる", js("grid[1][0]"), '1月')
    # 行の右クリックメニュー
    js("document.querySelector('#grid tbody tr[data-r=\"1\"] th.rn').dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, clientX: 90, clientY: 200})); null"); time.sleep(.8)
    check("行番号の右クリックで、行のメニューが出る", js("[...document.querySelectorAll('#ctxMenu .it span:first-child')].map(e => e.textContent).filter(t => t.length < 9).slice(0, 12).join(',')"), '1 行を選択中,コピー,切り取り,挿入して貼り付け,行を挿入,行を複製,行を削除,上へ移動,下へ移動,元に戻す,やり直す')
    js("hideCtxMenu(); null")
    # テーマ
    js("var t = document.getElementById('theme'); t.value = 'dark'; t.dispatchEvent(new Event('change')); null"); time.sleep(2)
    check("テーマ: コードに config が書き込まれ、図に反映される", [js("'config' in JSON.parse(document.getElementById('code').value)"), drawn()], [True, True])
    js("var t = document.getElementById('theme'); t.value = ''; t.dispatchEvent(new Event('change')); null"); time.sleep(1.2)
    check("テーマを既定に戻すと、config が無くなる", js("'config' in JSON.parse(document.getElementById('code').value)"), False)
    # Markdown
    check("Markdown 用の文字は、```vega-lite で囲まれる", [js("mdText().startsWith('```vega-lite\\n')"), js("mdText().trimEnd().endsWith('```')")], [True, True])
    # 横長の表: 系列の列を足すと、系列が増える（列は何列でも）
    js("var i = document.querySelector('#grid input[data-r=\"0\"][data-c=\"3\"]'); i.value = '名古屋'; i.dispatchEvent(new Event('input', {bubbles: true})); var j = document.querySelector('#grid input[data-r=\"1\"][data-c=\"3\"]'); j.value = '70'; j.dispatchEvent(new Event('input', {bubbles: true})); null"); time.sleep(1)
    check("系列の列を足せる（右に空の列が添えられ、系列が 3 つになる）", [js("[...new Set(JSON.parse(document.getElementById('code').value).data.values.map(d => d.s))].join(',')"), js("document.querySelectorAll('#grid thead th').length")], ['東京,大阪,名古屋', 6])
    js("undoStep(-1); undoStep(-1); null"); time.sleep(.6)
    # Markdown に貼ったとき、高さが内容で決まる場所でも、図が伸び続けない
    check("コードの大きさは数（container ではない）", js("(() => { const s = JSON.parse(document.getElementById('code').value); return [s.width, s.height].join(','); })()"), '640,380')
    js("window.__h = null; (async () => { const d = document.createElement('div'); d.id = '__md'; document.body.appendChild(d); await vegaEmbed(d, JSON.parse(document.getElementById('code').value), {actions: false, renderer: 'svg'}); const h1 = d.getBoundingClientRect().height; await new Promise(r => setTimeout(r, 1500)); window.__h = [Math.round(h1), Math.round(d.getBoundingClientRect().height)]; d.remove(); })(); null")
    wait("window.__h !== null", 15)
    h = js("window.__h")
    check("自動の高さの入れ物に貼っても、高さが決まっていて伸びない", [h[0] == h[1], 300 < h[0] < 600], [True, True])
    check("幅・高さの欄には、既定の値（640・380）が入っている（空欄から増減して、最小値へ飛ばない）", js("document.getElementById('opt_width').value + '|' + document.getElementById('opt_height').value"), '640|380')
    js("var o = document.getElementById('opt_width'); o.value = '900'; o.dispatchEvent(new Event('input')); null"); time.sleep(1)
    check("幅の設定が、コードに反映される", js("JSON.parse(document.getElementById('code').value).width"), 900)
    js("var o = document.getElementById('opt_height'); o.value = '500'; o.dispatchEvent(new Event('input')); null"); time.sleep(.8)
    check("幅・高さを変えられる", js("(() => { const c = JSON.parse(document.getElementById('code').value); return c.width + 'x' + c.height; })()"), '900x500')
    js("document.getElementById('sizeReset').click(); null"); time.sleep(.8)
    check("「既定の大きさに戻す」で、640 × 380 に戻り、入力欄も既定の値になる", js("(() => { const c = JSON.parse(document.getElementById('code').value); return [c.width + 'x' + c.height, document.getElementById('opt_width').value + document.getElementById('opt_height').value].join('|'); })()"), '640x380|640380')
    # コード欄との境界をドラッグして高さを変える
    h0 = js("Math.round(document.getElementById('code').getBoundingClientRect().height)")
    js("(() => { const sp = document.getElementById('vsplit'), y = sp.getBoundingClientRect().top; sp.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true, pointerId: 1})); sp.dispatchEvent(new PointerEvent('pointermove', {bubbles: true, pointerId: 1, clientY: y - 100})); sp.dispatchEvent(new PointerEvent('pointerup', {bubbles: true, pointerId: 1})); })(); null"); time.sleep(.4)
    h1 = js("Math.round(document.getElementById('code').getBoundingClientRect().height)")
    check("境界のドラッグで、コード欄が高くなる", h1 > h0 + 50, True)
    js("document.getElementById('vsplit').dispatchEvent(new MouseEvent('dblclick', {bubbles: true})); null"); time.sleep(.3)
    check("ダブルクリックで、元の高さ（200）に戻る", js("Math.round(document.getElementById('code').getBoundingClientRect().height)"), 200)
    # 「表をコピー」は、列の名前を 1 行目につけて、全行をコピーする（見出し付きの別ボタンは無い）
    check("「表をコピーする」は表の上（取り込み系の並び）にあり、下の編集系には無い", js("(() => { const w = document.getElementById('gridwrap'), b = document.getElementById('btnCopyTable'); return [b.textContent, b.compareDocumentPosition(w) & 4 ? 'above' : 'x'].join('|'); })()"), '表をコピーする|above')
    check("「見出し付きでコピー」のボタンは無い", js("document.getElementById('btnCopyHead') === null"), True)
    js("window.__c = null; window.__orig = window.pywebview.api.copy_text; window.pywebview.api.copy_text = async t => { window.__c = t; return true; }; document.getElementById('btnCopyTable').click(); null"); time.sleep(.6)
    js("window.pywebview.api.copy_text = window.__orig; null")
    check("表のコピーは、列の名前（項目（1 列目）／系列 1／系列 2）が 1 行目で、そのあとに全行（見出し行も）", js("window.__c.split(String.fromCharCode(10)).slice(0, 3).join('/')"), '項目（1 列目）'+chr(9)+'系列 1'+chr(9)+'系列 2/月'+chr(9)+'東京'+chr(9)+'大阪/1月'+chr(9)+'120'+chr(9)+'90')
    # 入力の保存・読み込み（Python 側と同じ形で往復）
    js("window.__d = {format: 'HandyChart-input', version: 1, kind: 'bar', text: cur().txt, hasHeader: cur().hasHeader, opts: cur().opts}; null")
    check("入力のデータを、Python 側が読める", app.parse_project(json.dumps(json.loads(js("JSON.stringify(window.__d)"))))[1], '')
    # CSV の取り込み（見出しあり）
    tab('pie'); time.sleep(.5)
    csv_text = "部署,人数,メモ\n営業,12,a\n開発,20,b\n総務,5,c"
    js("openImport(%s, 'テスト', false); null" % json.dumps(csv_text, ensure_ascii=False)); time.sleep(1.2)
    check("取り込み: 列が読まれ、項目＝ことば・値＝数が既定で選ばれる", [js("document.getElementById('impInfo').textContent"), js("[...document.querySelectorAll('#impMap select')].map(s => s.value).join(',')")], ['3 行・3 列を読み取りました。', '0,1'])
    js("document.getElementById('impOk').click(); null"); time.sleep(1)
    check("取り込み: 見出し行つきで表に入る", [js("cur().txt"), js("cur().hasHeader"), '部署' in js("document.getElementById('chart').textContent")], ['部署\t人数\n営業\t12\n開発\t20\n総務\t5', True, True])
    # 複合（棒＋折れ線）: 系列ごとに棒か線かを選び、線を右の軸にできる
    tab('combo'); time.sleep(.8)
    check("複合: 既定は、1 つ目の系列が棒・残りが線で、図に棒と線の両方が出る", [js("JSON.parse(document.getElementById('code').value).layer.map(l => l.mark.type).join(',')"), js("document.querySelectorAll('#chart svg .mark-rect, #chart svg .mark-line').length > 0")], ['bar,line', True])
    check("複合: 系列ごとの選択（棒／線）が出る", js("[...document.querySelectorAll('#seriesTypes select')].map(s => s.value).join(',')"), 'bar,line')
    js("var s = document.getElementById('mark_1'); s.value = 'line'; s.dispatchEvent(new Event('change')); var t = document.getElementById('mark_2'); t.value = 'bar'; t.dispatchEvent(new Event('change')); null"); time.sleep(1)
    check("複合: 系列の棒／線を入れ替えられる", js("JSON.parse(document.getElementById('code').value).layer.map(l => l.transform[0].filter.oneOf.join()).join('/')"), '目標/売上')
    js("var d = document.getElementById('opt_dual'); d.checked = true; d.dispatchEvent(new Event('change')); null"); time.sleep(1)
    check("複合: 線を右の軸にすると、別の目盛りになる", [js("JSON.parse(document.getElementById('code').value).resolve.scale.y"), drawn()], ['independent', True])
    tab('bar'); time.sleep(.4)
    check("複合以外では、系列ごとの選択は出ない", js("document.getElementById('seriesTypes') === null"), True)
    # 横長の表（棒グラフ）の取り込み: 項目の列を選び、系列の列に印を付ける
    tab('bar'); time.sleep(.5)
    NL, TB = chr(10), chr(9)
    csv2 = NL.join(["月,売上,利益,メモ", "1月,120,30,a", "2月,150,45,b"])
    js("openImport(%s, 'テスト', false); null" % json.dumps(csv2, ensure_ascii=False)); time.sleep(1.2)
    check("横長の取り込み: 数の列（売上・利益）に、系列の印が付く", js("[...document.querySelectorAll('#impMap input[type=checkbox]')].map(c => c.checked).join(',')"), 'false,true,true,false')
    js("document.getElementById('impOk').click(); null"); time.sleep(1)
    check("横長の取り込み: 項目＋系列 2 列が、見出し行つきで表に入る", [js("cur().txt"), js("cur().hasHeader")], [NL.join([TB.join(["月", "売上", "利益"]), TB.join(["1月", "120", "30"]), TB.join(["2月", "150", "45"])]), True])
    tab('pie'); time.sleep(.5)
    # ヒートマップ: クロス集計の形（1 列目が縦の項目、1 行目が横の項目）
    tab('heatmap'); time.sleep(.8)
    check("ヒートマップ: 表の列名は「縦の項目（1 列目）／横の項目 1…」", js("[...document.querySelectorAll('#grid thead th[data-c], #grid thead th')].slice(1, 4).map(t => t.textContent).join('/')"), '縦の項目（1 列目）/横の項目 1/横の項目 2')
    check("ヒートマップ: マス（5 行 × 3 列 = 15）が値になり、図に出る", [js("JSON.parse(document.getElementById('code').value).data.values.length"), drawn()], [15, True])
    tab('pie'); time.sleep(.5)
    # 基準線・近似線など、設定の追加
    tab('bar'); time.sleep(.5)
    js("var o = document.getElementById('opt_refline'); o.value = '140'; o.dispatchEvent(new Event('input')); var n = document.getElementById('opt_reflabel'); n.value = '目標'; n.dispatchEvent(new Event('input')); null"); time.sleep(1)
    check("棒グラフに、基準線（点線と名前）を引ける", [js("JSON.parse(document.getElementById('code').value).layer.map(l => l.mark.type).join(',')"), '目標' in js("document.getElementById('chart').textContent")], ['bar,rule,text', True])
    js("var o = document.getElementById('opt_refline'); o.value = ''; o.dispatchEvent(new Event('input')); null"); time.sleep(.5)
    tab('scatter'); time.sleep(.5)
    js("var o = document.getElementById('opt_trend'); o.value = 'linear'; o.dispatchEvent(new Event('change')); null"); time.sleep(1.2)
    check("散布図に、近似線（直線）を重ねられる", [js("JSON.parse(document.getElementById('code').value).layer[1].transform[0].method"), drawn()], ['linear', True])
    ticks = "Array.from(document.querySelectorAll('#chart svg .role-axis-label text')).map(function(t){return parseFloat(t.textContent.replace('\\u2212', '-'))}).filter(function(v){return !isNaN(v)})"
    js("var o = document.getElementById('opt_trend'); o.value = 'poly'; o.dispatchEvent(new Event('change')); null"); time.sleep(1.0)
    js("var o = document.getElementById('opt_ymin'); o.value = '-100'; o.dispatchEvent(new Event('input')); var q = document.getElementById('opt_ymax'); q.value = '300'; q.dispatchEvent(new Event('input')); null"); time.sleep(1.5)
    check("散布図: 縦軸の最小・最大を決めると、目盛りがその範囲になる（描ける）", [drawn(), js("(function(){var a=" + ticks + "; return a.indexOf(-100)>=0 && a.indexOf(300)>=0})()")], [True, True])
    js("var o = document.getElementById('opt_ymin'); o.value = ''; o.dispatchEvent(new Event('input')); var q = document.getElementById('opt_ymax'); q.value = ''; q.dispatchEvent(new Event('input')); null"); time.sleep(1.0)
    for tr in ('loess', 'poly'):
        js("var o = document.getElementById('opt_trend'); o.value = '%s'; o.dispatchEvent(new Event('change')); null" % tr); time.sleep(1.2)
        check("散布図に、近似線（%s）を重ねて、描ける" % tr, [drawn(), js("document.getElementById('perr').textContent"), js("document.querySelectorAll('#chart svg .mark-line path').length > 0")], [True, '', True])
    js("var o = document.getElementById('opt_trend'); o.value = 'none'; o.dispatchEvent(new Event('change')); null"); time.sleep(.5)
    # 小分割（系列ごとに小さな図）と、年ごとに段を分けるカレンダー
    tab('bar'); time.sleep(.5)
    js("var o = document.getElementById('opt_facet'); o.checked = true; o.dispatchEvent(new Event('change')); null"); time.sleep(1.5)
    check("棒グラフの小分割: 系列ごとに分かれ、エラーなく描かれる", [js("'facet' in JSON.parse(document.getElementById('code').value)"), js("document.getElementById('perr').textContent"), drawn()], [True, '', True])
    js("var o = document.getElementById('opt_facet'); o.checked = false; o.dispatchEvent(new Event('change')); null"); time.sleep(.6)
    tab('calendar'); time.sleep(.5)
    js("setText(%s); refresh(); null" % json.dumps("日付"+chr(9)+"件数"+chr(10)+"2025-03-01"+chr(9)+"2"+chr(10)+"2026-01-05"+chr(9)+"3")); time.sleep(1.5)
    check("カレンダー: 複数年は年ごとに段が分かれ、エラーなく描かれる", [js("'facet' in JSON.parse(document.getElementById('code').value)"), js("document.getElementById('perr').textContent"), drawn()], [True, '', True])
    tab('waterfall'); time.sleep(.8)
    check("ウォーターフォール: 期首から期末まで、累計でつながる（6 本の棒）", [js("JSON.parse(document.getElementById('code').value).data.values.map(d => d.end).join(',')"), drawn()], ['100,140,115,100,110,110', True])
    tab('pie'); time.sleep(.5)
    # サンプルボタン（表に戻る）
    tab('pie'); time.sleep(.5)
    js("var b = document.getElementById('btnClear'); b.click(); null"); time.sleep(.5)
    js("document.getElementById('btnSample').click(); null"); time.sleep(1)
    check("「サンプルを入れる」で、表にサンプルが入り、図が描かれる", [js("grid.length"), drawn()], [5, True])
    # 文字の大きさ: 設定すると、描かれた凡例の文字が大きくなる
    tab('bar'); time.sleep(.5)
    js("var f = document.getElementById('opt_fontsize'); f.value = '20'; f.dispatchEvent(new Event('input')); null"); time.sleep(1.5)
    check("文字の大きさを 20 にすると、軸の文字が 20px で描かれる", [drawn(), js("(function(){var t=document.querySelector('#chart svg .role-axis-label text'); return t ? Math.round(parseFloat(t.getAttribute('font-size'))) : -1})()")], [True, 20])
    js("var f = document.getElementById('opt_fontsize'); f.value = '10'; f.dispatchEvent(new Event('input')); null"); time.sleep(.5)
    check("文字の大きさ: 欄は既定の 10 から始まり、10 に戻すと指定なしになる", [js("document.getElementById('opt_fontsize').value"), js("JSON.parse(document.getElementById('code').value).config") is None or 'axis' not in (js("JSON.parse(document.getElementById('code').value).config") or {})], ['10', True])
    # 凡例の大きさは、軸とは別に決まる
    tab('pie'); time.sleep(.5)
    js("var f = document.getElementById('opt_legendsize'); f.value = '18'; f.dispatchEvent(new Event('input')); null"); time.sleep(1.5)
    check("凡例の文字の大きさを 18 にすると、凡例の文字だけが 18px になる", [drawn(), js("(function(){var t=document.querySelector('#chart svg .role-legend-label text'); return t ? Math.round(parseFloat(t.getAttribute('font-size'))) : -1})()")], [True, 18])
    js("var f = document.getElementById('opt_legendsize'); f.value = '10'; f.dispatchEvent(new Event('input')); null"); time.sleep(.5)
    # 凡例が出ない図では、凡例の文字の欄を隠す。幅と高さ・軸と凡例は、半分の長さで横に並ぶ
    vis = "(function(){var e=document.getElementById('opt_legendsize'); return e.closest('label').style.visibility !== 'hidden'})()"
    tab('pie'); time.sleep(1.2)
    check("凡例のある図（円）では、凡例の文字の欄が出る", [drawn(), js(vis)], [True, True])
    tab('histogram'); time.sleep(1.2)
    check("凡例のない図（ヒストグラム）では、凡例の文字の欄を隠す", [drawn(), js(vis)], [True, False])
    check("幅・高さと、軸・凡例の欄は、半分の長さで横に並ぶ", js("(function(){var a=document.getElementById('opt_width').getBoundingClientRect(), b=document.getElementById('opt_height').getBoundingClientRect(), c=document.getElementById('opt_fontsize').getBoundingClientRect(); return [Math.abs(a.top-b.top) < 3, a.right < b.left, a.width < 200, Math.abs(c.top-a.top) > 10]})()"), [True, True, True, True])
    check("軸・凡例、幅・高さの、説明と入力欄の幅が揃う", js("(function(){function w(id){var e=document.getElementById(id); return [Math.round(e.previousElementSibling.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().width)]} var r=['opt_fontsize','opt_legendsize','opt_width','opt_height'].map(w); return r.every(function(x){return Math.abs(x[0]-r[0][0])<=1 && Math.abs(x[1]-r[0][1])<=1})})()"), True)
    tab('line'); time.sleep(1)
    check("チェックボックスは、1 か所（.checks）に集まる", js("(function(){var all=document.querySelectorAll('#opts input[type=checkbox]').length, g=document.querySelectorAll('#opts .checks input[type=checkbox]').length; return all > 1 && all === g})()"), True)
    tab('dumbbell'); time.sleep(1.2)
    check("ダンベルにも、凡例の文字の欄がある", [drawn(), js(vis)], [True, True])
    # チェックボックスの説明は、1 行に収まる（固定幅で、変なところで折り返さない）
    tab('line'); time.sleep(1)
    check("チェックボックスの説明が、折り返さない", js("(function(){var r=[]; document.querySelectorAll('#opts label.row.chk > span.k').forEach(function(e){ var h=parseFloat(getComputedStyle(e).lineHeight)||e.getBoundingClientRect().height; r.push(e.getBoundingClientRect().height <= h*1.5)}); return r.length > 0 && r.every(Boolean)})()"), True)
    # ログ: 起動の経過が記録され、「情報」の窓から、オン・オフできる
    info = {}
    js("window.__li = null; window.pywebview.api.log_info().then(r => { window.__li = r; }); null"); wait("window.__li !== null", 10)
    info = js("window.__li")
    logtext = open(info["path"], encoding="utf-8").read() if info.get("path") and os.path.exists(info["path"]) else ""
    check("ログに、起動の経過が残る", [info.get("on"), "起動が完了しました" in logtext, "画面: " in logtext], [True, True, True])
    check("「情報」の窓に、ログのオン・オフの欄がある", js("!!document.getElementById('aLog') && !!document.getElementById('aLogOpen')"), True)
    # 外部の CSV を、data の url にそのまま書く（ネットワークが無いときは、この確認だけ飛ばす）
    URL = "https://vega.github.io/vega-lite/data/seattle-weather.csv"
    js("window.__f = null; window.pywebview.api.fetch_csv(%s).then(r => { window.__f = r; }); null" % json.dumps(URL))
    wait("window.__f !== null", 30)
    fetched = js("window.__f")
    if fetched and not fetched.get('error'):
        tab('histogram'); time.sleep(.6)
        js("openImport('', 'URL', false, true); document.getElementById('impUrl').value = %s; document.getElementById('impFetch').click(); null" % json.dumps(URL))
        wait("document.querySelectorAll('#impMap select').length > 0", 30)
        js("document.querySelector('#impMap select').value = '1'; null")      # precipitation
        js("document.getElementById('impOk').click(); null"); time.sleep(3)
        check("URL の CSV: コードの data は url で、values は無い", js("(() => { const d = JSON.parse(document.getElementById('code').value).data; return [d.url, 'values' in d].join('|'); })()"), URL + '|false')
        check("URL の CSV: 図が描かれ、表は使えない状態になる", [drawn(), js("document.getElementById('gridwrap').style.pointerEvents"), js("document.getElementById('srcBanner').hidden")], [True, 'none', False])
        # Vega-Lite の例と同じ図: 日付を月にまとめ、降水量の平均を折れ線にする
        tab('line'); time.sleep(.6)
        js("openImport('', 'URL', false, true); document.getElementById('impUrl').value = %s; document.getElementById('impFetch').click(); null" % json.dumps(URL))
        wait("document.querySelectorAll('#impMap select').length > 0", 30)
        js("var s = document.querySelectorAll('#impMap select'); s[0].value = '0'; s[1].value = '1'; null")
        js("document.getElementById('impOk').click(); null"); time.sleep(2)
        js("var o = document.getElementById('opt_agg'); o.value = 'mean'; o.dispatchEvent(new Event('change')); var u = document.getElementById('opt_timeunit'); u.value = 'month'; u.dispatchEvent(new Event('change')); null"); time.sleep(3)
        check("URL の CSV: 月ごとの平均の折れ線が描かれる（12 か月の点）", [js("JSON.parse(document.getElementById('code').value).transform.some(t => t.aggregate)"), js("document.querySelectorAll('#chart svg .mark-line, #chart svg path.role-mark').length > 0"), js("(document.getElementById('chart').textContent.match(/\d+月/g) || []).length >= 12")], [True, True, True])
        js("document.querySelector('#srcBanner button').click(); null"); time.sleep(1)
        # 棒グラフで、数値の列を階級に分けて件数を数える
        tab('bar'); time.sleep(.6)
        js("openImport('', 'URL', false, true); document.getElementById('impUrl').value = %s; document.getElementById('impFetch').click(); null" % json.dumps(URL))
        wait("document.querySelectorAll('#impMap select').length > 0", 30)
        js("var s = document.querySelectorAll('#impMap select'); s[0].value = '1'; s[1].value = '-1'; if (s[2]) s[2].value = '-1'; null")
        js("document.getElementById('impOk').click(); null"); time.sleep(2)
        js("var o = document.getElementById('opt_agg'); o.value = 'count'; o.dispatchEvent(new Event('change')); var b = document.getElementById('opt_bin'); b.value = '10'; b.dispatchEvent(new Event('input')); null"); time.sleep(3)
        check("URL の CSV: 棒グラフで、降水量を階級に分けた件数が描かれる", [js("JSON.parse(document.getElementById('code').value).encoding.x.bin.maxbins"), drawn()], [10, True])
        js("document.querySelector('#srcBanner button').click(); null"); time.sleep(1)
        # 外部の JSON（Vega-Lite の例と同じ 2 つ）
        J1 = "https://vega.github.io/vega-lite/data/movies.json"
        tab('bar'); time.sleep(.6)
        js("openImport('', 'URL', false, true); document.getElementById('impUrl').value = %s; document.getElementById('impFetch').click(); null" % json.dumps(J1))
        wait("document.querySelectorAll('#impMap select').length > 0", 40)
        js("var s = document.querySelectorAll('#impMap select'); var o = [...s[0].options].find(x => x.textContent.startsWith('IMDB Rating')); s[0].value = o.value; s[1].value = '-1'; if (s[2]) s[2].value = '-1'; null")
        js("document.getElementById('impOk').click(); null"); time.sleep(2)
        js("var o = document.getElementById('opt_agg'); o.value = 'count'; o.dispatchEvent(new Event('change')); var b = document.getElementById('opt_bin'); b.value = '10'; b.dispatchEvent(new Event('input')); null"); time.sleep(4)
        check("外部の JSON: IMDB Rating の階級別の件数が描かれる", [js("JSON.parse(document.getElementById('code').value).data.format.type"), drawn()], ['json', True])
        js("document.querySelector('#srcBanner button').click(); null"); time.sleep(1)
        J2 = "https://vega.github.io/vega-lite/data/cars.json"
        tab('scatter'); time.sleep(.6)
        js("openImport('', 'URL', false, true); document.getElementById('impUrl').value = %s; document.getElementById('impFetch').click(); null" % json.dumps(J2))
        wait("document.querySelectorAll('#impMap select').length > 0", 40)
        js("""var s = document.querySelectorAll('#impMap select'); var pick = (i, n) => { var o = [...s[i].options].find(x => x.textContent.startsWith(n)); s[i].value = o.value; };
              pick(0, 'Horsepower'); pick(1, 'Miles_per_Gallon'); pick(2, 'Acceleration'); null""")
        js("document.getElementById('impOk').click(); null"); time.sleep(2)
        js("var b = document.getElementById('opt_bin'); b.value = '4'; b.dispatchEvent(new Event('input')); null"); time.sleep(4)
        check("外部の JSON: 散布図の色（数値）を階級に分けて描ける", [js("JSON.parse(document.getElementById('code').value).encoding.color.bin.maxbins"), drawn()], [4, True])
        js("document.querySelector('#srcBanner button').click(); null"); time.sleep(1)
        tab('histogram'); time.sleep(.6)
        js("document.querySelector('#srcBanner button').click(); null"); time.sleep(1)
        check("「表に戻す」で、表の入力に戻る", [js("'url' in JSON.parse(document.getElementById('code').value).data"), js("document.getElementById('srcBanner').hidden")], [False, True])
    else:
        print('（ネットワークが使えないため、URL の CSV の確認は飛ばしました）', flush=True)
    # ギャラリーの仕様を、```vega-lite で囲んだまま、コード欄へ貼る
    spec = '{"data": {"values": [{"a": "A", "b": 3}, {"a": "B", "b": 5}]}, "mark": "bar", "encoding": {"x": {"field": "a", "type": "nominal"}, "y": {"field": "b", "type": "quantitative"}}}'
    fenced = "```vega-lite" + chr(10) + spec + chr(10) + "```" + chr(10)
    js("var c = document.getElementById('code'); c.value = %s; c.dispatchEvent(new Event('input')); null" % json.dumps(fenced))
    time.sleep(2)
    check("コード欄に、囲みごと貼った仕様が描かれる", [js("document.getElementById('code').value.startsWith('{')"), drawn()], [True, True])
    tab('pie'); time.sleep(.5)
    # 数値でない行は警告
    js("var i = document.querySelector('#grid input[data-r=\"1\"][data-c=\"1\"]'); i.value = 'あ'; i.dispatchEvent(new Event('input', {bubbles: true})); null"); time.sleep(.8)
    check("数値でない行は、警告に出る", js("document.querySelectorAll('#warns .w').length"), 1)
    # PNG / SVG が作れる
    tab('line'); time.sleep(.5); drawn()
    js("window.__r = null; (async () => { window.__r = [(await view.toImageURL('png', 2)).startsWith('data:image/png'), (await view.toSVG()).startsWith('<svg')]; })(); null")
    wait("window.__r !== null", 15)
    check("PNG と SVG を作れる", js("window.__r"), [True, True])
    check("保存ボタンは押せる", [js("document.getElementById('"+i+"').disabled") for i in ('btnCopy','btnCopyMd','btnSaveJson','btnSaveMd','btnSaveSvg','btnSavePng')], [False]*6)
    # ---- ☆ よく使う
    favs = lambda: js("JSON.stringify(favs)")
    favtabs = lambda: js("JSON.stringify(Array.from(document.querySelectorAll('#tabs .favg .tab')).map(b => b.dataset.k))")
    star = lambda: js("document.getElementById('btnFav').textContent")
    clickfav = lambda: js("document.getElementById('btnFav').click(); null")
    check("「★ よく使う」のカテゴリーが、並びの最後にある", js("(() => { const c = document.querySelectorAll('#cats .cat'); return c[c.length - 1].textContent; })()"), '★ よく使う')
    tab('bar'); time.sleep(.4)
    check("登録前は ☆ で、よく使うは空", [star(), favs()], ['☆', '[]'])
    js("Array.from(document.querySelectorAll('#cats .cat')).pop().click(); null"); time.sleep(.5)
    check("未登録で「よく使う」を開くと、案内が出て、☆ は押せない", js("[!document.getElementById('favEmpty').hidden, document.getElementById('btnFav').disabled].join()"), 'true,true')
    js("document.querySelector('#cats .cat').click(); null"); time.sleep(.5)
    tab('bar'); time.sleep(.4); clickfav(); time.sleep(.4)
    check("☆ を押すと ★ になり、よく使うに入る", [star(), favtabs()], ['★', '["bar"]'])
    check("登録は、設定に保存される", api.get_prefs().get('favs'), 'bar')
    tab('pie'); time.sleep(.4); clickfav(); tab('radar'); time.sleep(.4); clickfav(); time.sleep(.3)
    check("登録した順に並ぶ", favtabs(), '["bar","pie","radar"]')
    js("moveFav('radar', -1); null"); time.sleep(.3)
    check("右クリックメニューの「左へ移動」で、並びを変えられる（保存もされる）", [favtabs(), api.get_prefs().get('favs')], ['["bar","radar","pie"]', 'bar,radar,pie'])
    js("moveFavTo('pie', 'bar'); null"); time.sleep(.3)
    check("ドラッグで、並びを変えられる", favtabs(), '["pie","bar","radar"]')
    js("document.querySelector('#tabs .tab[data-k=\"bar\"]').dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, clientX: 50, clientY: 50 })); null"); time.sleep(.3)
    check("図のボタンの右クリックで、メニューが開き、「よく使うから外す」が出る", js("(() => { const m = document.getElementById('ctxMenu'); return !m.hidden && m.textContent.includes('よく使うから外す'); })()"), True)
    js("document.getElementById('ctxMenu').hidden = true; null")
    js("Array.from(document.querySelectorAll('#cats .cat')).pop().click(); null"); time.sleep(.5)
    check("「よく使う」を開くと、登録した図だけが並び、最後に開いた図が選ばれる", [js("Array.from(document.querySelectorAll('#tabs .grp:not([hidden]) .tab:not([hidden])')).map(b => b.dataset.k).join()"), js("kind")], ['pie,bar,radar', 'radar'])
    check("「よく使う」を開いた状態が、設定に保存される", api.get_prefs().get('favOn'), True)
    clickfav(); time.sleep(.4)
    check("★ を押すと、よく使うから外れる", [favtabs(), star()], ['["pie","bar"]', '☆'])
    for k in ('line', 'area', 'scatter', 'histogram', 'boxplot', 'heatmap', 'candle', 'waterfall', 'funnel', 'gantt'):
        js("kind = '%s'; toggleFav('%s'); null" % (k, k))
    time.sleep(1.0)
    check("登録は 12 個まで（13 個目は入らない）", [len(json.loads(favs())), 'dummy'], [12, 'dummy'])
    js("toggleFav('errorbar'); null"); time.sleep(.2)
    check("12 個のとき、さらに入れようとしても増えない", len(json.loads(favs())), 12)
    # 複数のウィンドウ: 別のウィンドウが登録した内容を消さずに、変更を重ねる。前面に戻ったとき・開いたときに取り込む
    api.set_prefs({'favs': 'pie,line'}); time.sleep(.2)
    js("toggleFav('radar'); null"); time.sleep(.6)
    check("ほかのウィンドウで登録した図（円・折れ線）を消さずに、自分の変更を重ねる", [favs(), api.get_prefs().get('favs')], ['["pie","line","radar"]', 'pie,line,radar'])
    api.set_prefs({'favs': 'area,bar'}); time.sleep(.2)
    js("window.dispatchEvent(new Event('focus')); null"); time.sleep(.6)
    check("ウィンドウが前面に戻ると、ほかのウィンドウの変更が、画面に出る", [favs(), favtabs()], ['["area","bar"]', '["area","bar"]'])
    api.set_prefs({'favs': 'gantt'}); time.sleep(.2)
    js("Array.from(document.querySelectorAll('#cats .cat')).pop().click(); null"); time.sleep(.8)
    check("「よく使う」を開くと、保存されている最新の内容を読み直す", [favs(), js("kind")], ['["gantt"]', 'gantt'])
    api.set_prefs({'favs': ''}); js("syncFavs(); document.querySelector('#cats .cat').click(); null"); time.sleep(.5)
    # 保存バーが縮まない（狭い窓でも、ボタンが切れず、重ならない）
    for (ww, hh) in ((900, 600), (1280, 820)):
        w.resize(ww, hh); time.sleep(1.2)
        r = js("(() => { const b = document.querySelector('.codebar'), c = document.getElementById('code'), br = b.getBoundingClientRect(), cr = c.getBoundingClientRect(); return [b.scrollHeight <= b.clientHeight + 1, br.bottom <= cr.top + 1, cr.bottom <= document.getElementById('right').getBoundingClientRect().bottom + 1]; })()")
        check("保存バー（%dx%d）: ボタンが切れず、コード欄と重ならず、枠からはみ出さない" % (ww, hh), r, [True, True, True])
    print('RESULT %d / %d' % (sum(results), len(results)), flush=True)
    w.destroy()


threading.Thread(target=drive, daemon=True).start()
webview.start()
