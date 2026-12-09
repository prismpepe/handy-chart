# 試したサンプル（URL の外部データ）

Vega-Lite のギャラリーの例を、Handy Chart で描いたものです。データは、コードの `data.url` のとおり、
ネット上のファイルを読みます（このフォルダにはデータを複製していません）。

| ファイル | 内容 |
| --- | --- |
| `*.input.json` | Handy Chart の「入力を読み込む」で開ける入力（種類・URL・選んだ列・設定） |
| `*.vl.json` | そのときに出る Vega-Lite のコード（エディターなどに貼れます） |

1. `01_…` 月ごとの平均降水量（seattle-weather.csv。集計「平均」、日付のまとめ方「月」）
2. `02_…` 降水量の階級別件数（同じ CSV。集計「件数」、階級数 10）
3. `03_…` IMDB Rating の階級別件数（movies.json）
4. `04_…` 馬力と燃費の散布図、加速度を 4 階級で色分け（cars.json）

データは vega-datasets（https://github.com/vega/vega-datasets）のものです。
