# Contributing to Change Journal

[简体中文](#如何参与) · [English](#contributing) · [Tests](#tests)

## 如何参与

欢迎报告会话格式变化、分支追溯、跨客户端续接和 Windows 兼容性问题。

**提交 Issue** 时，请提供系统、Python 版本、最短复现命令、预期结果和实际结果。用虚构数据重现问题。终端输出和截图可能含有主机名、用户名、绝对路径、会话标识或聊天片段，请勿附上真实台账、原始会话或凭据。

**提交改动** 前，请运行下方[测试与示例](#tests)，再按涉及的部分核对。

- 读取会话时，用最小合成样例验证可见内容正确保留，排除项不会写入。
- 写入事件时，验证旧记录仍可读取，重试不会重复记账，既有事件的字节保持不变。
- 使用方式变化时，同步更新中英文 README 或[时间线指南](references/history.md#时间线)。

## Contributing

Small reproductions are especially useful for transcript formats, decision branches, handoffs between clients and Windows compatibility.

**Reporting an issue.** Include the OS, Python version, shortest commands that reproduce the issue, expected behavior and actual output. Use fictional data. Check screenshots and output for hostnames, usernames, absolute paths, session IDs and excerpts. Keep real journals, transcripts and credentials private.

**Submitting a change.** Run the [tests and demo](#tests), then check the relevant behavior.

- For transcript readers, test both visible messages and excluded blocks with a minimal synthetic fixture.
- For writers, verify backward compatibility, retry identity and byte-for-byte preservation of existing events.
- For user-facing changes, update the relevant bilingual READMEs or [history guide](references/history.md#history).

## Tests

```bash
python3 -m unittest discover -s tests -v
python3 examples/boarding.py
```

[CI](https://github.com/Moonawn/change-journal/actions/workflows/test.yml) · Linux · macOS · Windows (PowerShell 5.1 & 7)

Windows 可将 `python3` 换成 `python` 或 `py -3`。真实宿主测试默认关闭。确认本机 Codex CLI 和 Hook 配置适合测试后，才启用 `CHANGE_JOURNAL_HOST_TEST=1`。测试使用本地模拟响应。

On Windows, replace `python3` with `python` or `py -3`. The optional `CHANGE_JOURNAL_HOST_TEST=1` cases launch an installed Codex CLI against a local fixture. Review host hooks before enabling them. They do not call an external model.
