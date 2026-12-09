# 第三者ライブラリのライセンス表示

Handy Chart は、次のライブラリを、配布物（実行ファイル）に含めています。このアプリ自身のライセンスは、[LICENSE](LICENSE)（MIT）です。

| ライブラリ | 版 | ライセンス | 用途 |
| --- | --- | --- | --- |
| Vega | 6.4.0 | BSD-3-Clause | グラフの描画（`vendor/vega.min.js`） |
| Vega-Lite | 6.5.0 | BSD-3-Clause | グラフの仕様の解釈（`vendor/vega-lite.min.js`） |
| vega-embed | 7.3.0 | BSD-3-Clause | 画面への埋め込み（`vendor/vega-embed.min.js`） |
| Python | 3.10.6 | PSF License | 実行環境（実行ファイルに含む） |
| pywebview | 6.2.1 | BSD-3-Clause | ウィンドウと WebView2 の橋渡し |
| PyInstaller（実行ファイルを作る道具） | 6.22.3 | GPL-2.0-or-later ＋ ブートローダーの例外 | 実行ファイルの作成（生成物には、例外により、このアプリの MIT を適用できます） |

Vega・Vega-Lite・vega-embed は、ビルド済みの JavaScript として同梱しており、それぞれが内部に、`vega-*` などの npm パッケージ（いずれも BSD-3-Clause・ISC・MIT 系）を含みます。一覧と全文は、姉妹アプリ Handy Markdown Viewer の THIRD_PARTY_NOTICES.md にあります。

## BSD-3-Clause（Vega・Vega-Lite・vega-embed）

Copyright (c) 2015, University of Washington Interactive Data Lab. All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.
3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
