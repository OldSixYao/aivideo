# 本地运维

## 日常启动

```powershell
./scripts/init-data.ps1
Copy-Item .env.example .env
docker compose up --build -d
docker compose exec api alembic upgrade head
python scripts/healthcheck.py
```

`web` 只把宿主机 `127.0.0.1:17860` 映射到 Nginx；图片、视频、合成分别进入独立 Celery 队列。

## 备份与恢复

`scripts/backup.ps1` 生成 PostgreSQL 逻辑备份和素材/输出压缩包。恢复脚本要求人工输入 `RESTORE`，并且不会接受不存在的路径。

## 清理

```powershell
python scripts/cleanup.py --dry-run
python scripts/cleanup.py
```

清理只处理 `assets/processed`、`assets/thumbnails`、`assets/generated/failed` 和 `outputs/preview`，不会删除原图或 `outputs/final`。正式运行前建议先执行 dry run；API 的 `/api/v1/system/cleanup` 默认也是 dry-run，并会跳过仍被资产记录引用的文件。
