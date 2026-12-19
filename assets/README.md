# 素材 · Assets

- `fonts/`：Patrick Hand（正文）、站酷快乐体 ZCOOL KuaiLe（标题 / 数字），均为 SIL OFL 1.1，许可见同目录 txt。<br>
  Both fonts use the SIL Open Font License 1.1. See the text files in `fonts/` for license terms. Patrick Hand is used for body text and ZCOOL KuaiLe for headings and numbers.
- `export/`：`python tools/export_cards.py` 导出的卡牌、角色、怪物 PNG（只是给人看的，游戏运行时不读它们）。<br>
  Run `python tools/export_cards.py` to save PNG previews of cards, characters and monsters in `export/`. The game runs independently of these files.

游戏里所有美术都是程序实时生成的（`game/render/`），首次启动后缓存到 `data/cache/`：

The game generates all artwork at runtime in `game/render/` and caches it in `data/cache/` on first launch.
- 卡面插画、怪物、雪人主要取自 Google Quick, Draw! 数据集的真人涂鸦（CC BY 4.0）。回旋镖使用 `game/drawing/reference.py` 里的原创单笔轮廓，沿用相同的墨线和笔顺提示。<br>
  Most card illustrations, monsters and snowmen use human drawings from Google’s Quick, Draw! dataset (CC BY 4.0). The boomerang uses an original single-stroke outline from `game/drawing/reference.py` with the same ink style and stroke-order cues.
- 角色、图标、背景、纸张：`game/render/sketch.py` 的抖动墨线 + 水彩填色<br>
  Characters, icons, backgrounds and paper textures use jittered ink lines and watercolor fills from `game/render/sketch.py`.
