# PROJECT.md — 项目核心信息与当前进度

> 这是每次会话最先读的文件。读完它应该能回答：这是什么、能干什么、现在到哪一步了。

## 1. 一句话

**KeySteam 验证码助手**：全自动完成 KeySteam 每次启动时的「二维码 → 跳板页工作量证明 → 夸克网盘取码 → 回填提交」流程。
双击一次即可，KeySteam 没打开时会自动帮你启动。

## 2. 基本信息

| 项 | 值 |
|---|---|
| 仓库 | https://github.com/Linuxoid-cn/KeySteamAutoVerify （public） |
| 作者 | Kernix（[@Linuxoid-cn](https://github.com/Linuxoid-cn)） |
| 许可证 | MIT |
| 语言 / 运行时 | Python 3.12，Windows x64（依赖 Win32 / UIA / PrintWindow） |
| 打包 | PyInstaller **onedir**，产物 `dist\KeySteamAutoVerify\` |
| 当前版本 | **v1.1.1**（新增风控自动恢复与错误摘要；功能行为与 v1.0.3 一致） |
| 发布产物 | Release `v1.0.3`：`KeySteamAutoVerify-v1.0.3-win-x64.zip`（约 80 MB，含 SHA256） |
| 代码基线 | 见 `git log -1`（v1.1.0 记忆系统提交后以该提交为准） |
| 目标用户 | 自己 + 少量 Windows 用户；单机、单账号、无需服务端 |

## 3. 它替用户做了什么

KeySteam 开机弹「KeySteam 验证」窗口，人工流程是：
扫码 → 夸克网盘转存压缩包 → 下载解压 → 读出中间 6 位数字 → 填进输入框 → 点验证。
本工具把这 6 步全部自动化，并处理了官方「验证码包 20 分钟刷新、文件名不变」带来的时序坑。

## 4. 能力清单

| 能力 | 入口 | 说明 |
|---|---|---|
| 双击即用向导 | 无参数双击 `KeySteamAutoVerify.exe` | 5 步进度提示，失败给自然语言指引 |
| 自动定位 KeySteam | `locate.find()` | 配置 → 运行中进程 → **注册表卸载项 / App Paths** → 常见目录 → PATH；命中写回 `config.json` |
| 没开就自动启动 | `app.ensure_window()` | 已运行直接接管（不重启）；未运行则经 explorer 启动并等界面就绪 |
| 读二维码 | `qr` + `screencap` | UIA 定位元素 → PrintWindow 抓图 → OpenCV 多轮增强解码 |
| 解跳板页 | `resolver` | 复刻页面 BigInt-LCG 工作量证明，无需真手机 |
| 网盘取码 | `quark` + `code_extract` | 匿名读分享 → 登录态转存到**唯一临时目录** → 下载 → 解包取 6 位 → 立即删目录 |
| 登录态获取 | `browser_login_cdp` | 独立 profile + CDP，**浏览器跟随系统默认**（`browser_preference`） |
| 自动提交 | `app.fill_and_submit()` | UIA ValuePattern + InvokePattern，轮询弹窗消失判定成功 |
| 网盘清理 | `--clean-drive` | 删历史残留验证码包，修「每次都要重新转存」的旧账 |
| 排错工具 | `--probe` / `--qr-only` / `--resolve-only` / `--dry-run` / `--selftest` | 分段验证，不产生副作用 |
| 离线回归 | `tests/run_all.py` | mock 网盘验证"每次拿新包 + 清理"，不联网 |

## 5. 关键约束（外部世界的限制，不是代码选择）

- **只支持 Windows**：UIA、PrintWindow、DPAPI、注册表都依赖 Win32。
- 需要**正常桌面会话**：受限沙箱 / 作业对象里可能拿不到完整 UIA 控件树。
- 二维码短链约 **20 分钟**失效（HTTP 410）；验证码包内容也约 20 分钟刷新（**文件名不变**）。
- 验证通过后的票据**有效期一天**，所以正常一天只需跑一次。
- 夸克登录态会过期；过期后重跑一次向导即可自动续期（需人工扫码一次）。
- 注册表里没有记录的绿色版/便携版 KeySteam 需要手动填 `config.json → keysteam_exe`。

## 6. 用户可见的文件与数据

| 文件 | 位置 | 是否入库 |
|---|---|---|
| `cookies.json` | exe 同目录 | ❌ 永不（`.gitignore` 排除，含夸克登录凭据） |
| `config.json` | exe 同目录 | ❌ 永不（含本机路径，首次运行自动生成） |
| `%TEMP%\ksav\profile` | 临时目录 | — 浏览器登录态（独立 profile，与日常浏览器隔离） |
| 网盘 `KeySteam验证码/run-*` | 夸克网盘 | — 运行时临时目录，取码后立即删除 |

## 7. 当前进度（2026-12-11）

**状态：可用（v1.0.3 已发布，主流程端到端跑通并实测）**

已完成并验证：

- [x] 二维码识别 → 跳板页 PoW → 网盘取码 → 提交 全链路
- [x] 取码时序修复：每次唯一临时目录 + 下完即删 + 历史残留清理（真实网盘删掉 17 个旧包）
- [x] 删除接口参数纠错（`filelist`），清理计数不再谎报
- [x] 安装位置自动定位（注册表实测拿到 `KeySteam v3.3.2`）
- [x] 没开自动启动 / 开着直接接管（两种场景 + 配置路径写错的回退都实测）
- [x] 登录浏览器跟随系统默认（本机默认 msedge，`auto` 下实测拉起 msedge 并取到 30 个 cookie）
- [x] explorer 间接启动，修掉 KeySteam 误加载我们 `_internal` 的 DLL 依赖
- [x] Release v1.0.3 发布，v1.0.0 已标记过时
- [x] **长期记忆系统**（本文件集 + `tests/` + `tools/check-clean.ps1`）
- [x] **风控自动恢复**：挑战页单独成类，命中后刷新浏览器登录态并重试一次；
      错误只报 `code/message`；登录态按域净化（去掉 Bing 等无关 cookie）；
      登录后补抓 `acw_sc__v2`/`__puus`/`tfstk`（`tests/test_quark_resilience.py` 7 项）

正在进行 / 下一步优先级见 `TODO.md`。

## 8. 怎么跑起来（30 秒版）

```powershell
# 已有打包版：解压后双击 KeySteamAutoVerify.exe（KeySteam 不用先开）
# 源码运行：
pip install opencv-python-headless numpy requests websocket-client pillow uiautomation comtypes cryptography
python -m src.main
```

首次会弹出一个浏览器窗口让你登录夸克（仅一次），`cookies.json` 自动生成在同目录。

## 9. 文档索引

| 文件 | 作用 |
|---|---|
| `README.md` | 面向用户：下载、原理表、CLI 参数、中英双语说明 |
| `AGENTS.md` | 面向 AI/贡献者：上下文读取顺序、编码规范、验证清单、记忆维护规则 |
| `ARCHITECTURE.md` | 技术架构：模块职责、数据流、关键机制、错误降级 |
| `DECISIONS.md` | ADR：每个"非显然"的技术选择及其代价 |
| `TODO.md` | 任务清单：待办 / 已知问题 / 已完成归档 |
| `CHANGELOG.md` | 逐版本变更（1.0.0 → 1.0.3 → 1.1.0） |

## 10. 维护者备注

- 本项目刻意**不**修改 KeySteam 本体、不绕过服务端校验、不伪造票据；只做 GUI 自动化 + 官方渠道取码。
- 提交前务必：`python tests/run_all.py` + `tools/check-clean.ps1`（见 `AGENTS.md` 第 6 节）。
- 任何"实测得到的新事实"要落进 `DECISIONS.md`，否则下次会话会重新踩坑。
