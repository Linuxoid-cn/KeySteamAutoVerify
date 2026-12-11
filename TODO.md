# TODO.md — 任务清单

> 用法：新任务先加到对应优先级；做完勾选并在一周内移入「已完成归档」。
> 改代码前扫一遍这里，避免重复劳动或踩回已知问题。

**优先级定义**

| 级别 | 含义 |
|---|---|
| P0 | 会让主流程失败 / 可能泄露凭据 → 优先修 |
| P1 | 明显影响体验或可维护性，但不阻断使用 |
| P2 | 优化、锦上添花，或"明确不做"的决策记录 |

**状态标记**：`[ ]` 待办 · `[~]` 进行中 · `[x]` 完成 · `[-]` 明确不做

---

## P0 — 正确性与安全

- [ ] **UIA 控件名的语言兜底**：当前匹配的是中文控件名（`KeySteam 验证`、`验证码分享链接二维码`、
      `输入中间 6 位数字`、`验证`）。若系统语言或官方文案变化会全部失配。
      → 增加 `name 包含/正则` 兜底 + `ControlType` 组合匹配（`uia.py` / `uia_ps.py` 各一份）。
- [ ] **风控页自动重试**：`quark._req()` 命中 `acw_sc__v2` 时抛错，目前只提示"重新登录"。
      → 改为：刷新一次 cookie（走 `browser_login_cdp.try_existing_profile()`）后重试一次，仍失败再报。
- [ ] **提交结果判定加固**：现在靠"弹窗消失"或错误词判断。若官方改成"弹窗保留但显示成功"，
      会误判失败。→ 抓一次成功态文案加进 `_ERROR_WORDS` 的白名单对照表。

## P1 — 体验与可维护性

- [ ] **`--selftest` 扩展**：增加 `locate.find()`、`default_browser()`、`cookies.json` 存在性、
      UIA 后端、控件数五项检查，一条命令给出环境体检报告。
- [ ] **`tests/` 补齐领域用例**：
      - `code_extract`：zip 内 txt / 文件名带码 / 无码三种样本；
      - `resolver`：用固定的 HTML 片段验证 PoW 迭代与答案提取（不联网）；
      - `config`：`resolve()` 对环境变量与相对路径的展开。
- [ ] **运行日志落盘**：默认把最近一次运行写到 `%TEMP%\ksav\last-run.log`（`--log` 已有，改为默认开）。
      注意：日志不得包含 cookie 值。
- [ ] **README 的「记忆系统」章节**：把 AGENTS/PROJECT/ARCHITECTURE/TODO/DECISIONS 的入口写进用户文档，
      方便贡献者（当前只在 AGENTS 里索引）。
- [ ] **失败时的可复制诊断**：失败时打印一段 `--probe` 命令与日志路径，让用户直接贴给你。

## P2 — 优化 / 明确不做

- [ ] **分享目录结构自适应**：`find_code_zip()` 只下探一层子目录。若官方改成多层，需要 BFS 搜索
      （带最大深度 3 与超时）。
- [ ] **OCR 依赖提示**：`code_extract._ocr_image()` 在未装 `pytesseract` 时静默返回空。
      → 日志里提示"图片型验证码需要 OCR，可选安装 pytesseract"，但不作为硬依赖。
- [ ] **包体积**：`_internal` 约 80 MB（opencv + numpy 占大头）。可评估 `opencv-python-headless`
      裁剪或换 `cv2` 的最小构建，但要保证解码成功率不降。
- [ ] **多语言界面**：不做（单用户工具）。若将来要做，先改 ADR。
- [ ] **后台常驻 / 开机自启**：明确不做（`AGENTS.md` 3.3 禁令 5）。

---

## 已知问题（不是待办，是现状）

| 现象 | 原因 | 应对 |
|---|---|---|
| 提示「验证码失效」 | 验证码包 20 分钟刷新；或该码已被别人使用 | 重跑一次；本项目已用唯一临时目录避免"自己拿到旧包" |
| 二维码识别失败 | 窗口渲染空白（PrintWindow 偶发）或缩放异常 | 程序会自动刷新二维码重试；仍失败用 `--qr-only` 看诊断 |
| `31001 require login` | 夸克登录态过期 | 重跑向导，重新扫码一次 |
| 提示「夸克触发风控」 | 接口返回挑战页 / 人机验证 | 已自动 `refresh_session()` 换 cookie 重试一次；仍失败则回退手动下载模式（`open_browser_on_fail`） |
| 返回 8 / 连不上界面 | UIA 控件树没就绪 | 程序已等到控件数 ≥ 20；必要时 `--probe` 看结构 |
| 打包版控件数偏少 | comtypes 在冻结环境退化 | 自动切 `uia_ps` 后端（PowerShell + .NET） |
| 提交被拒但码是对的 | 同一分享的码可能被并发使用 | 重新运行读取新码 |

---

## 已完成归档

### v1.1.1 — 风控与错误可读性（2026-12-11）

- [x] 风控单独成类 `quark.QuarkChallenge`（HTML / `acw_sc__v2` / `captcha` / `安全验证`）
- [x] 接口错误只报 `code/message`（≤180 字符），不再把整块 JSON 打屏
- [x] `fetch_code_zip(on_challenge=...)`：换新 cookie 自动重试一次，失败回退手动模式
- [x] CDP 导出按域过滤（quark / uc.cn / ucweb），去掉 Bing 等无关 cookie
- [x] 登录后 `warm_seconds` 补抓，补齐 `__puus` / `tfstk`
- [x] 安全验证页提示用户完成验证
- [x] `tests/test_quark_resilience.py`（7 项）；真实环境 `refresh_session` + `--clean-drive` 验证

### v1.1.0 — 长期记忆系统（2026-12-11）

- [x] `AGENTS.md`：上下文读取顺序、编码规范、验证清单、记忆维护规则、已知坑
- [x] `PROJECT.md`：定位、能力清单、约束、当前进度
- [x] `ARCHITECTURE.md`：分层、数据流、超时表、降级策略、打包布局
- [x] `TODO.md`（本文件）、`DECISIONS.md`（ADR-001~013）
- [x] `tests/`：mock 网盘回归 + locate 单测 + `run_all.py`
- [x] `tools/check-clean.ps1`：提交前凭据泄漏扫描
- [x] README 增加「项目文档 / 记忆系统」入口

### v1.0.3 — 双击即用（2026-11-27）

- [x] 自动定位 KeySteam 安装位置（注册表/进程/常见目录，实测拿到 v3.3.2）
- [x] 没开自动启动、开着直接接管；`--no-launch` 开关
- [x] 登录浏览器跟随系统默认（`browser_preference`）
- [x] 控制台配色：标题亮青、网址青色、作者名洋红
- [x] 经 explorer 间接启动，修掉 KeySteam 误加载我们 `_internal` 的 DLL 依赖
- [x] `attach()` 就绪判据 + `wait_for_gate()`（ADR-011）
- [x] Release v1.0.3 发布（80.3 MB，含 SHA256），v1.0.0 标记过时

### v1.0.1 / v1.0.2 — 取码修复（2026-11-27）

- [x] 每次唯一临时目录 → 下载 → 立即删除（ADR-005）
- [x] 删除接口参数纠错：`filelist`（ADR-005）
- [x] 清理计数不再谎报（失败返回 0）
- [x] `--clean-drive` / `--keep-code`；配置 `quark_save_dir` / `quark_cleanup`
- [x] 真实网盘实测：删掉根目录 17 个历史残留包

### v1.0.0 — 首个可用版本（2026-11-27）

- [x] 二维码识别 → BigInt-LCG PoW → 网盘取码 → 自动提交 全链路
- [x] 交互向导（5 步，双击即用）
- [x] UIA 语义定位 + PrintWindow 抓图
- [x] 独立 profile + CDP 取 cookie
