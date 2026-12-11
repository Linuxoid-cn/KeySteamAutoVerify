# AGENTS.md — AI 开发规范与上下文读取规则

> 本文件是本项目的「机器可读入口」。任何 AI 助手（或新加入的人类开发者）在动手改代码前，
> **先按第 1 节的顺序读完上下文**，再按第 3 节的规范写代码，按第 6 节的方式验证，按第 7 节更新记忆。

---

## 1. 上下文读取规则（每次会话开始必须执行）

按顺序读，读到能回答「现在要改什么」即可停：

| 顺序 | 文件 | 读它来回答 |
|---|---|---|
| 1 | `PROJECT.md` | 这是什么项目、现在是什么版本、当前进度到哪 |
| 2 | `ARCHITECTURE.md` | 代码怎么分层、改动该落在哪个模块 |
| 3 | `DECISIONS.md` | 哪些设计是**故意**这么做的（别"顺手优化"掉） |
| 4 | `TODO.md` | 当前待办与已知问题，避免重复劳动 |
| 5 | `CHANGELOG.md` | 最近几次改了什么（只看最新 1~2 个版本） |

补充规则：

- 只读**需要的**源码文件，不要一次性把 `src/` 全读进上下文（17 个模块 ≈ 170 KB）。
- 改任何模块前，先看该模块顶部 docstring —— 那里记录了实测结论与踩过的坑。
- 与用户对话中得到的**新事实**（接口参数、界面名称、行为变化）必须落到 `DECISIONS.md` 或模块 docstring，
  不要只留在对话里。
- 记忆文件与代码冲突时，以**运行时实测**为准，并立刻修正记忆文件。

---

## 2. 项目地图（目录职责）

```
KeySteamAutoVerify/
├── AGENTS.md          # ← 本文件：AI 规范 + 上下文规则
├── PROJECT.md         # 项目核心信息、能力清单、当前进度
├── ARCHITECTURE.md    # 技术架构、数据流、模块职责
├── TODO.md            # 任务清单与已知问题
├── DECISIONS.md       # 架构决策记录（ADR）
├── CHANGELOG.md       # 逐版本变更记录（对外可读）
├── README.md          # 面向用户的使用说明（中/英）
│
├── src/               # 运行时代码（唯一的产品代码目录）
│   ├── main.py        # CLI 入口 / 流程编排（无参数 → wizard）
│   ├── wizard.py      # 双击运行的 5 步交互向导
│   ├── config.py      # config.json 读写与环境变量解析
│   ├── locate.py      # 定位 KeySteam 安装位置（注册表/进程/常见目录）
│   ├── app.py         # 启动/接管 KeySteam，填码提交
│   ├── ui.py          # UIA 门面（选择后端）
│   ├── uia.py         # 原生 comtypes UIA 后端
│   ├── uia_ps.py      # PowerShell + .NET UIA 后端（打包环境兜底）
│   ├── qr.py          # 二维码截图 + OpenCV 解码
│   ├── screencap.py   # PrintWindow / BitBlt 抓图
│   ├── resolver.py    # 跳板页 BigInt-LCG 工作量证明
│   ├── quark.py       # 夸克网盘客户端（分享/转存/下载/清理）
│   ├── code_extract.py# 压缩包解包与 6 位码提取
│   ├── browser_cookie.py     # 直读浏览器 cookie 数据库（旧方案，保留）
│   ├── browser_login.py      # 默认浏览器 + 轮询导出（旧方案，保留）
│   ├── browser_login_cdp.py  # 独立 profile + CDP 取 cookie（现用）
│   └── console_ui.py  # 控制台输出、配色、倒计时
│
├── tests/             # 离线回归测试（不联网、不碰真实账号）
│   ├── run_all.py     # 一次性跑完全部测试
│   ├── test_quark_flow.py        # mock 网盘：验证"每次拿新包 + 清理"
│   ├── test_quark_resilience.py  # 风控识别 / 错误摘要 / 换 cookie 重试
│   └── test_locate.py            # 路径解析 / exe 探测
│
├── tools/
│   └── check-clean.ps1      # 提交前扫描凭据泄漏（cookies/token/绝对路径）
│
├── build.bat          # PyInstaller onedir 打包（Windows）
└── cookies.example.json     # 凭据文件模板（真实 cookies.json 永不入库）
```

新增代码一律放 `src/`；测试放 `tests/`；**不要在根目录堆新脚本**。

---

## 3. 编码规范

### 3.1 语言与运行环境

- Python **3.12**（`pyinstaller 6.x` 打包），Windows x64 only，`from __future__ import annotations` 开头。
- 依赖白名单（不要引入新的重依赖）：
  `opencv-python-headless` `numpy` `requests` `websocket-client` `pillow`
  `uiautomation` `comtypes` `cryptography` `pyinstaller`。
  能用标准库就别加依赖（`winreg` / `ctypes` / `zipfile` / `subprocess` 都是首选）。

### 3.2 文案与日志

- **面向用户的输出一律中文**（`log()`、`console_ui`、argparse help）。
- 日志统一前缀，便于 grep：

  | 前缀 | 含义 |
  |---|---|
  | `[定位]` | 找 KeySteam 安装位置 |
  | `[进程]` / `[启动]` / `[界面]` | 进程与窗口 |
  | `[二维码]` / `[解析]` | 二维码与跳板页 |
  | `[夸克]` | 网盘交互 |
  | `[cookies]` / `[浏览器]` | 登录态 |
  | `[提取]` / `[填码]` / `[提交]` | 提交链路 |
  | `[完成]` / `[失败]` | 结果 |

- 异常信息要能指导用户下一步动作（"请重新登录""请先打开 KeySteam"），不要裸抛 traceback。
- 自定义异常：`quark.QuarkError`、`resolver.ResolveError`、`browser_login_cdp.CookieError`。
  新增错误类型时在 `DECISIONS.md` 记一笔。

### 3.3 硬性禁令

1. **不写死本机路径**：默认值用 `%LOCALAPPDATA%` 等环境变量（`config.resolve()` 会展开），
   需要 exe 路径时走 `locate.find()`。
2. **不提交任何凭据**：`cookies.json`、`config.json`、`*.local.json`、`*.log` 已被 `.gitignore` 排除，
   永远不要 `git add -f`。提交前跑 `tools/check-clean.ps1`。
3. **不改 KeySteam 本体**：不 patch 它的文件、不注入进程、不伪造服务端票据。
   本项目只做「GUI 自动化 + 官方渠道取码」。
4. **不破坏一键体验**：双击（无参数）必须仍然走 `wizard.run_wizard()`；新增开关一律给默认值。
5. **不引入后台常驻**：没有计划任务、没有开机自启、没有静默网络上报。

### 3.4 兼容性红线（改这些前先看 DECISIONS）

- `app.launch()` 必须经 `explorer.exe` 间接启动（ADR-007）。
- `quark.delete_items()` 的 body 只能是 `{"action_type":2,"filelist":[...],"exclude_fids":[]}`（ADR-005）。
- 取码必须走「唯一临时目录 → 下载 → 立即删除」，不允许回退到根目录转存（ADR-005）。
- `app.attach()` 的"就绪"判据：`gate_visible` 或 `qr` 或控件数 ≥ 20（ADR-011）。
- 风控必须是 `QuarkChallenge` + `on_challenge` 重试路径，不许退化成"重新登录"或直接报错（ADR-014）。
- CDP 导出 cookie 必须按域过滤（quark / uc.cn / ucweb），不许去取全量（ADR-014）。

---

## 4. 本地开发

```powershell
# 依赖
pip install opencv-python-headless numpy requests websocket-client pillow `
            uiautomation comtypes cryptography pyinstaller

# 运行（双击等价物）
python -m src.main

# 只看界面结构（排错最常用，不提交验证码）
python -m src.main --probe

# 离线回归测试
python tests/run_all.py
```

打包：

```powershell
.\build.bat          # 或 README 里的 PyInstaller 命令行
```

产物：`dist\KeySteamAutoVerify\`（**onedir**，不要改回 onefile，见 ADR-009）。

---

## 5. 改动落点速查

| 想改什么 | 改哪里 |
|---|---|
| 界面控件名变了 / 找不到弹窗 | `src/uia.py`、`src/uia_ps.py` 的控件匹配逻辑 |
| 二维码识别失败 | `src/qr.py`（增强轮次）、`src/screencap.py`（抓图方式） |
| 跳板页算法变了 | `src/resolver.py` |
| 网盘接口变了 | `src/quark.py`（先跑 `--clean-drive` 验证写权限） |
| 验证码提取规则 | `src/code_extract.py` |
| 启动/定位/提交 | `src/app.py`、`src/locate.py` |
| 提示文案与流程 | `src/wizard.py`、`src/console_ui.py` |
| 新开关 | `src/main.py`（argparse）+ `config.DEFAULT` + README 参数表 |

---

## 6. 验证清单（提交前必做）

1. `python -m compileall -q src` —— 语法/缩进错误（0 错误）。
2. `python tests/run_all.py` —— 离线回归必须全绿。
3. `--probe` 手动确认：能连上 KeySteam、能识别弹窗/二维码元素。
4. 若改了取码链路：`--clean-drive` + 一次真实 `--dry-run`（拿到码但不提交）。
5. `powershell -File tools/check-clean.ps1` —— 无凭据泄漏。
6. 改了打包相关：重新 `build.bat`，确认 `dist` 能启动且 `_internal` 未被 KeySteam 占用。

失败就先修，**不要提交红的构建**。

---

## 7. 提交规范

- Conventional Commits，subject 用中文写清做了什么：
  `fix(quark): 修正删除接口参数（filelist）`、`feat(locate): 自动定位安装位置`。
- 正文列要点与验证方式（怎么测的、看到什么结果）。
- 一个提交只做一件事；文档与代码可同提交，但不要混无关改动。
- 推送前：`git status` 干净、`check-clean.ps1` 通过、`tests/run_all.py` 全绿。

---

## 8. 记忆维护规则（**最重要**）

每次改动收尾时，按下表更新记忆文件 —— 漏更新等于这次改动没做完：

| 触发条件 | 必须更新 |
|---|---|
| 新增/删除功能、版本号变化 | `PROJECT.md`（能力清单 + 进度）、`CHANGELOG.md` |
| 任何用户可见变化 | `CHANGELOG.md`（写"对用户意味着什么"） |
| 分层/数据流/模块职责变化 | `ARCHITECTURE.md` |
| 做了"非显然"的技术选择，或踩坑后改了实现 | `DECISIONS.md`（新增 ADR，编号递增，**不要删旧的**，改成 `已废弃`） |
| 开始/完成/放弃某个任务 | `TODO.md`（勾选或移入归档） |
| 发现新坑、新的实测结论 | 对应模块 docstring + `DECISIONS.md` |

写 ADR 的模板：

```markdown
### ADR-0NN 标题
- **日期**：YYYY-MM-DD
- **状态**：采纳 / 已废弃（被 ADR-0MM 取代）
- **背景**：为什么必须做选择（实测到的问题）
- **决策**：具体怎么做
- **理由**：为什么选它，放弃了哪些方案
- **后果**：带来的约束、需要维护的地方
```

---

## 9. 已知的坑（改代码前先读）

| 坑 | 事实 | 出处 |
|---|---|---|
| 同名旧包 | 验证码包 20 分钟换内容但**文件名不变**；转存到根目录会命中旧包 → "验证码失效" | ADR-005 |
| 删除参数 | `/file/delete` 只认 `filelist`；`filelist` 与 `current_dir_fid` **不能同时给**（两种 14001 都踩过） | ADR-005 |
| 控件树延迟 | 刚启动时窗口先出现、控件树只有 1 个壳控件，不能当成"已连接" | ADR-011 |
| 弹窗延迟 | 启动后 1~2 秒才画验证弹窗，立刻判断会误判"已解锁" | ADR-011 |
| DLL 依赖 | 打包版直接 `Popen` 拉起 KeySteam → 它从我们的 `_internal` 加载 `VCRUNTIME140.dll`，既依赖我们又锁文件 | ADR-007 |
| 浏览器抢占 | Chromium 运行中独占 cookie 数据库（WinError 32），只能走独立 profile + CDP | ADR-004 |
| 风控页 | 夸克返回 `acw_sc__v2` / HTML / 人机验证 → 抛 `QuarkChallenge`，由 `on_challenge` 刷新登录态并重试一次（ADR-014）；错误只报 `code/message`，绝不整块 JSON 打屏 |
| 登录态混入杂物 | 独立 profile 里会有 Bing（`.MSA.Auth`、`SRCHHPGUSR`）等无关 cookie；CDP 导出已按域过滤，别把这个过滤去掉 |

---

## 10. 与用户沟通的默认姿势

- 结论先行：先给"做了什么/查到什么"，再给细节。
- 报错要给出**下一步动作**，不要只说"失败了"。
- 涉及凭据的操作（登录、导出 cookie）必须说明数据落在哪里、是否入库。
- 用户是个人开发者（Kernix），偏好中文、直接、可执行的答复。
