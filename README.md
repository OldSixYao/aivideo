# AI Fashion Video Studio

本项目是本地运行的商品服饰视频生产工作台。当前仓库已初始化为 React/Vite 前端、FastAPI 后端、Celery Worker、Alembic 迁移、PostgreSQL/Redis 和 Nginx 本地入口。

## 本地启动

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose exec api alembic upgrade head
```

打开 `http://127.0.0.1:17860`。配置 Provider 前先确认 `.env` 中的 API Key、Base URL 和 Model Name。

## 开发检查

```powershell
python -m pip install -r backend/requirements-dev.txt
python -m pytest
npm --prefix frontend install
npm --prefix frontend run build
```

数据库只通过 Alembic 迁移管理。`data/` 下的素材、输出、备份、日志和密钥目录不会进入版本控制。
