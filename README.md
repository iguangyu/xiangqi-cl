# xiangqi-cl

终端里的中国象棋。零依赖，只用 Python 标准库，`pip install` 一行装好就能下。  
默认是 Python 控制台风格（`>>>` 提示符 + pandas 风格的棋盘），带 ANSI 颜色。  
支持**局域网双人联机**（一个 `ip:port` 就是一个房间）。

```bash
pip install xiangqi-cl

xiangqi-cl                                # 单机：你执红，电脑执黑
xiangqi-cl --serve --port 8080            # 开一个联机房间
xiangqi-cl --join 192.168.1.10:8080       # 连进朋友的房间
```

```
>>> import xq
>>> g = xq.Game()
>>> g.df
 9    c  m  x  s  k  s  x  m  c
 8    .  .  .  .  .  .  .  .  .
 7    .  p  .  .  .  .  .  p  .
 6    b  .  b  .  b  .  b  .  b
 5    .  .  .  .  .  .  .  .  .
 4    .  .  .  .  .  .  .  .  .
 3    B  .  B  .  B  .  B  .  B
 2    .  P  .  .  .  .  .  P  .
 1    .  .  .  .  .  .  .  .  .
 0    C  M  X  S  K  S  X  M  C
      a  b  c  d  e  f  g  h  i
>>>
```

棋盘朝向跟着执棋方走：**红方看到红在下、黑在上；黑方看到黑在下、红在上**  
（相当于棋盘整体旋转 180°，坐标标签跟着转）。横轴 `a`–`i` 始终显示在棋盘**下方**。

棋子字母用拼音首字母，大写红方、小写黑方：

| 棋子 | 帅/将     | 仕/士     | 相/象     | 马       | 车       | 炮       | 兵/卒     |
| -- | ------- | ------- | ------- | ------- | ------- | ------- | ------- |
| 字母 | `K`/`k` | `S`/`s` | `X`/`x` | `M`/`m` | `C`/`c` | `P`/`p` | `B`/`b` |

（帅/将用 `K`/`k`，避免和仕/士的 `S`/`s` 冲突。）

## 安装

```bash
pip install xiangqi-cl        # 从 PyPI 安装（需要 Python 3.7+）
```

装好后有 `xiangqi-cl` 和 `xiangqi` 两个等价命令，也可以用 `python -m xq`。

仓库内不安装也能直接跑：

```bash
python main.py                # 等价于 xiangqi-cl
python -m xq                  # 等价于 xiangqi-cl
```

开发时想改完立刻生效：`pip install -e .`。

## 用法

| 命令                                       | 说明                            |
| ---------------------------------------- | ----------------------------- |
| `xiangqi-cl`                             | 你执红，电脑执黑，搜索深度 4               |
| `xiangqi-cl --depth 5`                   | 电脑更强，也更慢（约 2 秒一步）             |
| `xiangqi-cl --black`                     | 你执黑，电脑先走                      |
| `xiangqi-cl --ascii`                     | 棋子用 `CMXSKSXMC` 字母，老终端或编码不对时用 |
| `xiangqi-cl --fen "<FEN>"`               | 从指定局面开始                       |
| `xiangqi-cl --no-color`                  | 关掉颜色                          |
| `xiangqi-cl --skin python`               | Python 控制台风格（默认）              |
| `xiangqi-cl --skin term`                 | 原生棋盘                          |
| `xiangqi-cl --color`                     | 强制彩色输出（管道里也带颜色）               |
| `xiangqi-cl --skins`                     | 列出所有皮肤                        |
| `xiangqi-cl --serve --port 8080`         | 开一个联机房间（一个端口一个房间）             |
| `xiangqi-cl --serve --ports 10000-12000` | 一次开一片房间，每个端口一个                |
| `xiangqi-cl --join <IP>:<PORT>`          | 加入联机房间                        |
| `xiangqi-cl --name <昵称>`                 | 联机昵称（不填会问）                    |
| `xiangqi-cl -v`                          | 显示版本                          |

需要 Python 3.7+（用到了 `sys.stdout.reconfigure`）。仓库里的 `python main.py`  
支持完全相同的参数。

## 联机双人对战

**一个 `ip:port` 就是一个房间**，服务器自己不占座位，只是托管棋局。

```bash
# 本机开一个房间（默认端口 8080，监听 0.0.0.0）
xiangqi-cl --serve --port 8080
# 朋友连进来，地址就是房间号
xiangqi-cl --join 192.168.1.10:8080 --name 小明
# 一次开一片，每个端口一个独立房间（公网场景）
xiangqi-cl --serve --ports 10000-12000
```

- 先入座的是**红方**（先走），第二个是**黑方**；**两人到齐自动开局**
- **各自看到自己一方在下**：红方视角红在下，黑方视角黑在下（棋盘旋转 180°，  
  横轴标签跟着转，比如黑方看到的横轴是 `i  h  g  f  e  d  c  b  a`）
- 人不够会一直等着：敲 `s` 让电脑补位先开局，`q` 退出
- 人满了或者正在游戏中会直接告诉你（`full`），换个端口再试即可
- 中途断线：**电脑托管**这个座位，棋局继续
- 一局结束展示结果几秒，然后自动回到房间、自动开下一局
- 超时（默认 120 秒）没走子会自动帮你走一步
- 走子由服务端校验，轮到谁、棋盘长什么样，两边看到的完全一致
- 联机里不能悔棋 / 重开（`u` / `n` 会提示）；`resign` 认输

换皮肤、`reveal`、`redraw`、`df` / `hist` / `pieces` 这类查看命令、`h` 提示  
都是纯本地的，**任何时刻都能用**，不用等你的回合。

服务端启动时会打印本机局域网 IP 和可直接复制的 `--join` 命令。  
Windows 首次开房防火墙可能弹窗，允许「专用网络」即可。

## 发布到 PyPI

包名 `xiangqi-cl` 在 PyPI 上未被占用。发布前先本地验证：

```bash
pip install build twine
python -m build                 # 生成 dist/xiangqi-cl-<版本>-py3-none-any.whl 和 .tar.gz
twine check dist/*
pip install dist/xiangqi-cl-*.whl     # 本地装一遍确认命令可用
xiangqi-cl --version
```

正式发布（需要 PyPI 账号和 API token，第一次会提示输入）：

```bash
twine upload dist/*            # 用户名填 __token__，密码填 pypi-... 的 token
```

之后任何人 `pip install xiangqi-cl` 就能用。发新版时改 `xq/__init__.py` 里的  
`__version__`（`pyproject.toml` 会动态读取它），重新 `python -m build` 再上传。

## 怎么走子

三种写法，随便挑：

```
h2e2              直接写起止格
mv h2 e2          带个 mv，像在敲 shell
炮二平五           中文记谱
```

也可以分两步：先敲 `h2` 选中，棋盘上会**高亮选中的棋子**并用 `*` 打出可走点  
（吃子格变绿），再敲目标格；再敲一次同一个格子取消选中。联机同样支持。

走错棋、选到空格或对方棋子、乱敲记谱，都会用 **Python traceback 风格的英文报错**  
（pandas 控制台那种），程序不会退出：

```
>>> e2e5
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
ValueError: illegal move: e2e5
>>> a5
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
ValueError: no piece at a5
>>> e2
>>> g.df
 2    .  P  *  *  P  *  *  *  *
 1    .  .  .  .  *  .  .  .  .
# selected e2, 8 legal moves
```

除了 `q` / `quit` / `exit`，任何输入（包括乱输）都不会让程序报错退出。

| 命令       | 说明               |
| -------- | ---------------- |
| `h`      | 让电脑给个建议（联机仅轮到你时） |
| `u`      | 悔棋，退回到你走之前（仅单机）  |
| `n`      | 重开（仅单机）          |
| `f`      | 打印当前 FEN         |
| `resign` | 认输（仅联机）          |
| `?`      | 帮助               |
| `q`      | 退出               |

## 坐标

坐标始终是 ICCS：`a0` 是红方左下角，`i9` 是黑方右上角。

- 文件 `a`–`i`、行 `0`–`9` 都按红方视角定义，输入坐标时不用关心自己执哪方
- 显示时按你的视角旋转：红方看到行 `9` 在上、横轴 `a`–`i`；黑方看到行 `0` 在上、  
  横轴 `i`–`a`（坐标标签和实际位置一一对应）
- 行 `0`–`9` 从红方底线数起

所以红帅开局在 `e0`，黑将在 `e9`，红炮在 `b2` / `h2`。单机 `--black` 时你执黑，  
棋盘同样会翻成黑在下。

中文记谱的列号按各自视角数：红方从右往左 `一`–`九`，黑方从右往左 `1`–`9`。同一个位置，红黑两方的列号加起来正好是 10。

黑方视角的棋盘（`bottom=BLACK`）长这样：

```
 0    C  M  X  S  K  S  X  M  C
 1    .  .  .  .  .  .  .  .  .
 2    .  P  .  .  .  .  .  P  .
 3    B  .  B  .  B  .  B  .  B
 4    .  .  .  .  .  .  .  .  .
 5    .  .  .  .  .  .  .  .  .
 6    b  .  b  .  b  .  b  .  b
 7    .  p  .  .  .  .  .  p  .
 8    .  .  .  .  .  .  .  .  .
 9    c  m  x  s  k  s  x  m  c
      i  h  g  f  e  d  c  b  a
```

## Python 控制台

默认就是 Python REPL 风格：`>>>` 提示符，棋盘按 pandas DataFrame 的样子打印，带 ANSI 颜色（红方棋子红、黑方蓝、空位灰），横轴 `a`–`i` 在最下方。

```
>>> import xq
>>> g = xq.Game()
>>> g.df
 9    c  m  x  s  k  s  x  m  c
 8    .  .  .  .  .  .  .  .  .
 7    .  p  .  .  .  .  .  p  .
 6    b  .  b  .  b  .  b  .  b
 5    .  .  .  .  .  .  .  .  .
 4    .  .  .  .  .  .  .  .  .
 3    B  .  B  .  B  .  B  .  B
 2    .  P  .  .  .  .  .  P  .
 1    .  .  .  .  .  .  .  .  .
 0    C  M  X  S  K  S  X  M  C
      a  b  c  d  e  f  g  h  i
>>> h2e2
>>> g.move('h2e2')
Move(from_='h2', to_='e2', turn='b', ply=1, check=false)
>>> g.df
...
```

走子后自动输出 `Move(...)` 和最新棋盘。

### pandas 风格查看命令

| 命令                         | 说明                          |
| -------------------------- | --------------------------- |
| `g.df` / `df`              | 整盘                          |
| `g.loc[2]` / `loc 2`       | 第 2 行（a–i 九个格）              |
| `g['e']` / `g.e` / `col e` | e 列                         |
| `g.loc[2,'e']` / `at 2 e`  | 单格                          |
| `g.pieces()` / `pieces`    | 棋子清单（32 行），可加 `'r'` / `'b'` |
| `g.info()` / `info`        | 棋盘结构（列数、dtype）              |
| `g.hist()` / `hist`        | 着法历史                        |
| `g.head(5)` / `head 5`     | 最近 5 步                      |
| `g.shape` / `shape`        | `(10, 9)`                   |

`skin term` 切回原生棋盘，`reveal` 看一次原生棋盘，`redraw` 重画。

## 规则实现情况

已经按中国象棋规则实现：

- 车直线、马走日带马腿、象走田带象眼且不过河、士将限九宫
- 炮平移不隔子、吃子必须隔一个
- 兵/卒过河后才能横走
- 将帅照面判非法（不是生成飞将吃子，而是走完自查）
- 将死判负
- **困毙判负**（无子可动是输，不是和棋——这点跟国际象棋相反）
- 同一局面出现三次判和

还没做：

- 长将判负（目前会走到三次重复判和）
- 长捉、一将一捉
- 六十回合自然限着

## 电脑对手

alpha-beta 搜索，默认深度 4，开局 0.2 秒、中局通常 1 秒内一步。  
联机里的托管电脑和超时自动走子默认深度 3（服务端 `--depth` 可调）。

评估只有三样：子力、兵过河加分、马炮占中。够陪练，不是引擎。想要更强的棋力，加位置价值表比加深搜索划算得多。

深度 2 的对弈会走出「自己把自己走死」的棋，所以默认给到 4。

## 测试

```bash
python tests/test_perft.py 3     # 走法生成，秒级
python tests/test_perft.py 4     # 深度 4，约 20 秒
python tests/test_rules.py       # 规则与状态
python tests/test_skins.py       # 伪装皮肤自洽、棋盘朝向与横轴位置
python tests/test_net.py         # 联机：入座、走子校验、托管、认输、重开
python tests/test_cli.py         # 交互命令回归：除 q/quit 外任何输入都不报错退出
```

perft 是走法生成的硬指标，初始局面的标准数字：

| 深度 | 节点数       |
| -- | --------- |
| 1  | 44        |
| 2  | 1,920     |
| 3  | 79,666    |
| 4  | 3,290,240 |

跑不对就是走法生成有 bug，比写一百个用例都管用。

## 结构

```
pyproject.toml     PyPI 打包配置（pip install xiangqi-cl）
main.py            仓库内直接运行的薄壳（python main.py）
xq/
  __init__.py      版本号
  __main__.py      python -m xq 入口
  cli.py           命令行入口：参数解析、单机对局、--serve / --join 分发
  board.py         棋盘表示、FEN、将帅照面判定
  moves.py         走法生成（gen 伪合法 / legal 真合法）、perft
  notation.py      中文记谱解析与生成
  game.py          对局状态：走子、悔棋、胜负
  ai.py            alpha-beta + 评估
  render.py        终端棋盘渲染（按视角：红在下或黑在下，横轴在下方）
  skins.py         Python 控制台皮肤：DataFrame 输出、pandas 风格命令
  commands.py      输入解析（本地与联机共用）
  console.py       控制台公共工具：清屏、画一屏
  net/x
    proto.py       TCP 按行 JSON 协议
    server.py      房间服务端（一端口一房间、权威棋盘、托管、超时）
    client.py      联机客户端（本地命令 + 走子）
tests/
  test_perft.py
  test_rules.py
  test_skins.py
  test_net.py
  test_cli.py
```

分层的用意：`board` 只管坐标和棋盘，`moves` 只管走法，`game` 只管状态流转，`render` 只管画。换渲染方式（比如加颜色主题、改成网页）不用碰前三个。

`gen()` 和 `legal()` 故意分开：perft 的标准数字是按「伪合法 + 走完自查」统计的，混在一起就没法对着标准值校验了。

联机协议是纯标准库 TCP + 按行 JSON：客户端只发走子请求，服务端是唯一权威。  
房间状态流转都在 `xq/net/server.py` 的 `Room` 里，客户端只是渲染 + 发请求，  
所以服务端可以同时开任意多个端口（每个端口一个独立 `Room`）。
