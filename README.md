# test-safety-net

> **AI Coding 时代的通用化、全语言「五层自动化测试安全网」Skill & Harness 仓库**
>
> **支持所有编程语言（含小众语言与内部 DSL），严格遵循「用户习惯优先」**：所有语言平等适配——内置识别 **Go、Rust、TypeScript/JS、C、C++、Python、Zig、Elixir/Erlang、Gleam、Haskell、OCaml、Swift、Java/Kotlin/Scala、C#/F#、Ruby、PHP、Dart/Flutter、Lua、Nim、Julia、Solidity、Move** 以及 `just` / `make` / `bazel` / `nix` 等构建工具；并通过 `.safety-net/config.json`、TAP/JUnit 通用协议、DOT/JSON 依赖图导入与 **Meta ACH LLM 语义变异兜底**，让任意语言均可无摩擦接入。

---

## 核心哲学

在 Coding Agent 时代，写代码的边际成本趋近于零，**验证改动是否破坏既有业务约束**成为唯一研发瓶颈。本仓库沉淀四条通用工程准则：

1. **无测试即遗留债（Self-Testing Code & Beyoncé Rule）**：没有自动化测试保护的代码就是遗留代码；凡指望持续正确的业务约束，必须挂上自动化测试作为唯一权责凭证。
2. **五层纵深防御（L0–L4）**：按反馈速度与缺陷维度分层拦截——L0 静态类型 → L1 纯内存密封小测试 → L2 接缝与契约 → L3 核心 E2E 与黄金快照 → L4 属性测试与确定性仿真。
3. **确定性结构约束概率性模型（Zero-Trust Harness）**：不靠 Prompt 劝模型自觉，而是用 `PreToolUse` 门禁、15% 暗箱盲测、执行计数核对、增量变异测试（≥80%）与百次乱序准入锁死 Reward Hacking、空壳假测试与偶发闪烁。
4. **先外圈止血，再织细网，最后探深水**：无论绿地还是棕地项目，按「第 1 周 L0 + L3 → 第 2–4 周 L1 + L2 → 第 2 月起 L4」三阶段渐进落地。

---

## 仓库架构

```text
test-safety-net/
├── plugin.json                        # Antigravity 原生 Plugin 清单
├── hooks.json                         # Antigravity 原生 PreToolUse Hook（默认 force_ask）
├── gemini-extension.json              # Gemini CLI 原生 Extension 清单（含 BeforeTool Hook）
├── .claude-plugin/                    # Claude Code 原生 Plugin 清单与 PreToolUse Hook
├── harnesses/                         # 各主流 Agent Harness 原生 Hook/Rule/Plugin 适配器
│   ├── codex/                         # OpenAI Codex CLI (hooks.json / config.hooks.toml, 拦 Bash & apply_patch)
│   ├── grok-build/                    # Grok Build（原 Cursor）：双适配 .grok/hooks & .cursor/hooks.json + .mdc 规则
│   ├── copilot/                       # GitHub Copilot (.github/hooks/test-safety-net.json)
│   ├── gemini/                        # Gemini CLI (.gemini/settings.hooks.json BeforeTool)
│   ├── windsurf/                      # Windsurf Cascade (hooks.json pre_write_code/pre_run_command, exit 2)
│   ├── opencode/                      # OpenCode TypeScript Plugin (tool.execute.before)
│   └── git/                           # 通用 Git pre-commit 兜底（适配 Cline/Roo/Aider/Amp/任意 Harness）
├── rules/
│   └── AGENTS.md                      # 精简常驻铁律（<80 行，所有 Agent 通用）
├── skills/                            # 7 个按工作流场景拆分的原子 Skill（渐进披露）
│   ├── safety-net-bootstrap/          # 诊断评估 + 绿地5步/棕地6步 + L0-L4 脚手架接入
│   ├── spec-blind-testing/            # 出卷席位：规格盲写 + 四象限靶点 + L1 密封/L2 契约
│   ├── locked-impl-and-bug-ratchet/   # 答卷席位：故障棘轮（1+10+举一反三）+ 熔断 + Mode B 审批
│   ├── golden-master-and-e2e/         # L3 守门：6 步 Golden Master + 差异账本 + 5% 配额 E2E
│   ├── pbt-and-dst-hardening/         # L4 深水：4 大定律 PBT + 单种子虚拟时钟 DST
│   ├── mutation-and-flake-audit/      # 验真除闪：增量变异(≥80%) + 防作弊 + 百次乱序 + 72h 检疫
│   └── legacy-dag-migration/          # 存量换血：Top50 热点 + HAL 接缝 + AST-DAG/SCC + 影子双跑
├── scripts/                           # 零外部依赖的确定性工具（Python 3 stdlib + POSIX Bash）
│   ├── safety_net_config.py           # 共享声明式配置加载器（.safety-net/config.json 优先）
│   ├── init_config.py                 # 自动探测任意语言并生成用户习惯化的 .safety-net/config.json
│   ├── guard_test_readonly.py         # 双协议全语言 PreToolUse 拦截器（Antigravity + Claude Code）
│   ├── mode_switch.sh                 # 人工切换保护模式（impl / strict / spec）
│   ├── check_anti_cheat.py            # 全语言防改卷 + JUnit/TAP 执行数下限校验 + 静态防逃逸扫描
│   ├── flake_gate.sh                  # 全语言/自定义命令 100x 乱序并发准入（支持 --cmd）
│   ├── mutation_diff.sh               # 全语言增量变异门禁（无原生工具自动切 LLM 语义变异兜底）
│   ├── quarantine_tracker.py          # JUnit/TAP 闪烁检测与 72h 自动检疫区
│   ├── ast_dag_planner.py             # 20+ 语言调用图 + DOT/JSON 导入 + Tarjan SCC 自下而上规划
│   └── install.sh                     # 一键安装到项目或全局目录
├── templates/                         # 开箱即用的配置、L0、CI 与暗箱盲测模板
│   ├── config/safety-net.config.json  # 任意语言/小众语言声明式配置模板
│   ├── l0/                            # Go / Rust / TypeScript / Python / C / C++ 严格静态配置
│   ├── ci/github-safety-net.yml       # PR 门禁 + 凌晨 3 点夜间 L4/变异巡检 Workflow
│   └── heldout/                       # 仓外 15% 暗箱盲测与脱敏摘要模板
├── references/                        # 深度原理、多系统适配与全语言/小众语言映射手册（按需查阅）
└── tests/                             # 本仓库脚本自带的 L1 纯内存密封自测套件
```

---

## 全语言平等支持机制（用户习惯优先）

本仓库不预设语言等级，所有主流语言、小众语言与自定义 DSL 平等接入，按你的工程习惯驱动：

1. **内置自动识别与预设（20+ 语言 & 通用构建系统）**：开箱识别 **Go、Rust、TypeScript/JS、C、C++、Python、Zig、Elixir/Erlang、Gleam、Haskell、OCaml、Swift、Java/Kotlin/Scala、C#/F#、Ruby、PHP、Dart/Flutter、Lua、Nim、Julia、Solidity、Move**，以及通用 `just` / `make` / `bazel` / `nix`；完整工具对照见 [references/04-universal-language-adapters.md](./references/04-universal-language-adapters.md)。
2. **自定义声明式配置与零门槛兜底**：
   - 运行 `python3 ./scripts/init_config.py --repo /path/to/repo --lang <lang|custom> --l1-cmd "<your-test-cmd>"` 生成 `.safety-net/config.json`，所有脚本自动优先尊重你的命令、目录通配符与规则；
   - 测试报告同时支持 **JUnit XML** 与 **TAP**；调用图同时支持 **Graphviz DOT** 与 **JSON 边表**；缺少原生变异测试工具的语言自动切换为 **Meta ACH 双 Agent 语义变异协议**。

### 常见语言工具示例（完整 20+ 语言对照见 [04-universal-language-adapters.md](./references/04-universal-language-adapters.md)）

| 维度 | Go | Rust | TypeScript | Python | C / C++ |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **L0 静态护栏** | `golangci-lint` (`staticcheck`, `exhaustive`) | `clippy` (`deny(unwrap_used)`, `pedantic`) | `tsc --strict` + `noUncheckedIndexedAccess` + Biome | `pyright --strict` + `ruff` + `Pydantic` | `-Wall -Wextra -Werror` + `clang-tidy` + ASan/UBSan/TSan |
| **L1 密封运行器** | `go test -race -count=1` | `cargo nextest run` | `vitest run` | `pytest --disable-socket` (`pytest-socket`) | `ctest --output-on-failure` + GoogleTest / Catch2 / Unity |
| **L2 契约 / 容器** | `testcontainers-go`, `buf`, `pact-go` | `testcontainers`, `specta`/`ts-rs`, `buf` | `testcontainers`, `OpenAPI`/`Zod`, `Pact` | `testcontainers-python`, `Schemathesis`, `Pact` | HAL Link/Object Seam + 内存桩 + Protobuf/FlatBuffers |
| **L3 快照 / E2E** | `goldie` / `go-snaps` / Playwright | `insta` / Playwright | `vitest` snapshot / Playwright | `syrupy` / Playwright | ApprovalTests.cpp / Golden Corpus 回放脚本 |
| **L4 PBT / DST** | `pgregory.net/rapid` / 离散事件仿真 | `proptest`, `cargo-fuzz`, `turmoil`, `madsim` | `fast-check` / 纯 Reducer 事件仿真 | `Hypothesis`, `Schemathesis` | `RapidCheck`, `libFuzzer`, 虚拟时钟/HAL 故障注入 |
| **增量变异测试** | `gremlins` / `go-mutesting` | `cargo mutants --in-diff` | `stryker --incremental` | `mutmut` / `cosmic-ray` | `mull-cxx` / `dextool mutate` |

---

## 主流 Agent Harness 原生支持矩阵

所有主流 Agent Harness 共享同一套 7 个 `SKILL.md`、精简 `AGENTS.md` 与零依赖 Python/Bash 校验引擎，[guard_test_readonly.py](./scripts/guard_test_readonly.py) 原生识别并输出各平台标准协议：

| Agent Harness | Skills & Rules | 原生 Hook / 拦截机制 | 一键安装命令 |
| :--- | :--- | :--- | :--- |
| **Google Antigravity** | `.agents/plugins/` / `rules/AGENTS.md` | `hooks.json` (`PreToolUse` → `force_ask`/`deny`) | `./scripts/install.sh --platform antigravity <repo>` |
| **Claude Code** | `.claude-plugin/` / `.claude/skills/` | `.claude-plugin/hooks.json` (`PreToolUse` → `ask`/`deny`) | `./scripts/install.sh --platform claude <repo>` |
| **OpenAI Codex CLI** | `.codex/skills/` + `AGENTS.md` | `.codex/hooks.json` (`PreToolUse` 拦 `Bash` 与多文件 `apply_patch`) | `./scripts/install.sh --platform codex <repo>` |
| **Grok Build** *(原 Cursor)* | `.grok/skills/` + `.grok/rules/`（兼容 `.cursor/` `.mdc`） | `.grok/hooks/*.json` (`PreToolUse`) + `.cursor/hooks.json` (`beforeShellExecution`/`preToolUse`) | `./scripts/install.sh --platform grok-build <repo>` |
| **Gemini CLI** | `gemini-extension.json` + `.gemini/skills/` + `GEMINI.md` | `BeforeTool` (`write_file`/`replace`/`run_shell_command`) | `./scripts/install.sh --platform gemini <repo>` |
| **GitHub Copilot** | `.github/skills/` + `copilot-instructions.md` | `.github/hooks/test-safety-net.json` (`preToolUse` → `ask`/`deny`) | `./scripts/install.sh --platform copilot <repo>` |
| **Windsurf (Cascade)** | `.windsurf/skills/` + `.windsurf/rules/` | `.windsurf/hooks.json` (`pre_write_code`/`pre_run_command` → `exit 2`) | `./scripts/install.sh --platform windsurf <repo>` |
| **OpenCode** | `.agents/skills/` + `AGENTS.md` | `.opencode/plugins/test-safety-net.ts` (`tool.execute.before`) | `./scripts/install.sh --platform opencode <repo>` |
| **Cline / Roo Code / Aider / Amp / `skills.sh`** | `.agents/skills/` + `.clinerules` / `.roo/rules/` + `AGENTS.md` | `harnesses/git/pre-commit-safety-net.sh` + CI 门禁 | `./scripts/install.sh --platform cline\|roo\|universal <repo>` |

---

## 快速安装与规模消费

```bash
# 1. 同时为团队常用多个 Harness 安装（逗号分隔，或直接 --platform all）
./scripts/install.sh --target project --platform antigravity,claude,codex,grok-build /path/to/your-repo

# 2. 全局安装到本机（支持 antigravity / claude / codex / grok-build / gemini / windsurf / opencode）
./scripts/install.sh --target global --platform codex

# 3. 仅按需安装部分 Skill（灵活组合消费）
./scripts/install.sh --target project --platform codex \
  --skills safety-net-bootstrap,mutation-and-flake-audit /path/to/your-repo
```

### 测试保护锁模式切换（默认 `impl` = `force_ask` 强制人工审批）

本仓库默认采用 **低摩擦强把关** 策略：
- **`impl`（默认）**：业务编码/重构时，任何试图修改 `tests/`、快照文件、CI 或执行 `--update-snapshots` 的动作，均通过 `PreToolUse` Hook 返回 **`force_ask`**，强制弹窗由人类审查放行。
- **`strict`（严格硬阻断）**：对高危核心库或无人值守后台 Agent，切换为 `deny` 物理拒绝改测试。
- **`spec`（出卷模式）**：设计并编写新测试期间，放行 `tests/` 写入，改为对 `src/` 写入触发 `force_ask`。

```bash
# 仅限人类在终端显式切换（Agent 修改 .safety-net/mode 本身也会被拦截）
./scripts/mode_switch.sh status
./scripts/mode_switch.sh spec     # 进入出卷模式
./scripts/mode_switch.sh impl     # 回到默认答卷模式（force_ask）
./scripts/mode_switch.sh strict   # 切入严格硬阻断模式（deny）
```

---

## 验证本仓库自身（Eat Your Own Dogfood）

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
