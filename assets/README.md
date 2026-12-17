# 素材

- `fonts/`：Patrick Hand（正文）、站酷快乐体 ZCOOL KuaiLe（标题 / 数字），均为 SIL OFL 1.1，许可见同目录 txt。
- `export/`：`python tools/export_cards.py` 导出的卡牌、角色、怪物 PNG（只是给人看的，游戏运行时不读它们）。

游戏里所有美术都是程序实时生成的（`game/render/`），首次启动后缓存到 `data/cache/`：
- 卡面插画、怪物、雪人主要取自 Google Quick, Draw! 数据集的真人涂鸦（CC BY 4.0）。回旋镖使用 `game/drawing/reference.py` 里的原创单笔轮廓，沿用相同的墨线和笔顺提示。
- 角色、图标、背景、纸张：`game/render/sketch.py` 的抖动墨线 + 水彩填色
