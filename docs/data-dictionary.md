# 数据字典

数据库由 `migrations/versions/0001_initial.py` 创建，并只通过 Alembic 迁移升级。

| 表 | 关键字段 | 约束与用途 |
|---|---|---|
| `products` | `sku`, `selling_points`, `status` | SKU 唯一；保存用户提供的商品事实 |
| `generation_batches` | `name`, `status` | 关联多个独立任务，支持启动、暂停、恢复、取消和汇总 |
| `assets` | `product_id`, `job_id`, `type`, `path`, `sha256` | 保存素材元数据；活动白底原图按商品唯一 |
| `generation_jobs` | `batch_id`, `status`, `current_stage`, `lease_until` | 保存一次完整生成工作流和恢复租约；可选归属一个批次 |
| `shots` | `job_id`, `shot_no`, `template_version` | 一个任务最多三个分镜，任务和镜头号唯一 |
| `stage_executions` | `stage`, `resource_key`, `idempotency_key` | 计费阶段幂等记录，成功记录不可重复执行 |
| `job_events` | `from_status`, `to_status`, `reason` | 保存状态变更时间线和操作者 |
| `reviews` | `review_type`, `decision`, `comment` | 记录图片和最终成片人工审核 |
| `provider_calls` | `provider_request_id`, `request_summary`, `cost` | 保存脱敏调用摘要、请求 ID、耗时和费用 |
| `provider_profiles` | `capability`, `mode`, `secret_ref`, `enabled` | 可选 Provider 配置；数据库不保存 API Key 明文 |

JSON 字段对应规范中的 `selling_points`、素材 `metadata`、阶段 `error_detail`、Provider `request_summary` 和 Profile `config`。PostgreSQL 部署可将这些字段升级为 JSONB 类型而不改变业务契约。
