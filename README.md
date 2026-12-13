<h1 align="center"><img src="assets/cover-timeline.png" alt="Change Journal" width="100%"></h1>

<div align="center">

**半年后，依然能回答「当时为什么这么做？」**

人和 AI Agent 共用的本地项目时间线。\
沿着变更，找回当时的对话、选择与证据。

[English](README.en.md) · [快速开始](#快速开始) · [接入 Agent](#接入-agent) · [时间线指南](references/history.md#时间线)

[![Tests](https://github.com/Moonawn/change-journal/actions/workflows/test.yml/badge.svg)](https://github.com/Moonawn/change-journal/actions/workflows/test.yml) [![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-5c646e)](https://www.python.org/) [![MIT](https://img.shields.io/badge/license-MIT-99412d)](LICENSE)

</div>

<a id="从一次变更开始"></a>

## 运行示例

**离线验票这段代码，现在能删吗？** Git 能找到引入它的提交。沿着 Change Journal 的记录往回看，会发现码头经常断网，而退票信息只有服务器知道。团队因此决定先在本地验票，联网后再核对。

```bash
git clone https://github.com/Moonawn/change-journal.git
cd change-journal
python3 examples/boarding.py
```

只需 Git 和 Python 3.9+。Windows 可将 `python3` 换成 `python` 或 `py -3`。示例用虚构数据创建临时台账，从合并点回溯两条分支，最后读回最初的提问。退出时自动清理。

<details>
<summary><strong>查看四个决定如何连成一条时间线</strong></summary>

![码头信号不稳定。在线核验和离线验票从同一个目标分出，最终合并为本地先验、联网再核。](assets/timeline-zh.svg)

回到最初的问题「码头断网时，乘客怎么登船？」就能看出，删掉离线验票会让登船重新依赖网络。用[分支与合并示例](references/history.md#记下理由)可以逐条重建这段历史。

</details>

<a id="安装"></a>
<a id="使用"></a>

## 快速开始

下面的命令会写入**自己的台账**。在刚才的仓库目录中，把示例里的事项、决定和理由换成你的内容。

```bash
python3 scripts/change_journal.py init
python3 scripts/change_journal.py decide --work-id boarding --summary "保留离线验票" --why "码头经常断网"
python3 scripts/change_journal.py timeline --work-id boarding
```

- **决定有变**，用 `--parent` 指向原事件，追加新决定。旧记录仍可查。
- **方案分叉**，从同一事件分别继续。合并时重复传入 `--parent`，保留双方依据。
- **完成实施**，用 `record` 写下结果和验证证据。决定或合并本身不会关闭待办。

| 你想查什么 | 用哪个命令 |
| --- | --- |
| 当时的理由 | `timeline --find "断网"` |
| 决定从何而来 | `timeline --event ID` |
| 同一事项的其他分支 | `timeline --work-id boarding` |
| 验证结果和未决动作 | `query --path PATH --format text` |
| 一条记录的完整证据 | `show ID` |

表中省略了 `python3 scripts/change_journal.py`。用真实的事件 ID 或目标路径替换占位符。

<a id="交给-agent"></a>

## 接入 Agent

> 用 change-journal 查一下，当时为什么保留离线验票？找出比较过的方案和当时的依据。有哪部分缺少记录，也请标出来。

客户端需要能运行 Python，并能找到 [SKILL.md](SKILL.md)。多个客户端可以读写同一台账。每个客户端按需查询，文本摘要默认最多 3 项、2,000 字符。

<details>
<summary><strong>安装 Skill · macOS、Linux 和 Windows</strong></summary>

已有克隆时，按客户端的说明注册现有目录即可。首次安装可选下面一种方式，前提是客户端支持 `~/.agents/skills/`。已有同名目录时先备份本地定制。

**macOS / Linux**

```bash
git clone https://github.com/Moonawn/change-journal.git "$HOME/.agents/skills/change-journal"
cd "$HOME/.agents/skills/change-journal"
python3 scripts/change_journal.py init
```

**Windows PowerShell**

```powershell
$skillDir = Join-Path $HOME '.agents/skills/change-journal'
git clone https://github.com/Moonawn/change-journal.git "$skillDir"
Set-Location "$skillDir"
python scripts/change_journal.py init
```

共享台账需要相同的数据目录、兼容的写入程序和相应的文件权限。安装 Skill 不会自动启用 Hook。详见[适配器与隐私](references/schema.md#适配器与隐私)。

</details>

<details>
<summary><strong>各客户端能读取什么？</strong></summary>

| 客户端 | 接入范围 |
| --- | --- |
| 通用 Skill / CLI | 按需读写事件，查询决定与证据 |
| Codex | 原生会话索引与回放，可选 Hook 关联轮次、记录操作线索 |
| Claude Code | 在支持的 JSONL 中配对用户消息和结束标记 |
| CiNDY | 实验性 `survey` 读取会话元数据和部分变更集 |
| Hermes | 通过 JSON 适配器写入事件，按 Profile 隔离 |

共享台账不会让 Agent 自动读取其他客户端的对话。Hook 观察也不能证明任务已经完成。

</details>

## 回看对话

先在一份获准读取的会话文件中查找原话。将 `session.jsonl` 换成实际文件路径。

```bash
python3 scripts/trace_collect.py search --agent codex --file session.jsonl --find "退票"
```

| 操作 | 本地保留什么 |
| --- | --- |
| `search --file` | 只读，终端会显示命中片段 |
| `collect` | 轮次标识、时间和内容指纹。原文件丢失后，索引无法恢复原话 |
| `collect --keep-visible` | 额外保存用户可见文本和最终答复的**明文副本** |

用 `replay` 回看原始文件或已保留的文本。详见[从对话定位到决定](references/history.md#从对话定位到决定)。

## 数据与隐私

默认台账在 `~/.local/share/change-journal/`。可设置 `CHANGE_JOURNAL_ROOT`，或在子命令前传入 `--root`。建议把不同授权范围的台账分开，放在代码仓库之外。

**程序不会自动上传台账。** 事件和查询结果可能包含主机名、文件路径或会话标识。分享截图、提交 Issue 或让外部模型读取前，请检查内容。公开示例请使用虚构数据。

<details>
<summary><strong>文件位置、完整性校验与升级</strong></summary>

```text
journal/
├── events/          追加的变更和决定
├── turns/           显式导入的轮次索引
├── clips/           可选的明文副本
├── views/           可重建的 Markdown 审阅页
├── registry.json    路径归属
└── work-items.json  可选的历史归类
```

- **审阅**　运行 `python3 scripts/change_journal.py render` 后打开 `views/00_审阅入口_REVIEW.md`。视图反映上次生成时的状态。`query` 和 `timeline` 直接读取事件。
- **校验**　用 `seal` 创建独立清单，再用 `verify` 检查已记录文件。写权限仍允许修改本地文件，请独立保管清单和备份。详见[完整性校验](references/history.md#防止静默改写)。
- **升级**　备份程序、数据和宿主配置，记下当前提交。仅在干净的克隆中运行 `git pull --ff-only`。随后运行 `doctor` 和一次已知查询。回退代码会保留已写入的事件，避免混用不兼容的写入版本。

</details>

## 参与开发

[贡献与测试](CONTRIBUTING.md#如何参与) · [事件规范](references/schema.md) · [持续集成](https://github.com/Moonawn/change-journal/actions/workflows/test.yml) · [MIT 许可证](LICENSE)

Copyright © 2026 Moonawn
