# 时间线与会话证据 · Decision history and source evidence

[中文首页](../README.md) · [English README](../README.en.md) · [简体中文](#时间线) · [English](#history)

## 时间线

[记下理由](#记下理由) · [分支与合并](#分支与合并) · [查询](#查询历史) · [会话证据](#从对话定位到决定) · [校验](#防止静默改写)

命令在仓库目录执行。以下选项适用于 Python 3.9+，Windows 可将 `python3` 换成 `python` 或 `py -3`。下列命令会写入当前台账。只想试用时，运行 `python3 examples/boarding.py`，它会自动清理临时数据。

### 记下理由

```bash
python3 scripts/change_journal.py decide --work-id boarding --summary "断网时继续登船" --why "码头信号不稳定"
python3 scripts/change_journal.py timeline --work-id boarding
```

### 分支与合并

用返回的事件 ID 替换 `FIRST`。以下两条路径共享一个起点，各自的理由保留在原记录里。

```bash
python3 scripts/change_journal.py decide --parent FIRST --summary "在线核验" --why "服务端能看到临时退票"
python3 scripts/change_journal.py decide --parent FIRST --summary "离线验票" --why "断网也能检查已签发的票"
```

用这两次返回的 ID 替换 `A` 和 `B`。再用新决定的 ID 替换 `TIP`。

```bash
python3 scripts/change_journal.py decide --parent A --parent B --summary "本地先验，联网再核" --why "保证登船效率，保留退票核对"
python3 scripts/change_journal.py timeline --event TIP
python3 scripts/change_journal.py timeline --find "退票" --format json
```

- `decide` 是一条 `decision` 事件，默认 `observed / not_run`。`--actor` 默认 human，Agent 代记时填实际名称。它不声称已经实施。变更可以用 `record --parent TIP` 连接该决定。撤回也应追加新事件。
- 首条决定给出稳定的 `--work-id`。父事件须是同一事项、对象、主机和 Profile 的既有事件。同一节点有多个后继时形成分支，同一后继有多个父节点时表示合并。没有明确来源就留空。普通关联、关闭待办、替代待办分别使用原有字段，父子关系没有关闭语义。

### 查询历史

- 可按 `--work-id`、`--path`、`--session-id`、`--day YYYY-MM-DD`（UTC）、`--find`（摘要、原因、标题、事项 ID、标签）筛选，组合时取交集。`--event` 只沿明确记录的父关系回溯。默认显示最近 12 项，页内按发生时间排列。`--offset 12 --limit 12` 查看更早的结果。审阅名单时用 `--host-id`、`--profile-id` 确定范围。自动化建议使用 `--format json`。
- 旧事件也可查。没有记录的理由不会自动生成，时间相邻也不构成因果。`render` 会在相应的事项卡中显示决定与来源。完整结构见[事件规范](schema.md)。

查简称时，`timeline` 和 `search` 都支持 `--find MIT --word`。它匹配“采用MIT协议”和“MIT”，跳过 `commit`、`limit`、`MIT2`。边界按英文字母、数字和下划线判断，不做中文分词。省略 `--word` 仍按子串查找。

### 从对话定位到决定

只处理你获准读取的文件。`search --file` 的终端输出含有对话片段，不写台账。`collect` 显式读取一个原生 JSONL 文件，保留轮次定位信息和内容指纹。不会把每轮讨论变成事件。下例中的文件名和 ID 需要替换。

```bash
python3 scripts/trace_collect.py search --agent codex --file session.jsonl --find "退票"
python3 scripts/trace_collect.py collect --agent codex --file session.jsonl
python3 scripts/change_journal.py timeline --session-id SESSION
python3 scripts/trace_collect.py replay REF --file session.jsonl
```

- **定位文件**　在 Codex 宿主中可把 `--file session.jsonl` 换成 `--current`，只定位当前会话。
- **核对原文**　`REF` 是时间线中的 `turn` 引用或搜索结果中的 `ref`。没有索引时可用 `replay REF --file session.jsonl` 直接核对搜索结果。Claude Code 需加 `--agent claude-code`，查询时指定过的主机和 Profile 也要保持一致。
- **关联决定**　从事件回到轮次依赖相同的 Agent、主机、Profile、会话与轮次 ID。使用 `--actor codex` 或 `--actor claude-code`，必要时显式传入已核实的 `--session-id` 和 `--turn-id`。不要猜测或伪造 ID。没有精确关联的轮次仍可按会话查询。仅有状态、缺少消息正文时不会补写原话。

#### 可选的明文副本

如需在原文件清理后回看文字，可对明确选定且获准保留的文件另加 `--keep-visible`。它把可见用户文本和最终回复以**本机明文**保存到 `clips/`。不含原始工具输出、推理块、图片或系统消息。会话中粘贴的敏感文本仍可能保留，内置脱敏仅覆盖部分格式。保留前检查内容、访问权限和备份去向。不同授权范围的会话请分开保存到不同的 `--root`。只要定位信息时不要开此选项。

```bash
python3 scripts/trace_collect.py collect --agent codex --file session.jsonl --keep-visible
python3 scripts/trace_collect.py search --agent codex --find "退票"
python3 scripts/trace_collect.py replay REF
```

#### 读取范围与重复导入

| 来源 | 支持范围 |
| --- | --- |
| Codex | `session_meta` + `task_started` + `item_completed` + `task_complete` 或 `turn_aborted`。只取用户文本和 `final_answer`。 |
| Claude Code | `--agent claude-code`。非支线、带 sessionId 的用户消息到 end_turn / stop_sequence。使用 promptId 或用户消息 uuid，忽略工具回传。不同宿主版本可能缺失结束标记。 |
| CiNDY | `survey` 仅统计现有会话元数据和可读变更集，不提供全文导入。该命令会扫描多个本地来源，范围比单文件查询大。 |
| 其他客户端 | 通过 CLI 或适配器写事件。未承诺自动读取其原生聊天。 |

每次显式导入重新读取所选文件。`incomplete` 统计未闭合或无法配对的部分，损坏的 JSONL 会使本次解析失败。重复导入同一内容不新增轮次。相同轮次的可见内容改变时，新旧引用并存。不覆盖旧副本。未启用正文保留时，原文件删除或发生变化后可能无法回放。`turns/` 的指纹针对筛选及脱敏后的文字和轮次元数据，不是原始文件签名。导入不自动建立因果关系。

### 防止静默改写

```bash
python3 scripts/change_journal.py seal history.seal.json
python3 scripts/change_journal.py verify history.seal.json
```

- **保存**　在台账之外新建清单，将清单与输出的摘要保存在可信的独立位置。重要记录另行备份。
- **范围**　清单覆盖当时的 `events/`、`turns/` 和 `clips/`，排除配置、视图和原生聊天文件。
- **验证**　允许后续追加。已登记文件缺失或改变时 `verify` 返回 1。`doctor` 还会核对已声明父事件的内容指纹。持有写权限的人可同时更改文件和同机清单。

## History

[Decisions](#record-a-decision) · [Branches](#branch-and-merge) · [Search](#search-the-timeline) · [Conversations](#visible-conversation-evidence) · [Integrity](#integrity)

Run from the repository directory. Replace `python3` with `python` or `py -3` on Windows. The commands below write to the current journal. For a disposable demo, run `python3 examples/boarding.py`.

### Record a decision

```bash
python3 scripts/change_journal.py decide --work-id boarding --summary "Keep boarding open" --why "The pier loses signal"
python3 scripts/change_journal.py timeline --work-id boarding
```

### Branch and merge

Replace `FIRST` with the event ID from the first decision.

```bash
python3 scripts/change_journal.py decide --parent FIRST --summary "Check online" --why "Catch last-minute refunds"
python3 scripts/change_journal.py decide --parent FIRST --summary "Check offline" --why "A signed pass works offline"
```

Replace `A` and `B` with the two new event IDs. Use the merge event ID for `TIP`.

```bash
python3 scripts/change_journal.py decide --parent A --parent B --summary "Verify locally, reconcile later" --why "Keep boarding open and check refunds on reconnect"
python3 scripts/change_journal.py timeline --event TIP
python3 scripts/change_journal.py timeline --find "refund" --format json
```

`decide` records a choice with `observed / not_run` status. Set `--actor` for the actual writer (default `human`). Start with a stable work ID. Continue a decision with `--parent` on either `decide` or `record`. Siblings are branches. Multiple parents are a merge. Parent IDs must belong to one work item, scope, host and profile. These links never close follow-ups. Record corrections as new events. Historical events remain searchable without inferred ancestry.

### Search the timeline

`timeline` accepts `--event` (explicit ancestry), `--work-id`, `--path`, `--session-id`, `--day YYYY-MM-DD` (UTC), `--find` (summary, reason, title, work ID and tags), and host/profile filters. Filters intersect. The default is the latest 12 results in chronological order. Use `--offset 12 --limit 12` to read the preceding page. Dates in the original Markdown views use Asia/Shanghai.

For acronyms, use `--find MIT --word` in either `timeline` or `search`. This matches “MIT” and “采用MIT协议” while skipping `commit`, `limit` and `MIT2`. Boundaries use ASCII letters, digits and underscores. Omit `--word` for the original substring search.

### Visible conversation evidence

```bash
python3 scripts/trace_collect.py search --agent codex --file session.jsonl --find "refund"
python3 scripts/trace_collect.py collect --agent codex --file session.jsonl
python3 scripts/change_journal.py timeline --session-id SESSION
python3 scripts/trace_collect.py replay REF --file session.jsonl
```

- **Search.** Use a file you have permission to read. Search prints matching excerpts to the terminal without writing an index. A search result can be replayed directly with the same file, agent, host and profile, without collecting it first.
- **Replay.** Inside Codex, `--current` can replace `--file session.jsonl`. Use the reference printed by the timeline or search.
- **Link decisions.** Only exact agent, host, profile, session and turn IDs link an event to a turn. Supply matching IDs when recording if the host does not provide them. Unlinked turns remain discoverable by session. Imports never promote turns to decisions.

#### Supported sources

- **Codex** uses session metadata, turn boundaries and completed user/final answer items. **Claude Code** (`--agent claude-code`) uses main-thread user records with sessionId and promptId or uuid, followed by end_turn or stop_sequence. Versions may differ. Unmatched boundaries count as incomplete. CiNDY is metadata-only in the separate, broader `survey` command.
- Each import reads one selected JSONL file. Repeated imports reuse identical references. Revised visible content gets a separate reference. Missing or changed originals may prevent replay.

#### Optional plaintext retention

Add `--keep-visible` to `collect` only for authorized material. This retains visible user and final answer text in `clips/`. Reopen with `replay REF` or search retained clips with `search --agent codex --find "refund"`. Host tool messages, hidden reasoning, system records and images are excluded. Pasted text can still be sensitive. Redaction is best effort. Use separate journal roots and appropriate filesystem permissions.

### Integrity

```bash
python3 scripts/change_journal.py seal history.seal.json
python3 scripts/change_journal.py verify history.seal.json
```

- **Storage.** Keep the manifest and its digest outside the journal in trusted storage. Keep independent backups. Someone who can change the journal may also be able to replace a nearby manifest.
- **Coverage.** The manifest covers existing event, turn and clip files. It excludes configuration, views and native transcripts. Turn fingerprints cover normalized metadata and filtered visible text.
- **Verification.** Additions are allowed. Changed or missing sealed files cause exit code 1. The `doctor` command also checks explicit parent digests.
