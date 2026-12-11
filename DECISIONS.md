# DECISIONS.md — 架构决策记录（ADR）

> 记录"为什么这么做"，尤其是**踩过坑之后改成的样子**。
> 规则：只追加，不删；被取代时把旧条目标为 `已废弃（被 ADR-0NN 取代）`。
> 改代码前先扫一眼这里，很多"看起来可以简化"的地方都是故意的。

编号索引：

| ADR | 标题 | 状态 |
|---|---|---|
| 001 | 用 UI Automation 语义定位而不是坐标/图像匹配 | 采纳 |
| 002 | 用 PrintWindow 而不是屏幕截图 | 采纳 |
| 003 | 复刻跳板页 BigInt-LCG 工作量证明，不做真机扫码 | 采纳 |
| 004 | 独立浏览器 profile + CDP 取 cookie | 采纳 |
| 005 | 取码：唯一临时目录 → 下载 → 立即删除 | 采纳 |
| 006 | 安装位置按 配置→进程→注册表→常见目录 定位 | 采纳 |
| 007 | 开着就接管、没开自动启动；经 explorer 间接启动 | 采纳 |
| 008 | 登录浏览器跟随系统默认 | 采纳 |
| 009 | PyInstaller 用 onedir 而不是 onefile | 采纳 |
| 010 | 双 UIA 后端（comtypes + PowerShell/.NET） | 采纳 |
| 011 | "界面就绪"与"弹窗出现"的判据 | 采纳 |
| 012 | 建立长期记忆管理系统（本文件集） | 采纳 |
| 013 | 旧登录模块（直读 cookie 数据库）保留不删 | 已弃用（改用 004） |
| 014 | 风控单独成类 + 登录态净化 + 换 cookie 重试一次 | 采纳 |

---

## ADR-001 用 UI Automation 语义定位而不是坐标

- **日期**：2026-11-27
- **状态**：采纳
- **背景**：KeySteam 是 Tauri/WebView 应用，界面会随版本微调；坐标点击和模板匹配都很脆。
- **决策**：用 UIA 按**语义**找控件：窗口 `KeySteam 验证`、图片 `验证码分享链接二维码`、
  输入框 `输入中间 6 位数字，也可粘贴完整验证码`、按钮 `验证`。
- **理由**：语义不随分辨率/DPI/主题变化；程序小改仍能命中。
- **后果**：一旦官方改了控件名，需要同步改 `uia.py` / `uia_ps.py`（已写进 AGENTS 第 5 节）。
  极端情况下要同时维护两套后端的匹配逻辑。

---

## ADR-002 用 PrintWindow 而不是屏幕截图

- **日期**：2026-11-27
- **状态**：采纳
- **背景**：二维码区域可能被其他窗口遮挡、或窗口处于失焦/后台状态，屏幕截图会抓到错误内容。
- **决策**：让窗口自己渲染到内存位图（PrintWindow），失败再退回 BitBlt。
- **理由**：不受遮挡影响，也不需要把窗口提到最前（提到最前会打断用户）。
- **后果**：少数 DWM 合成场景下 PrintWindow 返回空白，需要 `screencap` 的兜底路径。

---

## ADR-003 复刻跳板页 BigInt-LCG 工作量证明

- **日期**：2026-11-27
- **状态**：采纳
- **背景**：扫码后得到 `key.steamofl.com/q/<id>`，桌面 UA 访问直接 403；页面 JS 要求先算一个
  迭代哈希才吐出真实网盘地址。人工流程要求"用手机扫码"，但这一步本质是纯计算。
- **决策**：用 Python 复刻页面里的 `x=(x*a+c)%m` BigInt 迭代 n 次，POST 回答案。
- **理由**：不用真机、不用模拟器，纯离线可验证；速度快（毫秒级）。
- **后果**：算法参数变化（a/c/m/n）需要从页面 JS 重新提取；`resolver.py` 顶部注释记录了提取方法。

---

## ADR-004 独立浏览器 profile + CDP 取 cookie

- **日期**：2026-11-27
- **状态**：采纳（取代 ADR-013）
- **背景**：Chromium 系浏览器运行时会独占 cookie 数据库（`WinError 32`），直接读 sqlite 拿不到；
  而且是加密的（DPAPI + AES-GCM）。
- **决策**：用 `--user-data-dir=%TEMP%\ksav\profile --remote-debugging-port=9333` 开一个隔离 profile，
  用户在里面登录，程序通过 CDP `Network.getAllCookies` 直接问浏览器要 cookie。
- **理由**：绕开文件锁与解密；不碰用户日常 profile，登录完窗口自动关闭。
- **后果**：需要 `websocket-client`；必须等 CDP 端口起来；profile 残留需要清理 Singleton 锁
  （`_profile_dir()` 里已处理）。
- **后续**：ADR-008 在此基础上把"用哪个浏览器"改成跟随系统默认。

---

## ADR-005 取码：唯一临时目录 → 下载 → 立即删除

- **日期**：2026-11-27
- **状态**：采纳（修复"验证码失效"的根因）
- **背景**：官方分享里的验证码压缩包**约 20 分钟换一次内容，但文件名不变**
  （例如一直叫 `2026-11-27 验证码.zip`）。旧实现每次转存到自己网盘**根目录**，
  第二次运行会命中上一次那份同名旧文件 → 下载回来的是旧码 → 提交提示「验证码失效」。
  实测用户根目录里堆了 **17 个** `验证码(1)~(16).zip` 系列残留。
- **决策**：
  1. 在 `KeySteam验证码/` 下每次新建唯一目录 `run-<时间戳>-<6位随机>`，只往这个空目录转存；
  2. 下载完成后在 `finally` 里**删除整个临时目录**（成功失败都删）；
  3. 取码前清掉根目录遗留的 `*验证码*.zip`，并 `_sweep_runs()` 清历史 `run-*`；
  4. 删除接口 body 固定为 `{"action_type":2,"filelist":[...],"exclude_fids":[]}`。
- **理由**：唯一目录从根上消除同名冲突；即时删除让网盘回到干净状态；不依赖"覆盖"语义。
- **后果**：
  - 删除接口参数非常挑：字段名是 `filelist`（写 `file_list` 报 14001），且 `filelist` 与
    `current_dir_fid` **不能同时给**（也给 14001）。改动此处必须跑 `--clean-drive` 实测。
  - 删除失败不阻断取码（下一次用新随机目录，不会再撞），但会留残留，需要 `--clean-drive` 兜底。
- **取舍**：放弃了"复用固定目录 + 先删再转存"的方案 —— 删失败就会再次撞名，风险更高。

---

## ADR-006 安装位置按 配置 → 进程 → 注册表 → 常见目录 定位

- **日期**：2026-11-27
- **状态**：采纳
- **背景**：旧版把 `C:\Users\<某人>\AppData\Local\KeySteam\keysteam.exe` 写死在 `config.py` 里，
  换机器/换安装盘就崩，而且把开发者用户名泄漏进了公共仓库。
- **决策**：`locate.find()` 依次尝试：
  1. `config.json` 里的路径（存在就用，作为手动覆盖）
  2. 运行中的 `keysteam.exe` 镜像路径（`QueryFullProcessImageNameW`，最可信）
  3. 注册表卸载项的 `DisplayIcon`（最准）→ `InstallLocation`，扫 `HKCU` / `HKLM` / `WOW6432Node`
  4. 注册表 `App Paths\keysteam.exe`
  5. 常见目录（`%LOCALAPPDATA%\KeySteam`、`Programs`、`Program Files`…）
  6. `PATH`
  命中后写回 `config.json`。
- **理由**：注册表是安装器写的官方记录（实测 `KeySteam v3.3.2` 可直接取到 exe）；
  运行中进程路径能覆盖绿色版。
- **后果**：绿色版/便携版若既没注册表也没运行，仍需手填 `keysteam_exe`（README 已注明）。

---

## ADR-007 开着就接管、没开自动启动；经 explorer 间接启动

- **日期**：2026-11-27
- **状态**：采纳
- **背景**：旧版要求用户"先打开 KeySteam 再运行本工具"，否则直接退出（返回 8）；
  更糟的是 `--restart` 会**杀掉**用户当前实例，打断状态。
  另外实测：打包版直接 `Popen` 拉起 KeySteam 时，KeySteam 会把 `VCRUNTIME140.dll`
  解析到我们的 `_internal` 目录 —— 既让它依赖我们的文件夹（我们一删它就跑不起来），
  又锁死这两个 dll，导致本工具无法覆盖更新（`Remove-Item` 报 Access denied）。
- **决策**：
  - `app.ensure_window()`：已在运行 → `attach()` 直接接管，不重启；未运行 → 启动后等界面就绪。
  - `launch()` 在 Windows 上改为 `explorer.exe <exe>` 间接启动（explorer 作为父进程，
    DLL 解析回到 `C:\Windows\System32`）；失败才退回直接 `Popen`。
  - `_clean_env()` 把自身目录与 `_internal` 从子进程 `PATH` 中摘除。
  - 新增 `--no-launch` 与配置 `auto_launch` / `launch_wait_seconds`。
- **理由**：用户点一下就该能用；不打断已有实例；避免跨程序的 DLL 依赖污染。
- **后果**：explorer 启动拿不到 `Popen` 句柄（无法判断"秒退"），所以启动后的存活判断改为
  "等窗口出现"；失败时提示更明确。

---

## ADR-008 登录浏览器跟随系统默认

- **日期**：2026-11-27
- **状态**：采纳（在 ADR-004 之上）
- **背景**：原实现硬编码 `Chrome → Edge → 夸克浏览器`，用户默认浏览器是 Edge 时，第一次登录
  却弹出 Chrome，观感上"不是我的浏览器"。
- **决策**：`default_browser()` 读
  `HKCU\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice` 的 `ProgId`，
  再解析 `Software\Classes\<ProgId>\shell\open\command` 得到 exe（读不到按 ProgId 映射到已知目录）。
  `_candidates(preferred)`：
  - `auto`（默认）：默认浏览器**是 Chromium 系**才优先用它，否则回退 Chrome → Edge；
  - `chrome` / `edge`：指定优先；
  - 绝对路径：直接用。
- **理由**：CDP 只支持 Chromium 系（Firefox 无法用 `--remote-debugging-port`），所以必须保留回退；
  同时尊重用户默认选择。
- **后果**：新增配置 `browser_preference`；启动日志会先说明"默认浏览器是谁、能否用 CDP"。

---

## ADR-009 PyInstaller 用 onedir 而不是 onefile

- **日期**：2026-11-27
- **状态**：采纳
- **背景**：一次 onefile 打包尝试后，产物启动慢、且运行期解压目录容易被杀软/清理工具动。
- **决策**：`--onedir`，产物 `dist\KeySteamAutoVerify\{exe,_internal}`；发布包也按目录结构打包 zip。
- **理由**：冷启动快、便于替换单个文件、`_internal` 里的 DLL 版本稳定。
- **后果**：发布包必须整体分发（不能只发 exe）；`_internal` 不可删。

---

## ADR-010 双 UIA 后端（comtypes + PowerShell/.NET）

- **日期**：2026-11-27
- **状态**：采纳
- **背景**：冻结环境里 comtypes 的 `IUIAutomation` 有时拿不到完整控件树（仅 1 个壳控件）。
- **决策**：`ui.py` 做门面，`USE_PS` 决定用 `uia.py`（comtypes）还是 `uia_ps.py`
  （PowerShell 加载 .NET `UIAutomationClient`）。
- **理由**：两套实现互为兜底；打包版默认走 PowerShell 后端更稳。
- **后果**：同一套语义匹配要在两处维护；`--selftest` 会打印当前后端。

---

## ADR-011 "界面就绪"与"弹窗出现"的判据

- **日期**：2026-11-27
- **状态**：采纳
- **背景**：自动启动后窗口先出现、控件树只有 1 个壳控件，旧的 `attach()` 只要控件数非 0 就返回，
  导致后续 `snapshot()` 找不到弹窗。另一个坑：弹窗比窗口晚 1~2 秒画出来，
  立刻判断会误判成"已解锁，不需要验证"。
- **决策**：
  - `attach()` 就绪判据 = `gate_visible` 或 `qr` 存在 或 **控件数 ≥ 20**；超时仍返回已拿到的窗口并告警。
  - 新增 `wait_for_gate(6s)`：在判定"没有弹窗 → 已解锁"之前，先给它 6 秒画出来。
- **理由**：两个判据都来自实测的启动时序。
- **后果**：启动到"可以开始扫二维码"多花 2~6 秒，换来稳定性。

---

## ADR-012 建立长期记忆管理系统（本文件集）

- **日期**：2026-12-11
- **状态**：采纳
- **背景**：项目细节（接口参数、踩坑原因、实测结论）此前只存在于对话里。一旦开新会话，
  AI 会重新踩同样的坑（例如把 `filelist` 写成 `file_list`），人也要重新解释背景。
- **决策**：在仓库根目录建立一套"会话无关"的记忆文件：
  `AGENTS.md`（规则与读取顺序）、`PROJECT.md`（现状）、`ARCHITECTURE.md`（技术）、
  `TODO.md`（任务）、`DECISIONS.md`（本文件）、`CHANGELOG.md`（变更）；
  并把离线回归测试 `tests/` 与凭据扫描脚本 `tools/check-clean.ps1` 一并入库。
- **理由**：新会话只需按 `AGENTS.md` 第 1 节的顺序读 5 个文件即可获得完整上下文；
  记忆与代码同仓，避免文档漂移。
- **后果**：
  - 每次改动收尾必须更新对应记忆文件（`AGENTS.md` 第 8 节的表格），否则视为未完成；
  - 记忆文件会随仓库公开，**不得写入凭据、真实路径、账号信息**；
  - 文档量增加，需要定期把过时条目移入归档而不是删除。

---

## ADR-013 旧登录模块（直读 cookie 数据库）保留不删

- **日期**：2026-11-27
- **状态**：已废弃（改用 ADR-004）
- **背景**：最初用 `browser_cookie.py` 直读 Chromium 的 Cookies sqlite（DPAPI 解密），
  `browser_login.py` 用默认浏览器打开 + 轮询导出。
- **决策**：保留这两个模块，但主流程不再调用（`main.py` 只借用 `browser_login.QUARK_HOME` 常量）。
- **理由**：极端情况下（例如用户只用 Firefox 且 CDP 不可用）还能手工改回去；
  同时 `browser_cookie.browser_userdata()` 对"浏览器是否在运行"的判断仍有参考价值。
- **后果**：两套登录逻辑并存，阅读代码时容易混淆 —— **以 `browser_login_cdp.py` 为准**。
  若将来彻底不用，在 `CHANGELOG.md` 记录后再删。

---

## ADR-014 风控单独成类 + 登录态净化 + 换 cookie 重试一次

- **日期**：2026-12-11
- **状态**：采纳
- **背景**：用户实测反馈两件事：
  1. 登录夸克网盘后，接口返回**风控挑战页**（整页 HTML / `acw_sc__v2`），
     旧代码把它当成「响应不是 JSON」，提示"响应不是 JSON（HTTP 200）: <!doctype html>…"，无法指导用户；
  2. 再次登录后，程序把**一整块 JSON**（几十 KB）原样打到屏幕上 —— 来自
     `raise QuarkError(f"夸克接口错误 code={code}: {msg}")` 里的 `str(data)` 兜底。
  另外发现导出的 `cookies.json` 有 49 个键，其中混着 Bing（`.MSA.Auth`、`SRCHHPGUSR`、`MUID`）
  和 Cloudflare 的无关 cookie，且缺 `__puus` / `tfstk` —— 说明上次登录被风控打断，
  只抓到半套登录态，API 侧更容易继续被判定为爬虫。
- **决策**：
  1. 新增 `quark.QuarkChallenge(QuarkError)`，风控与"登录过期"分开；
     判定条件：响应以 `<` 开头（HTML），或正文含
     `acw_sc__v2` / `__jsl_clearance` / `captcha` / `安全验证` 等标记。
  2. 错误信息只用 `_brief(data)` 输出 `code=… message=…`（≤180 字符），
     任何情况下都不把原始 payload 打屏。
  3. `fetch_code_zip(on_challenge=...)`：命中风控时调用回调拿新 cookie
     （上层接 `browser_login_cdp.refresh_session()`），`reset_cookies()` 换掉登录态后
     **自动重试一次**；回调返回 None 或重试仍失败，才抛给上层走手动模式。
  4. CDP 导出时按域过滤：只保留 `quark` / `uc.cn` / `ucweb`。
  5. 登录检测到之后 `warm_seconds`（默认 4~6s）再抓一次，让页面 JS 把
     `acw_sc__v2` / `tfstk` / `__puus` 写完。
  6. 页面停在安全验证时明确提示用户去窗口里完成验证。
- **理由**：风控是**可恢复**的瞬时状态，和"cookie 真的过期"处理方式不同；
  浏览器里过一遍页面就能拿到挑战 cookie，比让用户重扫码成本低得多。
  净化 cookie 既减少无关数据，也避免同名 cookie 干扰登录判定
  （`requests` 的 `cookies.get()` 遇到同名多域会抛 `CookieConflictError`，取值需带 `domain=`）。
- **后果**：
  - `fetch_code_zip` 拆成外层（重试）与 `_fetch_code_zip_once`（单次），
    改取码逻辑时两处都要看；
  - `refresh_session()` 会短暂弹出一个浏览器窗口（通常几秒后自动关闭）；
  - 风控若要求人工滑块，程序只能等待/提示，超时后回退手动下载模式（`open_browser_on_fail`）。
- **验证**：`tests/test_quark_resilience.py`（7 项）+ 真实环境
  `refresh_session` 后 27 个夸克域 cookie（含 `__puus`/`tfstk`），`list_dir` 12 项，`--clean-drive` 正常。
