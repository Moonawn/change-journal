<div align="center">

<h1 align="center"><img src="assets/cover-timeline.png" alt="Change Journal" width="100%"></h1>

### 半年后，依然知道当初为什么这样决定。

给人和 AI Agent 共用的本地项目时间线。沿着一次变更，找回当时的讨论、备选方案和验证证据。

**简体中文** · [English](README.en.md)　·　[运行示例](#运行示例) · [快速开始](#快速开始) · [回看对话](#回看对话) · [时间线指南](references/history.md) · [接入 Agent](#接入-agent)

[![Tests](https://github.com/Moonawn/change-journal/actions/workflows/test.yml/badge.svg)](https://github.com/Moonawn/change-journal/actions/workflows/test.yml) [![MIT](https://img.shields.io/badge/license-MIT-467b70)](LICENSE) [![Python](https://img.shields.io/badge/python-3.9%2B-3f6177)](https://www.python.org/)

</div>

<a id="从一次变更开始"></a>

## 运行示例

只需 Git 和 Python 3.9+。无需安装依赖、配置模型或启动服务。

```bash
git clone https://github.com/Moonawn/change-journal.git
cd change-journal
python3 examples/boarding.py
```

Windows 使用 `python examples/boarding.py` 或 `py -3 examples/boarding.py`。示例在临时目录中写入四个决定，从合并结果追溯两个分支，再读回最初的提问。退出后自动清理，不接触真实台账。

<details>
<summary><strong>展开示例 · 为什么保留离线验票？</strong></summary>

Git 能找到引入离线验票的提交。接手项目的人还有一个问题，删掉这段逻辑，乘客会遇到什么？

![码头断网时，在线核验和离线验票从同一目标分出，最后合并为本地先验、联网再核。](assets/timeline-zh.svg)

在这个虚构项目里，码头经常断网。只查服务器，断网时乘客无法登船。只验离线票，又可能漏掉临时退票。团队最终决定先在本地验票，恢复连接后再核对。两条路径和各自的依据都保留在时间线上。

</details>

| 想知道什么 | 从哪里开始 |
| --- | --- |
| 当时为什么选这个方案？ | `timeline --find "退票"` 查理由，再用 `timeline --event ID` 沿父节点回溯 |
| 同一个问题还试过什么？ | `timeline --work-id boarding` 看已记录的分支和合并 |
| 用户当时怎么说的？ | 按会话找轮次，用 `replay` 核对原始来源或保留的文本 |
| 后来真的做完了吗？ | `query --path … --format text` 查验证、限制和未决动作，`show ID` 查证据 |
| 历史记录后来变过吗？ | `seal` 留存校验清单，`verify` 检查当时记录的文件 |

<a id="安装"></a>
<a id="使用"></a>

## 快速开始

在克隆目录中记录第一个选择。没有代码提交也能记录决定。

```bash
python3 scripts/change_journal.py init
python3 scripts/change_journal.py decide --work-id boarding --summary "保留离线验票" --why "码头断网时仍需登船"
python3 scripts/change_journal.py timeline --work-id boarding
```

以后改变主意，将原事件 ID 传给 `--parent`，追加新决定。从同一事件继续两次会留下两条分支。重复 `--parent` 可合并来源。没有明确联系的事件按时间展示，不猜测因果。

**决定、实施、验证各有依据。** `decide` 只表示作出了选择。执行后使用 `record` 留下实际结果。分支和合并不会自动关闭待办。[分支、合并与校验示例](references/history.md#时间线)

<details>
<summary><strong>安装为 Skill，或让多个客户端共享同一份台账</strong></summary>

若克隆目录已经放在宿主发现 Skills 的位置，直接检查宿主能否读取 [SKILL.md](SKILL.md)。首次安装也可以选择下方路径。已有同名目录时先备份，避免覆盖本地定制。

macOS / Linux

```bash
git clone https://github.com/Moonawn/change-journal.git "$HOME/.agents/skills/change-journal"
cd "$HOME/.agents/skills/change-journal"
python3 scripts/change_journal.py init
```

Windows PowerShell

```powershell
$skillDir = Join-Path $HOME '.agents/skills/change-journal'
git clone https://github.com/Moonawn/change-journal.git "$skillDir"
Set-Location "$skillDir"
python scripts/change_journal.py init
```

默认数据目录为 `~/.local/share/change-journal/`。环境变量 `CHANGE_JOURNAL_ROOT` 或子命令前的 `--root` 可以指定其他目录。接入方需使用同一个数据目录、兼容的程序版本和相应的文件权限。宿主发现 Skill 与自动接入 Hook 是两件事。

</details>

## 回看对话

先在一份获准读取的原生 JSONL 中找词。下面的命令只读，不建立索引。

```bash
python3 scripts/trace_collect.py search --agent codex --file session.jsonl --find "退票"
```

若要跨会话继续查看，使用 `collect` 建立本地轮次索引。默认保存时间、来源标识和指纹，**不保存聊天正文**。原始文件清理后，仅凭索引无法恢复原话。确需长期回看时，可明确选择 `--keep-visible` 保存可见用户文本和最终答复的本机明文副本。[导入、回放与隐私边界](references/history.md#从对话定位到决定)

<a id="交给-agent"></a>

## 接入 Agent

> 使用 change-journal，帮我找出为什么保留离线验票。沿历史记录还原当时的约束和其他方案，列出证据。没有记录的部分请说明缺口。

| 接入方式 | 能做到什么 |
| --- | --- |
| 通用 Skill / CLI | 能运行 Python 的客户端可按需记录和读取同一台账。查询默认最多 3 项、2,000 字符 |
| Codex | 原生会话索引与回放。可选 Hook 关联轮次，保留可能发生过操作的线索 |
| Claude Code | 支持指定的 JSONL 会话格式，按用户消息和结束标记配对 |
| CiNDY | 实验性 `survey` 可读会话元数据和部分变更集 |
| Hermes | 通过 JSON 适配器写入事件，按 Profile 隔离 |

共享台账不会让其他 Agent 自动读取聊天或执行任务。Hook 观察不能证明任务完成。[接入细节](references/schema.md#适配器与隐私)

<details>
<summary><strong>数据、备份和更新</strong></summary>

```text
journal/
├── events/          追加的变更和决定
├── turns/           显式导入的轮次索引
├── clips/           按需保留的可见文本
├── views/           可重建的 Markdown 审阅页
├── registry.json    路径归属
└── work-items.json  可选的历史归类
```

运行 `python3 scripts/change_journal.py render` 后打开 `views/00_审阅入口_REVIEW.md`。视图反映上次生成时的状态。`query` 和 `timeline` 直接读取事件。

追加写入保留旧事件。父节点指纹和独立校验清单能发现部分事后改动。拥有写权限的人仍可修改本机文件。重要清单和备份请单独保管。程序不自动上传记录，脱敏也无法保证输入可公开。

更新前备份程序、数据和宿主配置，记下当前提交。仅在无本地修改的克隆中使用 `git pull --ff-only`。更新后运行 `doctor` 和一次真实查询。回退代码不会撤销历史事实。旧版可能不理解新字段，勿混用写入程序。

</details>

## 参与开发

```bash
python3 -m unittest discover -s tests -v
```

[持续集成](https://github.com/Moonawn/change-journal/actions/workflows/test.yml)覆盖 Linux、macOS 和 Windows。真实宿主测试需单独启用。[贡献与测试指南](CONTRIBUTING.md) · [事件规范](references/schema.md) · [MIT 许可证](LICENSE)

Copyright © 2026 Moonawn
