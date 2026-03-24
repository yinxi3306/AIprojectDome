# AIprojectDome

## 本地日志 Web 查看器

前后端目录：`frontend/`（静态页面）、`backend/`（FastAPI）。

### 环境

- Python 3.10+（已安装 `pip`）

### 配置

1. 复制 [backend/.env.example](backend/.env.example) 中的说明，设置环境变量 **`LOG_ROOT`** 为**本机日志目录的绝对路径**（仅该目录下的文件可被列出与读取）。
2. 未设置 `LOG_ROOT` 时，默认使用**仓库根目录**（便于本地试跑）。

### 安装与启动

在 `backend` 目录执行：

```powershell
cd backend
pip install -r requirements.txt
$env:LOG_ROOT = "D:\path\to\your\logs"
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

浏览器打开：<http://127.0.0.1:8000/>

开发时自动重载可加 `--reload`：

```powershell
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### API（摘要）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查，返回当前 `LOG_ROOT` |
| GET | `/api/logs` | 列出 `LOG_ROOT` 下所有文件（递归） |
| GET | `/api/logs/content?path=相对路径&offset=&limit=` | 按行分页 |
| GET | `/api/logs/tail?path=相对路径&lines=` | 末尾若干行 |

同一进程同时提供上述 API 与 `frontend/` 静态资源（同源，无需单独配置 CORS）。

### 其他

仓库中另有示例工程 `springboot-app/`，与日志查看器独立。
