# ARCHITECTURE.md — 技术架构

> 读它来回答：代码怎么分层、一次运行的数据怎么流动、改动该落在哪个模块、失败时怎么降级。

## 1. 总览

单进程、无服务端、无数据库的 Windows 桌面自动化工具。所有状态都在两个 JSON 文件里
（`config.json` 配置 + `cookies.json` 登录态），其余都是过程数据。

```
                 ┌──────────────────────────────────────────────┐
   双击 / CLI ──▶ │ main.py  (argparse → run(args))              │
                 │   └─ 无参数 → wizard.run_wizard()  ← 默认路径 │
                 └───────────────┬──────────────────────────────┘
                                 │
        ①定位+启动               ▼
   locate.find() ──▶ app.ensure_window() ──▶ [KeySteam 进程/窗口]
                                 │
        ②读二维码                ▼
   ui.snapshot() ──▶ qr.grab_qr_from_element() ──▶ screencap(PrintWindow)
                                 │                      └─ cv2.QRCodeDetector
        ③解跳板页                ▼
   resolver.resolve(qr_text)  ── BigInt-LCG PoW ──▶ https://pan.quark.cn/s/xxxx
                                 │
        ④取码                    ▼
   quark.Quark(cookies)  ── 转存到 run-* 临时目录 ──▶ 下载 .zip
        │                         └─ 下载完 finally 删除目录
        └─ code_extract.extract_codes() ──▶ 6 位数字
                                 │
        ⑤提交                    ▼
   app.fill_and_submit(hwnd, code) ── UIA ValuePattern + InvokePattern
                                     └─ 轮询 gate_visible == False → 成功
```

## 2. 分层

| 层 | 模块 | 职责 | 依赖方向 |
|---|---|---|---|
| **入口层** | `main.py` / `wizard.py` | 参数解析、步骤编排、用户提示 | → 所有下层 |
| **应用层** | `app.py` / `locate.py` | 进程与窗口生命周期、填码提交 | → ui / win32 |
| **领域层** | `qr.py` `resolver.py` `quark.py` `code_extract.py` | 二维码、PoW、网盘、解包（纯逻辑，可离线测试） | → 标准库 + requests/cv2 |
| **适配层** | `ui.py` `uia.py` `uia_ps.py` `screencap.py` | Win32/UIA 的具体实现，可切换后端 | → comtypes / PowerShell |
| **登录层** | `browser_login_cdp.py`（现用）/ `browser_cookie.py` + `browser_login.py`（旧） | 取夸克 cookie | → 注册表 / CDP / sqlite |
| **表现层** | `console_ui.py` | 颜色、步骤、倒计时 | 无 |

约定：**领域层不 import 适配层**，因此 `quark.py` / `resolver.py` / `code_extract.py` 可以在没有
KeySteam、没有桌面的环境下被 `tests/` 直接驱动。

## 3. 模块职责

| 模块 | 关键函数 | 说明 |
|---|---|---|
| `main.py` | `run(args)` / `main()` | CLI 编排：`--probe` `--qr-only` `--resolve-only` `--dry-run` `--manual` `--code` `--restart` `--no-launch` `--login` `--clean-drive` `--keep-code` `--selftest` `--log` |
| `wizard.py` | `run_wizard()` | 5 步：1 启动/接管 → 2 读二维码 → 3 检查登录 → 4 取码 → 5 提交 |
| `locate.py` | `find()` / `default_browser()`(在登录层) | 顺序：`config` → `process` → `registry` → `common` → `path`，返回 `(path, code)`，`describe(code)` 出人话 |
| `app.py` | `ensure_window()` `attach()` `wait_for_gate()` `launch()` `fill_and_submit()` | 进程管理 + 提交 + 成功判定（`_ERROR_WORDS`） |
| `ui.py` | `snapshot()` `window_handle()` `reload_qr()` `set_code()` `click_submit()` | 后端门面（`USE_PS`） |
| `uia.py` | comtypes `IUIAutomation` | 原生后端；`_window_pid()` 供 kill 兜底 |
| `uia_ps.py` | `run("find")` | 打包环境退化时改用 PowerShell + .NET UIA |
| `qr.py` | `grab_qr_from_element()` | 多轮增强：放大 2/3/4/6x、四档二值化、反色 |
| `screencap.py` | PrintWindow / BitBlt | 被遮挡也能抓 |
| `resolver.py` | `resolve(text)` | 手机 UA 拉页面 → 解析 `x=(x*a+c)%m` → 迭代 → POST 取真实网盘地址 |
| `quark.py` | `fetch_code_zip()` `clear_legacy_code_files()` `delete_items()` | 网盘客户端，**删除只传 `filelist`** |
| `code_extract.py` | `extract_codes()` `pick_code()` | zip/rar/7z（7-Zip 兜底）+ 正则 + 可选 OCR |
| `browser_login_cdp.py` | `login_and_capture()` `default_browser()` `_candidates()` | 独立 profile + CDP，`preferred="auto"` |
| `config.py` | `load/save/resolve` | `resolve()` 展开 `%VAR%` 与 `~` |

## 4. 配置项（`config.json`，首次运行自动生成）

| Key | 默认 | 说明 |
|---|---|---|
| `keysteam_exe` | `%LOCALAPPDATA%\KeySteam\keysteam.exe` | 定位不到时的兜底，命中后会被 `locate` 写回绝对路径 |
| `cookies_file` | `cookies.json` | 相对 exe 目录 |
| `debug_port` | `9222` | 预留（CDP 登录用 9333 固定） |
| `quark_save_dir` | `KeySteam验证码` | 临时目录的父目录，每次在其下建 `run-*` |
| `quark_cleanup` | `true` | 取码后删临时目录 + 清历史残留 |
| `auto_launch` | `true` | 没开就自动启动 |
| `launch_wait_seconds` | `75` | 启动后等窗口的最长时间 |
| `browser_preference` | `auto` | `auto` / `chrome` / `edge` / 绝对路径 |
| `open_browser_on_fail` | `true` | 自动取码失败 → 转手动下载模式 |
| `download_watch_seconds` | `180` | 手动模式监视下载目录时长 |
| `auto_close_keysteam` | `true` | 预留 |
| `login_wait_seconds` | `180` | 等待用户登录夸克 |

## 5. 数据流细节

### 5.1 二维码 → 分享地址

1. `ui.snapshot()` 用 UIA 语义找三类控件：窗口 `KeySteam 验证`、图片 `验证码分享链接二维码`、
   输入框 `输入中间 6 位数字`、按钮 `验证`（**不依赖坐标/版本号**）。
2. `qr.grab_qr_from_element()`：先把元素 rect 交给 `screencap`（PrintWindow），再对位图做增强后用
   `cv2.QRCodeDetector` 解码；失败会重试并返回诊断信息。
3. `resolver.resolve()` 拿到 `key.steamofl.com/q/<id>`：页面用桌面 UA 会 403，需手机 UA；
   页面内 JS 执行 `x=(x*a+c)%m` 迭代 n 次，把结果 POST 回去才返回真实 `pan.quark.cn/s/<share>`。

### 5.2 网盘取码（本项目的核心修复点）

```
find_code_zip(share_url)          # 匿名可读：stoken + 目录浏览
   ↓
ensure_folder("KeySteam验证码")   # 根目录下固定的父目录
   ↓
mkdir("run-YYYYmmdd-HHMMSS-xxxxxx")   # 每次全新空目录（并发/连跑都不撞）
   ↓
save_share(to_pdir_fid=run_dir)   # 只往这个空目录转存 → 不可能是旧包
   ↓
_locate_saved() → _download()     # 在目标目录内定位，匹配不到取最新 zip
   ↓
finally: _delete_tree(run_dir)    # 成功失败都删；再 _sweep_runs() 清历史 run-*
```

为什么必须这样：压缩包**内容约 20 分钟刷新但文件名不变**，旧的"转存到根目录"会在第二次运行时
命中上一次的同名旧文件 → 下回来旧码 → 提交提示「验证码失效」（详见 ADR-005）。

### 5.3 删除（踩过两次坑的接口）

```
POST /file/delete  {"action_type":2, "filelist":[...], "exclude_fids":[]}
```

- 字段名是 `filelist`，不是 `file_list`（否则 `14001 [current_dir_fid,filelist 不能同时为空]`）；
- `filelist` 与 `current_dir_fid` **不能同时给**（否则 `14001 [... 不能同时存在值]`）；
- 失败时返回 `False` / 计数 0，不再谎报"已删除"。

### 5.4 登录态（CDP）

```
default_browser()  # 读 HKCU\...\UrlAssociations\http\UserChoice → ProgId → shell\open\command
      ↓  仅当它是 Chromium 系才用，否则回退 Chrome → Edge
_candidates(preferred)
      ↓
<Popen> --user-data-dir=%TEMP%\ksav\profile --remote-debugging-port=9333 <登录页>
      ↓  轮询 2.5s
CDP  Network.getAllCookies（websocket）→ looks_logged_in(__kps/__puus/__uid)
      ↓
save(cookies.json)   # 命中即停，窗口自动关闭
```

## 6. 启动与接管

```
locate.find(config_path)      # config → 运行中进程 → 注册表 → 常见目录 → PATH
      ↓
is_running()? ──是──▶ attach(timeout≤30) ──▶ 直接往下（不重启）
      │
      否
      ▼
launch() 经 explorer.exe 间接启动     # 关键：避免 KeySteam 从我们的 _internal 加载 VCRUNTIME140.dll
      ↓
attach(timeout=launch_wait_seconds)  # 就绪判据：gate_visible 或 qr 或控件数 ≥ 20
      ↓
wait_for_gate(6s)                    # 防"刚启动还没画弹窗"被误判成已解锁
```

## 7. 超时与重试（改这些数字前先想清楚）

| 环节 | 超时 | 重试 |
|---|---|---|
| 等窗口出现 / 控件树就绪 | `launch_wait_seconds`(75s) | 每 0.8s 轮询 |
| 等验证弹窗 | 6s | 每 0.8s 轮询 |
| 二维码 | 每轮一次，刷新重试 2~3 次 | `ui.reload_qr()` 后 1.6~1.8s |
| 转存任务 | 120s | 每 1.2s 轮询 `/task` |
| 下载 | 180s | 无（失败即报） |
| 提交结果 | 30s | 每 1.2s 轮询；命中错误词再确认一次 |
| 登录（CDP） | `login_wait_seconds`(180s) | 每 2.5s 轮询 cookie |
| 手动模式下载监视 | `download_watch_seconds`(180s) | 每 1.5s 扫目录 |

## 8. 错误处理与降级

| 情况 | 行为 |
|---|---|
| 没有 `cookies.json` | 静默尝试从现有浏览器 profile 导出 → 不行就开 CDP 登录窗口 → 再不行转 `--manual` |
| cookie 过期（`31001` / `acw_sc__v2`） | 抛 `QuarkError`，上层提示重新登录并重试一次 |
| 风控挑战页 / 人机验证（`QuarkChallenge`） | `fetch_code_zip(on_challenge=...)` → `refresh_session()` 用独立 profile 重新过页面、导出含挑战 cookie 的登录态 → 换 cookie **重试一次**；仍失败回退手动模式 |
| 取码失败 | 若 `open_browser_on_fail` 为真 → 打开分享页，等你手动下载后监视下载目录 |
| 找不到二维码元素 | 刷新二维码重试 2 次，仍失败返回 3 并打印诊断 |
| 没有验证弹窗 | 视为"票据有效"，直接返回 0（不是错误） |
| 找不到 KeySteam | 返回 2，打印 `locate.install_hint()` |
| 提交被拒 | 提示"验证码可能已被别人用掉"，返回 6 |

## 9. 打包产物布局（PyInstaller onedir）

```
dist\KeySteamAutoVerify\
├── KeySteamAutoVerify.exe      # 引导器 + PYZ
└── _internal\                  # Python 运行时、第三方包、DLL
```

约束：

- 用 **onedir**（ADR-009）；onefile 每次启动解压，冷启动慢且更容易被杀软误报。
- 运行时的 `config.json` / `cookies.json` 落在 **exe 同目录**（`main._base_dir()`）。
- 打包版 UIA 后端会自动降级到 `uia_ps`（PowerShell + .NET），因为 comtypes 的
  `IUIAutomation` 在冻结环境里常拿不到完整控件树。

## 10. 安全与隐私

- `cookies.json` 含夸克登录态，**只在本机**，`.gitignore` 排除，日志只打印"有/无"，不打印值。
- 登录用**独立 profile**（`%TEMP%\ksav\profile`），不读也不改日常浏览器的数据。
- 除官方分享页与夸克接口外无任何外联；无遥测、无后台常驻。
- 不修改 KeySteam 本体、不伪造票据（见 `PROJECT.md` 第 10 节）。

## 11. 测试策略

| 层次 | 方式 | 位置 |
|---|---|---|
| 领域逻辑 | **mock 网盘**（假 `/file/*` `/share/*` + 严格校验删除参数） | `tests/test_quark_flow.py` |
| 路径/探测 | 临时目录 + 纯函数 | `tests/test_locate.py` |
| 真机联调 | `--probe` / `--qr-only` / `--dry-run`（不产生副作用） | 手动 |
| 破坏性接口 | `--clean-drive`（先列再删，失败不影响取码） | 手动 |

`tests/run_all.py` 不联网、不读真实凭据，可以在任何机器上跑。
