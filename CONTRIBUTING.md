# Contributing to Change Journal

[中文](#如何参与) · [English](#contributing)

## 如何参与

欢迎提交能复现的场景，尤其是会话格式变化、决定分支、跨客户端续接和 Windows 兼容性。请只用虚构数据。提交问题时说明系统、Python 版本、最短命令、预期结果和实际结果。保护会话、台账、路径、凭据与个人信息。

```bash
python3 -m unittest discover -s tests -v
python3 examples/boarding.py
```

修改读取器时，补一份最小的合成测试，验证非可见消息不会被保留。修改写入逻辑时，验证旧记录仍可读、重复请求不会产生第二条事实、原始文件字节未变。影响用户的变动请同步两个 README 或时间线指南。

## Contributing

Reports with small, synthetic reproductions are especially useful. Include your OS, Python version, exact commands, expected behavior and observed output. Keep real transcripts, journals, private paths, identities and credentials out of issues and patches.

Run the two commands above. When adding a reader, test both visible messages and excluded blocks. For changes to the writer, check backward compatibility, retry identity and byte-for-byte preservation of earlier events. Update the relevant bilingual docs.

The optional `CHANGE_JOURNAL_HOST_TEST=1` cases launch an installed Codex CLI against a local fixture. They require separately reviewed host hooks and do not call an external model. Leave them off when the host is not configured. Windows CI also runs the PowerShell smoke tests.
