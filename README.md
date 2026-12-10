# Handy Chart

![Handy Chart の画面（ガント）](docs/images/HandyChart-gantt.png)

**表・CSV・JSON から、Vega-Lite のグラフを作る** Windows アプリです（[Handy Diagram](https://github.com/prismpepe/handy-diagram) の姉妹アプリ）。Excel などからコピーした表をそのまま貼り付けると、グラフができます。Vega-Lite の書き方を覚える必要はありません。

Python と pywebview で作り、描画は Microsoft Edge の WebView2 と、同梱の Vega-Lite を使います。ふだんはネットワークに接続しません。

## 主な機能

- **「★ よく使う」**: よく使う図を 12 個まで登録して、1 回で開けます（☆ で登録、ドラッグで並べ替え）。
- **30 種類のグラフ**: 棒・棒＋折れ線・折れ線・面・円・散布図・ヒストグラム・箱ひげ図・誤差棒・ヒートマップ・ダンベル・バンプチャート・パレート図・人口ピラミッド・スロープチャート・バレットチャート・バイオリン図・リッジライン・ストリップ・帯つき折れ線・散布図行列・モザイク図・レーダー・平行座標・極座標・ウォーターフォール・ファネル・ガント・カレンダー・ローソク足。目的別の 5 つのカテゴリーに分かれ、「図を探す」で名前から探せます。
- **表で入力**: グラフの種類ごとに、専用の表で入力します。棒・折れ線・面の表は、Handy Diagram の XY チャートと同じ「項目｜系列 1｜系列 2｜…」です。Excel の表を、そのまま貼れます。
- **CSV・JSON を使う**: ファイル（UTF-8 / Excel の CSV・TSV・JSON）を選ぶか、ドロップすると、列を選んで取り込めます。**ネット上の CSV・JSON は、URL のまま図のデータにできます**（コードの `data` に `url` が入ります）。月ごとの平均・階級別の件数などの集計も、Vega-Lite の変換で描きます。
- **設定**: 基準線・上位 N 件・系列ごとの小分割・近似線・軸と凡例の文字の大きさ・表題・図の大きさ・テーマ（配色・書体）。
- **表の編集は Handy Diagram と同じ**: 行・セルのコピー／切り取り／貼り付け、挿入、複製、移動、範囲選択、元に戻す／やり直す。
- **コードも直せます**: できた Vega-Lite の JSON は、その場で編集できます。公式ギャラリーのコードを貼り付けて、描くこともできます。
- **横幅を可変にする**: Markdown に貼ったとき、貼り先の幅いっぱいに広げられます。円グラフ・極座標・レーダー・スロープ（縦横比 `usermeta.aspectRatio`）と、バイオリン図・リッジライン・散布図行列（1 枚の幅 `usermeta.fluidPanels`）だけは、ヒントを付けます。これを読むのは Handy Markdown Editor / Viewer だけです。それ以外の図の可変幅は、どのツールでも効きます。
- **取り出し**: コード（JSON）・Markdown 用（` ```vega-lite `）・PNG・SVG。入力は JSON で保存・読み込みできます。
- 読めない値は、黙って捨てません。警告に出します。
- 動作の記録（ログ）を残せます（起動・終了・エラーだけ。オン・オフできます）。

## ギャラリー

画像をクリックすると大きく見られます。

<table>
<tr>
<td align="center"><a href="docs/images/HandyChart-bar.png"><img src="docs/images/HandyChart-bar.png" width="230" alt="棒"></a><br>棒</td>
<td align="center"><a href="docs/images/HandyChart-combo.png"><img src="docs/images/HandyChart-combo.png" width="230" alt="棒＋折れ線"></a><br>棒＋折れ線</td>
<td align="center"><a href="docs/images/HandyChart-line.png"><img src="docs/images/HandyChart-line.png" width="230" alt="折れ線"></a><br>折れ線</td>
<td align="center"><a href="docs/images/HandyChart-area.png"><img src="docs/images/HandyChart-area.png" width="230" alt="面"></a><br>面</td>
</tr>
<tr>
<td align="center"><a href="docs/images/HandyChart-scatter.png"><img src="docs/images/HandyChart-scatter.png" width="230" alt="散布図"></a><br>散布図</td>
<td align="center"><a href="docs/images/HandyChart-pie.png"><img src="docs/images/HandyChart-pie.png" width="230" alt="円"></a><br>円</td>
<td align="center"><a href="docs/images/HandyChart-histogram.png"><img src="docs/images/HandyChart-histogram.png" width="230" alt="ヒストグラム"></a><br>ヒストグラム</td>
<td align="center"><a href="docs/images/HandyChart-boxplot.png"><img src="docs/images/HandyChart-boxplot.png" width="230" alt="箱ひげ図"></a><br>箱ひげ図</td>
</tr>
<tr>
<td align="center"><a href="docs/images/HandyChart-heatmap.png"><img src="docs/images/HandyChart-heatmap.png" width="230" alt="ヒートマップ"></a><br>ヒートマップ</td>
<td align="center"><a href="docs/images/HandyChart-candle.png"><img src="docs/images/HandyChart-candle.png" width="230" alt="ローソク足"></a><br>ローソク足</td>
<td align="center"><a href="docs/images/HandyChart-waterfall.png"><img src="docs/images/HandyChart-waterfall.png" width="230" alt="ウォーターフォール"></a><br>ウォーターフォール</td>
<td align="center"><a href="docs/images/HandyChart-errorbar.png"><img src="docs/images/HandyChart-errorbar.png" width="230" alt="誤差棒"></a><br>誤差棒</td>
</tr>
<tr>
<td align="center"><a href="docs/images/HandyChart-dumbbell.png"><img src="docs/images/HandyChart-dumbbell.png" width="230" alt="ダンベル"></a><br>ダンベル</td>
<td align="center"><a href="docs/images/HandyChart-polar.png"><img src="docs/images/HandyChart-polar.png" width="230" alt="極座標"></a><br>極座標</td>
<td align="center"><a href="docs/images/HandyChart-funnel.png"><img src="docs/images/HandyChart-funnel.png" width="230" alt="ファネル"></a><br>ファネル</td>
<td align="center"><a href="docs/images/HandyChart-gantt.png"><img src="docs/images/HandyChart-gantt.png" width="230" alt="ガント"></a><br>ガント</td>
</tr>
<tr>
<td align="center"><a href="docs/images/HandyChart-parallel.png"><img src="docs/images/HandyChart-parallel.png" width="230" alt="平行座標"></a><br>平行座標</td>
<td align="center"><a href="docs/images/HandyChart-bump.png"><img src="docs/images/HandyChart-bump.png" width="230" alt="バンプチャート"></a><br>バンプチャート</td>
<td align="center"><a href="docs/images/HandyChart-calendar.png"><img src="docs/images/HandyChart-calendar.png" width="230" alt="カレンダー"></a><br>カレンダー</td>
<td align="center"><a href="docs/images/HandyChart-radar.png"><img src="docs/images/HandyChart-radar.png" width="230" alt="レーダー"></a><br>レーダー</td>
<tr>
<td align="center"><a href="docs/images/HandyChart-pareto.png"><img src="docs/images/HandyChart-pareto.png" width="230" alt="パレート図"></a><br>パレート図</td>
<td align="center"><a href="docs/images/HandyChart-pyramid.png"><img src="docs/images/HandyChart-pyramid.png" width="230" alt="人口ピラミッド"></a><br>人口ピラミッド</td>
<td align="center"><a href="docs/images/HandyChart-slope.png"><img src="docs/images/HandyChart-slope.png" width="230" alt="スロープチャート"></a><br>スロープチャート</td>
<td align="center"><a href="docs/images/HandyChart-bullet.png"><img src="docs/images/HandyChart-bullet.png" width="230" alt="バレットチャート"></a><br>バレットチャート</td>
</tr>
<tr>
<td align="center"><a href="docs/images/HandyChart-violin.png"><img src="docs/images/HandyChart-violin.png" width="230" alt="バイオリン図"></a><br>バイオリン図</td>
<td align="center"><a href="docs/images/HandyChart-ridge.png"><img src="docs/images/HandyChart-ridge.png" width="230" alt="リッジライン"></a><br>リッジライン</td>
<td align="center"><a href="docs/images/HandyChart-strip.png"><img src="docs/images/HandyChart-strip.png" width="230" alt="ストリップ"></a><br>ストリップ</td>
<td align="center"><a href="docs/images/HandyChart-band.png"><img src="docs/images/HandyChart-band.png" width="230" alt="帯つき折れ線"></a><br>帯つき折れ線</td>
</tr>
<tr>
<td align="center"><a href="docs/images/HandyChart-splom.png"><img src="docs/images/HandyChart-splom.png" width="230" alt="散布図行列"></a><br>散布図行列</td>
<td align="center"><a href="docs/images/HandyChart-mosaic.png"><img src="docs/images/HandyChart-mosaic.png" width="230" alt="モザイク図"></a><br>モザイク図</td>
</tr>
</table>

## 使う

インストールは不要です。[リリース](https://github.com/prismpepe/handy-chart/releases/latest)から `HandyChart.exe`（または zip）をダウンロードして、起動します。

動作環境は、Windows 11 と Microsoft Edge WebView2 ランタイム（Windows 11 には標準で入っています）です。使い方は、[取扱説明書](docs/取扱説明書.md)を見てください。仕様は、[簡易仕様書](docs/簡易仕様書.md)に、変更点は、[更新履歴](docs/更新履歴.md)にあります。[samples](samples/README.md) に、試したサンプルの入力と仕様があります。

## 作る（開発者向け）

共通部品 [Handy Core](https://github.com/prismpepe/handy-core)（ダイアログ・クリップボード・設定の保存）を、隣のフォルダー（`..\HandyCore`）に置いて使います。

```
git clone https://github.com/prismpepe/handy-core.git ../HandyCore
pip install -e ../HandyCore
pip install -r requirements.txt
.venv\Scripts\python -m pytest
build.cmd
```

画面の検査は `.venv\Scripts\python tests\gui_check.py`、画面写真の撮り直しは `node tools\make_screenshots.mjs`、配布 zip は `python tools\make_release.py` です。

## ライセンス

MIT（[LICENSE](LICENSE)）。第三者ライブラリは [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
