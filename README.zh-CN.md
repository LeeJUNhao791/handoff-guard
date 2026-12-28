# handoff-guard

[English](README.md) · [简体中文](README.zh-CN.md)

[![CI](https://github.com/LeeJUNhao791/handoff-guard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/LeeJUNhao791/handoff-guard/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/LeeJUNhao791/handoff-guard?include_prereleases)](https://github.com/LeeJUNhao791/handoff-guard/releases)
[![MIT License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**用于审查 Git 变更中新出现的主机执行交接风险的轻量静态 CLI。**

![实际运行 clean、violation、invalid 三态 CLI 的 15 秒剪辑文字演示](docs/assets/terminal-demo.gif)

[实际命令耗时、合成输入和完整结果摘要](docs/demo.md)。
这是一段 15 秒剪辑文字演示，并非实时录屏。
合成 payload 文件仅作为文本检查，从未被执行。

版本 `0.1.0a2` 为 alpha 预览版。需要 Python 3.11+ 和可信的 Git 安装，运行时仅使用 Python 标准库。原 alpha 实现的历史[托管 CI](https://github.com/LeeJUNhao791/handoff-guard/actions/runs/47843251164) 在 Linux/Windows × Python 3.11/3.12/3.13 共 6 项任务中全部通过，包含安装与 27 项测试套件。

在执行仓库的构建脚本、安装钩子或项目 Agent 配置前，先检查可识别的新增交接风险：

```sh
python -m pip install .
python -m handoff_guard check /path/to/repo --base main
python -m handoff_guard check /path/to/repo --base main --head feature
python -m handoff_guard check /path/to/repo --base HEAD --workspace
python -m handoff_guard check /path/to/repo --base main --format markdown --output /outside/repo/review.md
```

安装本软件包属于单独的可信操作；扫描器绝不会安装或执行目标仓库。开发时设置 `PYTHONPATH=src` 并运行 `python -B -m unittest discover -s tests -v`。

## 结果如何理解

| 退出码 | 状态 | 含义 |
| --- | --- | --- |
| 0 | `clean` | 检查完成；未命中任何**新增阻断级**规则。仍可能存在待复核提示或历史遗留风险。 |
| 1 | `violation` | 检查完成；至少一条阻断规则命中了新增目标行。 |
| 2 | `invalid` | 输入无效或不支持、超出扫描上限或无法完成检查。这不代表通过。 |

默认输出为确定性 JSON。每条发现包含 `rule_id`、仓库相对路径 `path`、目标行号 `line`（从 1 开始）、`severity`、`origin` 与固定 `reason`。绝不输出源码片段、凭据值、仓库绝对路径、原始 Git 报错或传入的 ref 参数。路径中可识别的提供商 token 同样会被脱敏；Markdown 输出会转义路径中的标记字符。`--output` 会将报告写入目标仓库外的**新建**文件，拒绝覆盖已有文件并拒绝写入目标仓库内部。除非选择 Markdown，否则 JSON 仍会输出到 stdout。

```json
{
  "rule_id": "HG001",
  "path": "install.sh",
  "line": 2,
  "severity": "block",
  "origin": "added",
  "reason": "A download command is piped to a shell or expression evaluator."
}
```

`origin: existing` 表示该目标行自基线保留而来（包括已识别的重命名）。已有风险仍会展示，但本身不会导致退出码 1。已移除的风险不会出现在目标发现中。复制一条风险行按新增计算。这些均为文本对比结果，不代表对作者意图或运行时可达性的判断。

## 固定规则

| ID | 级别 | 可识别范围 |
| --- | --- | --- |
| HG001 | block | 同一行中 `curl`/`wget`/PowerShell 下载命令通过管道交给 shell 或表达式执行器。 |
| HG002 | review | Python/JavaScript 执行调用，以及 CMake `execute_process`/自定义命令/目标声明。普通构建执行本身不会自动判为违规。 |
| HG003 | block | 支持的项目 Agent 配置中的宽泛权限字面量：`Bash(*)`、无限制 `Bash`、`Edit(*)`、`bypassPermissions`、`danger-full-access` 或 TOML `approval_policy = "never"`。 |
| HG004 | review | npm 生命周期钩子声明或 Python `build-backend` 声明。 |
| HG005 | block | 配置文件中符合提供商形态的 token 或足够长的凭据字面量赋值。凭据值不输出。这只是有限启发式规则，并非完整密钥检测器。 |
| HG006 | block | 同一行下载命令后接 `&&`/`;` 并调用 shell/解释器或相对路径可执行文件。 |

规则直接作用于文本，包括注释与文档示例。命中仅提示需要人工复核，不构成恶意定性。这六条固定规则不支持自定义配置、插件或自动修复。跨行流程、别名、编码命令、间接下载、平台特有语义及大量凭据类型均可能漏检；短凭据和形似占位符的值也可能漏检。HG003 仅识别一小部分字面量，不覆盖各 Agent 不断演进的完整策略语义。

## 已提交与工作区模式

- 默认模式：将解析后的 `--base REF` 与已提交的 `HEAD` 对比。`--head REF` 可指定另一已提交目标。未提交数据不包含在内。
- `--workspace`：将基线与磁盘上的最终工作文件对比，涵盖索引跟踪路径以及 Git 标准忽略规则列出的未跟踪文件，包括仍在磁盘上的已暂存文件、未暂存修改和未跟踪文件。暂存后又修改或删除的文件**以最终磁盘状态为准**，不会作为独立快照重复扫描。
- 支持的项目 Agent 文件：`.claude/settings.json`、`.claude/settings.local.json`、`.codex/config.toml`、`.cursor/mcp.json`、`.vscode/mcp.json`、`.mcp.json`、`.gemini/settings.json`。要求 JSON/TOML 语法有效且 JSON 顶层为对象，拒绝重复 JSON 键；不提供完整厂商 schema 校验。
- 在工作区模式下，上述精确 Agent 文件**即使被忽略也会纳入检查**；若存在根目录 `package.json`、`pyproject.toml`、`setup.py`、`setup.cfg`、`CMakeLists.txt`、`Makefile`、`GNUmakefile`、`justfile`、`Taskfile.yml`、`.env`、`.npmrc` 和 `.pypirc`，同样纳入检查。
- 其他被忽略的文件以及按仓库忽略规则排除的通用 `.venv`、`node_modules`、缓存与历史目录不会递归扫描。不读取用户主目录中的 Agent 配置、凭据或对话历史。已跟踪文件始终在范围内，即使位于通常被忽略的目录中。
- 已提交和已暂存的重命名使用 Git 50% 相似度映射。未暂存的移动仅在文本完全一致且移除源唯一明确时识别。缺少索引重命名元数据且经过编辑的未暂存/未跟踪移动会按新文件处理。

JSON 中的 `coverage` 对象记录文本文件数、跨快照排除的二进制项以及通用排除策略。`clean` 结果仅对这份明文覆盖范围有意义。

## 边界与安全

仅支持独立、非裸（non-bare）仓库根目录。范围内遇到 linked worktree、子模块、符号链接、Windows junction/reparse point、共享/替代对象库、Git 配置 include、partial clone、索引冲突或不支持的文本编码时均返回退出码 2。不支持任意非 UTF-8 Git 路径字节。支持含空格、制表符、换行符、Unicode 的文件名及普通二进制资产（须通过路径安全检查）；出于跨平台安全考虑，包含反斜线、冒号或路径穿越段的路径将被拒绝。

Git 子进程仅使用解析后的提交 ID 和显式仓库路径，不继承 `GIT_*` 环境变量、不读取全局/系统 Git 配置、禁用 replace ref 与按需网络拉取、关闭 fsmonitor/hooks/external diff/textconv，并采用拒绝协议策略。工作区内容直接由扫描器读取；**Git 绝不对工作文件计算哈希**，因此不会触发 clean/smudge 过滤器。扫描器不发起任何网络请求，也不运行任何项目脚本、安装器、构建或 Agent 指令。Git 可执行文件与 Python 运行时本身必须可信。

上限约束：每个树/工作区候选列表最多 2,000 个文件；单文件 1 MiB、10,000 行；跨快照累计接受读取 16 MiB；Git 元数据 20,000 项；每个 Git 子进程输出 4 MiB、限时 15 秒。移除相同前后缀后，单次扫描的「旧行数 × 新行数」比较规模总和不得超过 4,000,000。常见二进制后缀直接排除而不解码；其余二进制对象显式排除。已识别的文本/配置/可执行文件中出现二进制数据将判为无效。上述上限在此 alpha 版本中固定不变。请在稳定的本地检出上扫描：本工具无法隔离并发恶意文件系统修改。

本工具**不是沙箱、恶意软件安全证明、CVE 修复手段、完整密钥检测器或执行代码的授权**。退出码 0 不证明仓库安全。详见[安全范围](SECURITY.md)与[范围决策](docs/scope.md)。

## 复现合成演示

```sh
python examples/make_demo.py /new/empty/demo-path
python -m handoff_guard check /new/empty/demo-path --base demo-base --head demo-clean
# 退出码 0
python -m handoff_guard check /new/empty/demo-path --base demo-base
# 退出码 1；合成 example.invalid 载荷文本从未被执行
python -m handoff_guard check /new/empty/demo-path --base missing-ref
# 退出码 2
```

示例生成器使用可信 Git 创建并提交本地合成文件；扫描不会修改夹具。仓库内包含[实施计划](docs/implementation-plan.md)、[贡献指南](CONTRIBUTING.md)与[变更日志](CHANGELOG.md)。上文链接的托管 CI 结果独立于本地留存验证；两者均不代表恶意代码隔离或设备验收。
