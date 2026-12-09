import winplace as W

WORK = (0, 0, 1920, 1040)          # 作業領域（タスクバーを除く）


def test_はみ出した下端を収める():
    assert W.fit_into((100, 300, 1280, 820), WORK) == (100, 220, 1280, 820)


def test_大きすぎれば縮める():
    assert W.fit_into((0, 0, 2500, 1300), WORK) == (0, 0, 1920, 1040)
    assert W.fit_into((-50, -20, 800, 600), WORK) == (0, 0, 800, 600)


def test_収まっていれば動かさない():
    assert W.fit_into((100, 100, 800, 600), WORK) == (100, 100, 800, 600)


def test_右にはみ出しても収める():
    assert W.fit_into((1500, 100, 800, 600), WORK) == (1120, 100, 800, 600)


def test_画面の外の位置は使わない():
    screen = (0, 0, 1920, 1080)
    assert W.visible_enough((100, 100, 800, 600), screen)
    assert not W.visible_enough((3000, 100, 800, 600), screen)           # 外したモニター
    assert not W.visible_enough((100, 2000, 800, 600), screen)
    assert W.visible_enough((1800, 900, 800, 600), screen)                  # 一部が出ていても、十分見えれば使う
    assert not W.visible_enough((100, 100, 800, 600), None)
    assert W.visible_enough((-1500, 100, 800, 600), (-1920, 0, 1920, 1080))       # 左のモニター（負の座標）


def test_拡大率で論理と実際の画素を換算する():
    assert W.to_physical(1000, 144) == 1500 and W.to_logical(1500, 144) == 1000
    assert W.to_physical(1280, 96) == 1280 and W.to_logical(1920, 192) == 960
    # 往復で、大きさが変わらない（拡大率の違うモニターへ動かしても）
    for dpi in (96, 120, 144, 168, 192):
        assert W.to_logical(W.to_physical(1280, dpi), dpi) == 1280


def test_作るときの位置と大きさ(monkeypatch):
    # 最初のモニター 100%（0〜2560）、2 枚目 150%（2560〜6400）
    def mon(x, y):
        return ((2560, 0, 6400, 2120), 144) if x >= 2560 else ((0, 0, 2560, 1392), 96)
    monkeypatch.setattr(W, "monitor_at", mon)
    monkeypatch.setattr(W, "virtual_screen", lambda: (0, 0, 6400, 2160))
    monkeypatch.setattr(W, "system_dpi", lambda: 96)
    assert W.initial_placement({"x": 3000, "y": 100, "width": 1280, "height": 900}) == {"x": 3000, "y": 100, "width": 1920, "height": 1350}
    assert W.initial_placement({"x": 300, "y": 100, "width": 1280, "height": 900}) == {"x": 300, "y": 100, "width": 1280, "height": 900}
    # 外したモニターの位置は使わない（位置を渡さず、中央に開く）
    assert W.initial_placement({"x": 9000, "y": 100, "width": 1280, "height": 900}) == {"width": 1280, "height": 900}
    # 保存が無い・壊れている
    assert W.initial_placement({}) == {"width": 1280, "height": 820}
    assert W.initial_placement({"x": "a", "y": 1, "width": 99999, "height": 1}) == {"width": 4000, "height": 500}
    # 下にはみ出す位置は、作業領域に収める
    assert W.initial_placement({"x": 300, "y": 900, "width": 1280, "height": 900})["y"] == 492
    # 最初のモニターが 150% のとき、pywebview が倍率を掛けるので、先に割る
    monkeypatch.setattr(W, "system_dpi", lambda: 144)
    assert W.initial_placement({"x": 300, "y": 150, "width": 1000, "height": 800}) == {"x": 200, "y": 100, "width": 667, "height": 533}
