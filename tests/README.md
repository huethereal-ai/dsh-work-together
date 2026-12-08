# 测试

项目测试统一使用 Python 标准库 `unittest`，测试代码位于 `tests/unit` 和 `tests/test_mcp_smoke.py`。

在项目根目录、验证虚拟环境中运行完整发现：

```powershell
.\validation\.run\venv\Scripts\python.exe -m unittest discover -s tests -v
```

只运行核心单元测试：

```powershell
.\validation\.run\venv\Scripts\python.exe -m unittest discover -s tests\unit -v
```

`pyproject.toml` 声明 `mcp>=2.3.0,<3`。验证环境当前安装 MCP SDK 2.3.0，可用以下命令核对：

```powershell
.\validation\.run\venv\Scripts\python.exe -c "import importlib.metadata as md; print(md.version('mcp'))"
```
