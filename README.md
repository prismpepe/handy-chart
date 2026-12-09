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

使い方は [取扱説明書](docs/取扱説明書.md)、変更の履歴は [更新履歴](docs/更新履歴.md) にあります。

```
build.cmd          → dist\HandyChart.exe
python handy_chart.py
```

ライセンス: MIT（[LICENSE](LICENSE)）。第三者ライブラリは [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
