# 新媒体自动化内容管理平台

这是一个与 `wechat-mp` 完全独立的内容管理平台基础版本。后端使用 FastAPI 和 SQLite，前端使用 React、TypeScript、Ant Design 和 Vite，首次运行不需要外部服务。

当前版本包含基础登录、退出、当前用户接口、健康检查和内容管理首页。内容菜单保留了内容库、内容日历、渠道管理等扩展位置，暂不绑定具体公众号业务。

## 环境要求

- Python 3.11 或更高版本
- Node.js 18 或更高版本
- npm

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

启动脚本会自动完成以下本地初始化工作：

- 自动优先使用项目根目录的 `.venv` Python 环境，无需手动 `source .venv/bin/activate`。
- 默认加载根目录 `.env`；如果 `.env` 不存在，会自动从 `.env.example` 生成默认 `.env` 后直接启动。
- 自动按环境文件中的 `APP_HOST`、`APP_PORT` 和 `FRONTEND_ORIGIN` 启动前后端并配置 `/api` 代理。
- 如需指定其他环境文件，可执行 `./start.sh --env-file .env.local` 或 `ENV_FILE=.env.local ./start.sh`。

启动后打开 <http://localhost:5173> 即可访问。

## 默认账号和初始化

后端首次启动时会创建 `backend/data/content_manager.db`，并根据 `.env` 中的 `ADMIN_EMAIL`、`ADMIN_PASSWORD` 和 `ADMIN_NAME` 创建管理员账号。示例配置的默认登录信息是：

- 邮箱 `admin@example.com`
- 密码 `admin1234`

请在共享环境中修改 `.env` 中的默认密码。数据库和 `.env` 已加入 `.gitignore`。

## 后端接口

- `GET /api/health` 健康检查
- `POST /api/auth/login` 登录并返回 Bearer token
- `POST /api/auth/logout` 退出当前 session
- `GET /api/auth/me` 获取当前用户
- `GET /api/content` 获取受保护的内容列表
- `GET /api/content/list` 内容列表的兼容路径
- `GET /api/content/overview` 获取受保护的内容首页概览

密码使用 Python 标准库 `hashlib.scrypt` 哈希，session token 只保存 SHA-256 摘要，默认有效期为 24 小时，可通过 `SESSION_TTL_HOURS` 调整。

## 单独开发和构建

后端：

```bash
cd backend
python3 -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

前端：

```bash
cd frontend
npm run dev
npm run lint
npm run build
```

生产部署可以先执行 `npm run build`，再将 `frontend/dist` 部署到静态服务器，并把 `/api` 指向 FastAPI 服务。当前基础版本保持前后端分离，后续可按部署需要增加统一网关或由 FastAPI 托管静态文件。

## 目录结构

```text
backend/
  app/
    main.py              FastAPI 应用和生命周期
    config.py            根目录 .env 配置
    db.py                SQLite 初始化与数据访问
    security.py          密码哈希和 session token
    dependencies.py      认证依赖
    routers/             health、auth、content 路由
  run.py
frontend/
  src/
    App.tsx              登录页和受保护应用壳
    api/client.ts        API 客户端
    styles.css           页面样式
scripts/start.py         一键启动前后端
```
