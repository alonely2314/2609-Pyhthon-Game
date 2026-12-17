# 涂鸦远征 · Doodle Quest

手绘风回合制卡牌冒险（Python / pygame）。**点选卡牌后，画出的图案必须与所选卡牌匹配**。识别成其他牌时可免费重画或取消。按 D 自由作画，确认后打出识别到的手牌。画得越像，加成越高。

A hand-drawn, turn-based card adventure (Python / pygame). **Your drawing must match the card you select.** If it doesn't, redraw for free or cancel. Press D to draw freely and confirm the recognized card. The better the drawing, the bigger the bonus.

- 两名角色 / Two characters: **猎人 Hunter**（Sword / Rifle / Boomerang / Cannon / Shield）和 / and **法师 Mage**（Fire / Lightning / Water / Ice / Cloud / Snowman，带元素反应 / with elemental reactions）。
- 地图 4~6 层，最后挑战 Boss；遗物、商店、随机事件。游戏界面为英文。
  4–6 map floors ending in a Boss fight, with relics, a shop and random events. The in-game UI is in English.

---

## 1. 运行 · Running

游戏入口为 `main.py`。`app.py` 是独立的 Streamlit 原型。Python 3.14 及以上版本使用 pygame-ce。以下命令在项目根目录运行。

Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe -m unittest discover tests
```

macOS / Linux

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt  # First-time setup
.venv/bin/python main.py
.venv/bin/python -m unittest discover tests
.venv/bin/python tools/download_quickdraw.py  # Restore missing stroke files
```

首次启动会生成识别模板和手绘素材（约 10 秒），之后读取 `data/cache/`。

The first launch builds the recognition templates and hand-drawn art (about 10 s); later launches read them from `data/cache/`.

---

## 2. 文件夹结构 · Folder structure

```
./
├── main.py                     入口 / entry point
├── requirements.txt            依赖 / dependencies (pygame, numpy, pillow)
├── config/
│   ├── balance.py              ★ 所有平衡数值 / ALL balance numbers (see section 3)
│   └── settings.py             窗口、路径、配色、字体、地图层数、识别器选择 / window, paths, colors, fonts, map length, recognizer choice
├── game/
│   ├── app.py                  主循环 + 场景栈 / main loop + scene stack
│   ├── run_state.py            一局的进度：生命、金币、牌组、地图、商店 / one run: HP, gold, deck, map, shop
│   ├── data/                   内容定义（名字、文字、画法提示），数值从 balance.py 读
│   │   │                       content definitions (names, text, drawing tips); numbers come from balance.py
│   │   ├── cards.py              15 张卡 / 15 cards (Hunter 6, Mage 7, shared 2)
│   │   ├── characters.py         猎人 / 法师 / Hunter / Mage
│   │   ├── enemies.py            8 种怪物 / 8 enemies
│   │   ├── relics.py             6 个遗物 / 6 relics
│   │   ├── statuses.py           状态与元素反应说明 / status & reaction descriptions
│   │   └── events.py             5 个随机事件 / 5 random events
│   ├── combat/                 战斗规则，纯逻辑，不依赖 pygame / battle rules, pure logic, no pygame
│   │   ├── battle.py             回合流程、出牌、元素反应、伤害 / turn flow, playing cards, reactions, damage
│   │   ├── status.py             潮湿 / 寒冷 / 烧伤 / 麻痹 / 眩晕 / 冻结 / Wet, Chill, Burn, Paralyze, Stun, Freeze
│   │   └── entities.py           玩家、雪人、怪物 / player, snowman, enemies
│   ├── map/generator.py        分支地图生成 / branching map generation
│   ├── recognition/            手绘识别 / drawing recognition
│   │   ├── base.py               Drawing / RecognitionResult / Recognizer 接口 / interfaces
│   │   ├── preprocess.py         笔画 → Quick, Draw! 格式 → 28×28 位图 / strokes → Quick, Draw! format → 28×28 bitmap
│   │   ├── template_knn.py       备用识别器 / kNN template matching
│   │   ├── scribbles.py          涂鸦拒识样本 / scribble samples for rejection
│   │   └── __init__.py           get_recognizer()
│   ├── drawing/
│   │   ├── quality.py            形似 / 笔法 / 构图 三项评分 / Likeness / Fluency / Composition grading
│   │   └── reference.py          涂鸦示范和回旋镖的一笔轮廓 / reference doodles and the one-stroke boomerang
│   ├── render/                 程序生成的美术（墨线 + 水彩）/ procedural art (ink + watercolor)
│   ├── ui/                     按钮、提示框、血条、顶栏 / buttons, tooltips, HP bars, top bar
│   └── scenes/                 所有界面 / all screens
│       ├── title.py              加载 / 标题 / 选角色 / loading, title, character select
│       ├── map_scene.py          地图 / map
│       ├── battle_scene.py       战斗 / battle
│       ├── drawing_pad.py        画板 + 评分弹窗 / drawing pad + grading popup
│       ├── misc_scenes.py        奖励、休息、商店、宝箱、事件、结算 / rewards, rest, shop, chest, events, results
│       └── overlays.py           牌组、暂停菜单、规则说明 / deck, pause menu, rules help
├── models/
│   ├── my_model.py             游戏识别接口 / CNN adapter for the game
│   ├── numpy_cnn.py            NumPy 推理 / NumPy inference
│   └── weights/                权重文件 / model weights
├── data/
│   ├── quickdraw/simplified/   笔画子集（游戏必需）/ stroke subset (required by the game)
│   ├── quickdraw/numpy_bitmap/ 完整 28×28 位图（训练用）/ full 28×28 bitmaps (for training)
│   └── cache/                  自动缓存，可随时删除 / auto-generated cache, safe to delete
├── assets/
│   ├── fonts/                  Patrick Hand、ZCOOL KuaiLe（SIL OFL 1.1）
│   └── export/                 导出的卡牌 / 角色 / 怪物 PNG / exported PNGs of cards, characters, enemies
├── tools/
│   ├── download_quickdraw.py   下载数据集 / download the dataset
│   ├── export_cards.py         导出卡牌图片 / export card images
│   ├── train_model.py          模型训练和导出 / training and export
│   └── train_windows.py        训练与断点续训 / training and checkpoint recovery
└── tests/                      规则、遗物、地图、识别测试 / rules, relics, map, recognition tests
```

**分工原则 / Rule of thumb**

| 想改什么 / To change … | 去哪里 / Go to |
|---|---|
| 任何数值（伤害、血量、概率、价格…）/ any number (damage, HP, chances, prices …) | `config/balance.py` |
| 卡牌、怪物、遗物的名字、说明文字、画法提示 / names, description text, drawing tips | `game/data/*.py` |
| 效果怎么结算（新机制）/ how an effect works (new mechanics) | `game/combat/battle.py` |
| 窗口、配色、字体、识别器 / window, colors, fonts, recognizer | `config/settings.py` |

---

## 3. 数值平衡 · Balancing

### 3.1 只改一个文件 · Edit one file

**所有数值都在 `config/balance.py`。** 卡面、角色介绍、状态说明、帮助页、商店按钮里的数字都是根据它自动生成的，改完数值不需要再改任何文字。

**Every number lives in `config/balance.py`.** The numbers shown on cards, character blurbs, status descriptions, the help screen and shop buttons are all generated from it, so you never need to edit text after changing a value.

| 分区 / Section | 内容 / Contents |
|---|---|
| turn | `AP_PER_TURN` 每回合行动值 / AP per turn, `HAND_SIZE` 每回合抽牌 / cards drawn per turn, `MIN_DECK_SIZE` |
| characters | `max_hp`、`starting_deck` 起始牌组 / starting deck |
| cards | 每张卡的 `cost`、`hits`、`delayed`、`block`、`block_carry`、`summon_hp`、`chances`、`gain_ap`、`draw`、`heal`、`price` |
| statuses | 潮湿 / 寒冷 / 烧伤 / 麻痹 / 眩晕 / 冻结的持续回合与强度 / durations and strength of each status |
| elemental reactions | `ELECTRO_MULT` 感电倍率 / Electro multiplier, `MELT_BONUS` 融化加伤 / Melt bonus |
| enemies | 每种怪物的 `hp`、`armor`、`mode`、`pattern`；遭遇池 `ENCOUNTERS`；逐层成长 / per-floor scaling |
| relics | 出现概率、需要的评级、各遗物效果 / appear chance, required grades, each relic's effect |
| drawing grades | 形似 / 笔法 / 构图各档的阈值与加成、评级分数线 / tier thresholds and bonuses, grade cut-offs |
| gold / shop / rest | 金币奖励、商店价格、折扣、休息回血 / gold rewards, shop prices, discount, rest heal |
| random events | 各事件的数值 / numbers for each event |

### 3.2 常见改法 · Common changes

**改卡牌伤害 / Change card damage**

```python
"sword":  dict(cost=1, hits=(10,)),          # One hit for 10 damage
"rifle":  dict(cost=1, hits=(3, 3, 3, 3)),   # All hits must match the first value shown on the card.
"boomerang": dict(cost=1, hits=(4,), delayed=(6,), chances={"stun": 0.20}),  # 4 now, 6 next turn, 20% stun chance
```

`chances` 里 `1.0` = 必定触发；可用的状态有 `burn`、`stun`、`paralyze`、`wet`。
In `chances`, `1.0` means always; available statuses are `burn`, `stun`, `paralyze`, `wet`.

**改怪物 / Change an enemy**

```python
"crab": dict(hp=36, armor=2, mode="cycle", pattern=(
    attack(6, name="Pinch"),           # Deal 6 damage
    block(5, "Shell Up"),              # Gain 5 Block
    attack(4, name="Sweep"))),
```

行动写法 / action helpers: `attack(伤害 damage, hits=段数)`、`block(格挡)`、`buff(力量 Strength)`、`attack_block(伤害, 格挡)`。
`mode="cycle"` 按顺序循环 / in order；`mode="random"` 随机但不连续重复 / random, never the same twice in a row。

**改难度曲线 / Change the difficulty curve**

- `HP_SCALE_PER_FLOOR = 0.07`：每往上一层，怪物血量 +7% / enemy HP +7% per floor
- `DMG_SCALE_PER_FLOOR = 0.05`：每往上一层，怪物伤害 +5% / enemy damage +5% per floor
- `WEAK_MAX_FLOOR = 2`：前 2 层只出现简单遭遇 / only easy encounters on the first 2 floors
- `ENCOUNTERS`：每档会遇到哪些怪物组合 / which enemy groups each tier can roll

**改经济 / Change the economy**

`REWARD_GOLD`、`ELITE_REWARD_GOLD`、`TREASURE_GOLD` 是 `(最小, 最大)` 随机区间；商店专属卡的价格写在 `CARDS` 的 `price` 里，普通卡用 `SHOP_CARD_PRICE`。
`REWARD_GOLD`, `ELITE_REWARD_GOLD` and `TREASURE_GOLD` are `(min, max)` random ranges; shop-only cards use `price` in `CARDS`, regular cards use `SHOP_CARD_PRICE`.

### 3.3 参考基准 · Reference numbers

调数值时可以先对照现在的基准（每回合 3 点行动值，每回合抽 5 张）：
Use the current baseline as a yardstick (3 AP and 5 cards per turn):

| 项目 / Item | 当前值 / Current |
|---|---|
| 1 费攻击牌 / 1-AP attack | 6~12 伤害 / damage（含多段和回程，Water 为 3 / includes multi-hit and return damage, Water deals 3） |
| 1 费防御牌 / 1-AP defense | 4~6 格挡 / Block |
| 法师连招 Water → Lightning → Fire / Mage combo | 20 伤害 / damage（无护甲、无绘画加成，不计后续灼烧 / no armor or drawing bonuses, excludes Burn） |
| 玩家血量 / Player HP | 猎人 Hunter 30 · 法师 Mage 24 |
| 普通怪 / Normal enemies | 20~42 HP，每段 / per hit 2~6（多段 / some multi-hit） |
| 精英 / Elites | 75~82 HP |
| Boss | 140 基础生命 / base HP，护甲 / armor 2 |
| 一张商店卡 / One shop card | ≈ 3 场普通战斗的金币 / ≈ gold from 3 normal fights |

**画画加成也会放大数值 / Drawing bonuses scale numbers too**：形似最高 ×1.20，笔法每段最多 +2，构图最多 +2 格挡（见 `LIKENESS_TIERS` 等）。平衡时要考虑“画得很好”和“画得一般”两种情况。
Likeness goes up to ×1.20, Fluency up to +2 per hit, Composition up to +2 Block (see `LIKENESS_TIERS` etc.). Balance for both a great drawing and an average one.

### 3.4 改完之后 · After changing numbers

1. 运行游戏试玩 / Playtest: `.venv/bin/python main.py`
2. 运行测试 / Run the tests: `.venv/bin/python -m unittest discover tests`

**注意 / Note:** `tests/test_combat.py` 和 `tests/test_relics.py` 按设计文档检查具体数值（例如“剑打 10”）。如果你**有意**改了某个数值，对应的测试会失败，请把测试里的期望值一起改掉。
`tests/test_combat.py` and `tests/test_relics.py` check the exact design-doc numbers (e.g. "Sword deals 10"). If you change a value **on purpose**, the matching test will fail; update the expected value in the test too.

### 3.5 加一张新卡 · Adding a new card

1. `config/balance.py` → `CARDS` 里加数值 / add its numbers, e.g. `"hammer": dict(cost=1, hits=(10,), chances={"stun": 0.5}),`
2. `game/data/cards.py` 里用 `_add(...)` 加名字、类别、卡面文字、画法提示 / add name, category, card text and drawing tips with `_add(...)`. 卡面文字可用占位符 / card text placeholders: `{hit}` `{n}` `{total}` `{later}` `{block}` `{keep}` `{hp}` `{ap}` `{draw}` `{heal}` `{burn}` `{stun}` `{paralyze}` `{wet}`
3. 如果要放进起始牌组，改 `CHARACTERS` 的 `starting_deck` / to put it in a starting deck, edit `starting_deck` in `CHARACTERS`
4. 下载新类别的数据 / download the new category: `.venv/bin/python tools/download_quickdraw.py --only hammer`（训练用再加 / add `--bitmaps` for training data）
5. 删掉 `data/cache/` 让识别模板重建，并重新训练你的模型 / delete `data/cache/` so templates rebuild, and retrain your model
6. 如果是全新的效果（不是伤害 / 格挡 / 概率 / 抽牌 / 回复），需要在 `game/combat/battle.py` 的 `play()` 里写结算逻辑 / a brand-new kind of effect needs logic in `play()` in `game/combat/battle.py`

类别名必须是 Quick, Draw! 的 345 个类别之一，并尽量选和现有卡牌长得不像的（例如 sun 容易和 wheel 混）。
The category must be one of Quick, Draw!'s 345 categories; pick one that doesn't look like existing cards (e.g. sun is easily confused with wheel).

---

## 4. 手绘识别 · Drawing recognition

默认自动加载 CNN 权重，缺少权重时使用模板识别。第 22 类 `scribble` 用于识别随机涂鸦。战斗中识别为涂鸦、形似度低于 24% 或识别结果与所选手牌不符时，可以免费重画。遗物只有一次提交机会，识别类别匹配且评级达到 A 或 S 才能领取。详见 [识别模型](models/README.md) 和 [数据说明](data/README.md)。

The game loads the CNN automatically and falls back to template matching. Redraw for free if the result is a scribble, falls below 24% similarity, or differs from your selected card. You have one attempt to match the relic and earn an A or S.

---

## 5. 操作 · Controls

| 场景 / Screen | 操作 / Controls |
|---|---|
| 地图 / Map | 左键发光节点前往；左键 / 右键远处节点规划路线；左下角工具在地图上做记号 / click a glowing node to travel; click a distant node to plan a route; bottom-left tools to doodle on the map |
| 战斗 / Battle | 点卡牌或 1-9：按卡面作画；D：自由作画；点怪物 / Tab：选目标；E：结束回合 / click a card or 1-9 to draw it; D for free drawing; click an enemy / Tab to target; E to end the turn |
| 画板 / Drawing pad | Z 撤销 undo，C 清空 clear，G 临摹虚影 trace guide，Enter / Space / 右键 right-click 完成 finish，Esc 取消 cancel |
| 评分弹窗 / Grading popup | Enter 释放 cast，R 重画 redraw，Esc 取消 cancel |

---

## 6. 数据集与许可 · Dataset & licenses

- Quick, Draw! 数据集 / dataset: Google, CC BY 4.0 — https://github.com/googlecreativelab/quickdraw-dataset
- 字体 / Fonts: Patrick Hand, ZCOOL KuaiLe — SIL OFL 1.1（`assets/fonts/`）
