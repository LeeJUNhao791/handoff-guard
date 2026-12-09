# handoff-guard

[English](README.md) · [简体中文](README.zh-CN.md)

[![CI](https://github.com/LeeJUNhao791/handoff-guard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/LeeJUNhao791/handoff-guard/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/LeeJUNhao791/handoff-guard?include_prereleases)](https://github.com/LeeJUNhao791/handoff-guard/releases)
[![MIT License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**在执行仓库构建、安装钩子或项目 Agent 配置前，静态检查 Git 变化中新出现的主机执行交接风险。**

![实际运行 clean、violation、invalid 三态 CLI 的15秒剪辑文字演示](docs/assets/terminal-demo.gif)

[实际命令耗时、合成输入和完整结果摘要](docs/demo.md)。这是 15 秒剪辑文字演示，
不是实时录屏；合成 payload 文件仅作为文本检查，从未执行。

当前版本 `0.1.0a2` 是 alpha 预览。需要 Python 3.11+ 和可信的 Git 安装；运行时只使用 Python 标准库。原 alpha 实现的历史[托管 CI](https://github.com/LeeJUNhao791/handoff-guard/actions/runs/47843251164) 在 Linux/Windows × Python 3.11/3.12/3.13 共 6 项任务中通过，包含安装与 27 项测试。

```sh
python -m pip install .
python -m handoff_guard check /path/to/repo --base main
python -m handoff_guard check /path/to/repo --base main --head feature
python -m handoff_guard check /path/to/repo --base HEAD --workspace
python -m handoff_guard check /path/to/repo --base main --format markdown --output /outside/repo/review.md
```

安装本工具属于单独的可信操作；扫描器不会安装或执行目标仓库。开发时设置 `PYTHONPATH=src`，运行 `python -B -m unittest discover -s tests -v`。

## 结果如何理解

| 退出码 | 状态 | 含义 |
| --- | --- | --- |
| 0 | `clean` | 检查完成，没有命中「新增行上的阻断规则」；仍可能存在待人工复核项或历史风险。 |
| 1 | `violation` | 检查完成，至少一个新增目标行命中阻断规则。 |
| 2 | `invalid` | 输入无效、不支持、超出限制或无法完成检查，不能当作通过。 |

默认输出确定性的 JSON。每项提供规则 ID、仓库相对路径、目标行号（从 1 开始）、`severity`、`origin` 和固定原因。不输出源代码片段、凭据值、仓库绝对路径、Git 原始报错或传入的 ref 内容。路径中可识别的提供商 token 也会遮盖；Markdown 会转义路径中的标记字符。

`--output` 在目标仓库外**新建**报告文件，拒绝覆盖已有文件，也拒绝写进目标仓库；报告仍同时输出到 stdout。`origin: existing` 表示该风险行从基线保留，不单独导致退出码 1。已删除的风险不再出现在目标报告中；复制一条风险行算新增。这里判断的是文本变化，不能推断作者意图或真实运行情况。

## 固定规则

| ID | 级别 | 检查范围 |
| --- | --- | --- |
| HG001 | 阻断 | 同一行中，curl/wget/PowerShell 下载命令通过管道交给 shell 或表达式执行器。 |
| HG002 | 复核 | Python/JavaScript 执行入口，以及 CMake execute_process、自定义命令/目标；正常构建执行本身不会一律判为违规。 |
| HG003 | 阻断 | 支持的项目 Agent 配置中的宽泛权限字面量：`Bash(*)`、无限制 `Bash`、`Edit(*)`、`bypassPermissions`、`danger-full-access`、TOML `approval_policy = "never"`。 |
| HG004 | 复核 | npm 生命周期钩子声明、Python build-backend 声明。 |
| HG005 | 阻断 | 配置文件中的部分提供商 token 格式、足够长的凭据字面量赋值；不展示值。 |
| HG006 | 阻断 | 同一行下载后，通过 && 或分号调用 shell、解释器或相对路径可执行文件。 |

规则按文本匹配，注释、文档示例也属于数据。命中不是恶意代码定性。当前没有插件、规则配置或自动修复。跨行流程、别名、编码命令、间接下载及大量凭据类型可能漏检；短凭据和看起来像占位符的值也可能漏检。HG003 只识别少量字面量，不完整解释各 Agent 不断变化的权限语义。

## 两种扫描模式

- 默认将 `--base REF` 解析到提交，与已提交的 HEAD 比较；`--head REF` 可指定另一个已提交目标。默认不扫描未提交数据。
- `--workspace` 比较基线与磁盘上的最终文件：包括索引跟踪路径、未暂存修改，以及按 Git 忽略规则列出的未跟踪文件。暂存后又修改或删除的文件，以最终磁盘状态为准，不另外检查暂存的中间版本。
- 支持的项目 Agent 文件：`.claude/settings.json`、`.claude/settings.local.json`、`.codex/config.toml`、`.cursor/mcp.json`、`.vscode/mcp.json`、`.mcp.json`、`.gemini/settings.json`。检查 JSON/TOML 语法，JSON 顶层必须是对象且不能有重复键；不做完整厂商 schema 验证。
- 工作区模式下，即使被忽略，仍检查以上**固定路径**，以及根目录 `package.json`、`pyproject.toml`、`setup.py`、`setup.cfg`、`CMakeLists.txt`、`Makefile`、`GNUmakefile`、`justfile`、`Taskfile.yml`、`.env`、`.npmrc`、`.pypirc`。
- 其余被忽略的文件不扫描，不递归翻查被忽略的 .venv/node_modules、缓存或历史目录。不会读取用户主目录中的 Agent 配置、凭据或对话历史。已被 Git 跟踪的文件始终在范围内。
- 已提交和暂存的重命名采用 Git 50% 相似度映射；未暂存移动仅在文本完全相同、移除源唯一时识别。没有索引重命名元数据的「移动后又编辑」文件按新文件处理。

JSON 中的 coverage 记录文本文件数量、已检查快照中的二进制排除项和排除政策。退出码 0 只适用于这里明确的覆盖范围。

## 边界与限制

只支持独立、非裸 Git 仓库根目录。不支持 linked worktree、子模块、符号链接、Windows junction/reparse point、共享/替代对象库、Git 配置 include、partial clone、索引冲突和范围内不支持的文本编码；遇到时返回 2。非 UTF-8 Git 路径字节不支持。支持空格、制表符、换行和 Unicode 文件名；出于跨平台安全，拒绝反斜线、冒号或路径穿越部分。

Git 子进程使用解析后的提交 ID 和明确仓库路径，清除继承的 GIT_* 设置，不读取全局/系统 Git 配置，禁止 replace ref 和延迟网络拉取，关闭 fsmonitor、hooks、external diff、textconv，并禁止协议访问。工作文件由扫描器直接读取，**不让 Git 对工作区文件计算哈希**，避免触发 clean/smudge filter。不会运行目标脚本、安装器、构建或 Agent 指令，也不发起网络请求。Python 和 Git 安装本身必须可信。

固定上限：每个快照/工作区候选列表 2,000 个文件；单文件 1 MiB、10,000 行；各快照累计接受读取 16 MiB；Git 元数据 20,000 项；每个 Git 命令输出 4 MiB、15 秒。移除相同的前后缀行后，单次扫描中「旧行数 × 新行数」的累计比较规模不得超过 4,000,000。常见二进制后缀直接排除，其余二进制文件明确列入排除；已识别的文本/配置/可执行文本含二进制数据时返回 2。请在稳定的本地检出上扫描；它不能隔离并发的恶意文件系统修改。

本工具**不是沙箱、恶意软件安全证明、CVE 修复或完整秘密检测器**。退出码 0 不是执行目标代码的安全授权。详见 [安全范围](SECURITY.md)、[范围决策](docs/scope.md) 和 [实施计划](docs/implementation-plan.md)。

## 复现本地合成示例

```sh
python examples/make_demo.py /new/empty/demo-path
python -m handoff_guard check /new/empty/demo-path --base demo-base --head demo-clean
# 退出 0
python -m handoff_guard check /new/empty/demo-path --base demo-base
# 退出 1；example.invalid 的载荷只是文本，不会执行
python -m handoff_guard check /new/empty/demo-path --base missing-ref
# 退出 2
```

示例生成器仅使用可信 Git 创建本地合成提交。扫描不修改输入。上述托管 CI 结果与此前保留的本地验证记录分别列明；两者都不代表恶意代码隔离或设备验收。
