# Handy Chart

**表・CSV から、Vega-Lite のグラフを作る** Windows アプリです（[Handy Diagram](../HandyDiagram) の姉妹アプリ）。

- 20 種類（棒・棒＋折れ線・折れ線・面・散布図・円・ヒストグラム・箱ひげ図・ヒートマップ・ローソク足・ウォーターフォール・誤差棒・ダンベル・極座標・ファネル・ガント・平行座標・バンプチャート・カレンダー・レーダー）。種類ごとに、専用の表で入力します。
- 棒・折れ線・面の表は、Handy Diagram の XY チャートと同じ「項目｜系列 1｜系列 2｜…」です。Excel の表を、そのまま貼れます。
- CSV・JSON ファイル（UTF-8 / Excel の CSV）を選ぶ・ドロップすると、列を選んで取り込めます。
- ネット上の CSV は、URL のまま図のデータにできます（コードの data に url が入ります）。
- 表の編集は Handy Diagram と同じです（行・セルのコピー／切り取り／貼り付け、挿入、複製、移動、元に戻す）。
- テーマ（配色・書体）を選べます。
- 出力は、コード（Vega-Lite の JSON）・Markdown 用・PNG・SVG。入力は JSON で保存・読み込みできます。
- Vega-Lite は同梱しています。ふだんはネットワークに接続しません（「CSV / JSON を使う」で URL を指定したときだけ、その URL に接続します）。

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
</tr>
</table>

使い方は [取扱説明書](docs/取扱説明書.md)、変更の履歴は [更新履歴](docs/更新履歴.md) にあります。

```
build.cmd          → dist\HandyChart.exe
python handy_chart.py
```

ライセンス: MIT（[LICENSE](LICENSE)）。第三者ライブラリは [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
