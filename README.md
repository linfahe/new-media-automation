# 新媒体自动化内容管理平台

这是一个与 `wechat-mp` 完全独立的内容管理平台基础版本。后端使用 FastAPI 和 SQLite，前端使用 React、TypeScript、Ant Design 和 Vite，首次运行不需要外部数据库服务。

当前版本包含基础登录、退出、当前用户接口、健康检查和内容管理工作台。侧边栏保留了内容库、内容日历、渠道管理、系统设置等扩展模块位置，便于后续接入具体业务。

## 环境要求

- Python 3.11 或更高版本
- Node.js 18 或更高版本与 npm
- 可选（外网穿透）：[ngrok](https://ngrok.com/)（macOS 可通过 `brew install ngrok/ngrok/ngrok` 安装）

## 快速开始

首次准备依赖（如已安装可跳过）：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm install --prefix frontend
```

随后在项目根目录直接一键启动：

```bash
./start.sh
```

或执行：

```bash
python3 scripts/start.py
```

启动脚本会自动完成以下工作：

- 自动优先使用项目根目录的 `.venv` Python 环境，无需手动 `source .venv/bin/activate`。
- 默认加载根目录 `.env`；如果 `.env` 不存在，会自动从 `.env.example` 生成默认 `.env` 后直接启动。
- 默认开启自动热更新（前端 Vite HMR + 后端 Uvicorn `--reload`）。
- 前后端统一通过 `.env` 中 `APP_PORT`（默认 `8000`）访问：开发模式下 Vite 监听 `APP_PORT` 并将 `/api`、`/docs`、`/redoc`、`/openapi.json` 透明代理至内部后端端口；启动就绪后自动打印本地访问地址。
- 默认调用本机 `ngrok` 将 `APP_PORT` 暴露至公网，并将外网 HTTPS 访问地址打印在控制台。

常用启动参数：

```bash
# 指定自定义环境文件
./start.sh --env-file .env.local

# 仅本地运行（关闭 ngrok 外网穿透）
./start.sh --no-ngrok

# 关闭后端自动热重载
./start.sh --no-reload

# 仅启动后端（监听 APP_PORT；若已执行前端构建则自动托管 frontend/dist）
./start.sh --backend-only
```

## 环境变量说明

核心配置见 [.env.example](.env.example)：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `APP_ENV` | `development` | 运行环境标识 |
| `APP_HOST` | `127.0.0.1` | 统一入口监听地址（局域网访问可改为 `0.0.0.0`） |
| `APP_PORT` | `8000` | 前后端统一访问端口 |
| `APP_RELOAD` | `true` | 是否开启后端自动热重载 |
| `NGROK_ENABLED` | `true` | 启动时是否自动开启 ngrok 外网穿透 |
| `NGROK_AUTHTOKEN` | 空 | 可选，留空时自动复用本机 `ngrok.yml` 配置 |
| `NGROK_DOMAIN` | 空 | 可选，指定 ngrok 固定域名 |
| `DATABASE_PATH` | `backend/data/content_manager.db` | SQLite 数据库路径 |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` / `ADMIN_NAME` | 示例管理员账号 | 首次启动自动初始化的管理员账号 |
| `SESSION_TTL_HOURS` | `24` | 会话有效期（小时） |

## 默认账号和初始化

后端首次启动时会创建 `backend/data/content_manager.db`，并根据 `.env` 中的 `ADMIN_EMAIL`、`ADMIN_PASSWORD` 和 `ADMIN_NAME` 创建管理员账号。示例配置的默认登录信息是：

- 邮箱：`admin@example.com`
- 密码：`admin1234`

请在共享或公网访问环境中及时修改 `.env` 中的默认密码。数据库和 `.env` 已加入 `.gitignore`。

## 后端接口

- `GET /api/health` 健康检查
- `POST /api/auth/login` 登录并返回 Bearer token
- `POST /api/auth/logout` 退出当前 session
- `GET /api/auth/me` 获取当前用户
- `GET /api/content` / `GET /api/content/list` 获取受保护的内容列表
- `GET /api/content/overview` 获取受保护的内容首页概览

密码使用 Python 标准库 `hashlib.scrypt` 哈希，session token 只保存 SHA-256 摘要，默认有效期为 24 小时，可通过 `SESSION_TTL_HOURS` 调整。

## 构建与单进程托管

前端检查与构建：

```bash
npm run lint --prefix frontend
npm run build --prefix frontend
```

完成 `frontend/dist` 构建后，可以直接运行单进程后端在 `APP_PORT` 同时提供前端页面和 `/api` 接口：

```bash
./start.sh --backend-only --no-reload
# 或
.venv/bin/python backend/run.py
```

## 目录结构

```text
backend/
  app/
    main.py              FastAPI 应用、生命周期与构建产物静态托管
    config.py            根目录 .env 配置
    db.py                SQLite 初始化与数据访问
    security.py          密码哈希和 session token
    dependencies.py      认证依赖
    schemas.py           Pydantic 请求/响应模型
    routers/             API 路由聚合（health、auth、content）
  run.py                 后端独立启动入口
frontend/
  src/
    App.tsx              登录态根组件
    pages/
      LoginPage.tsx      登录页
      DashboardPage.tsx  内容管理工作台
    api/client.ts        API 客户端
    types.ts             前端类型定义
    styles.css           页面样式
  vite.config.ts         Vite 开发服务器与单端口代理配置
scripts/start.py         统一启动脚本（.env / 热更新 / 单端口 APP_PORT / ngrok）
start.sh                 根目录一键启动封装脚本
```
