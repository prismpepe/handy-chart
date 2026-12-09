# Handy Chart

**表・CSV から、Vega-Lite のグラフを作る** Windows アプリです（Handy Diagram の姉妹アプリ）。

- 8 種類（棒・折れ線・面・散布図・円・ヒストグラム・箱ひげ図・ヒートマップ）。種類ごとに、専用の表で入力します。
- CSV ファイル（UTF-8 / Excel の CSV）を開く・ドロップする・Excel の表を貼り付けると、列を選んで取り込めます。
- 出力は、PNG・SVG・Vega-Lite の JSON。
- ネットワークには接続しません（Vega-Lite を同梱）。

開発中（v0.1.0）。使い方は、アプリを起動して「サンプル」を押すと分かります。

```
build.cmd          → dist\HandyChart.exe
python handy_chart.py
```

ライセンス: MIT（[LICENSE](LICENSE)）。第三者ライブラリは [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
