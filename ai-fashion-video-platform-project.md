# AI 服装商品短视频批量生产系统实施文档

## 1. 文档信息

| 项目 | 内容 |
|---|---|
| 项目名称 | AI 服装商品短视频批量生产系统 |
| 文档版本 | v1.0 |
| 文档性质 | 可开发、可测试、可部署的实施基线 |
| 当前阶段 | 开发前准备 |
| 部署方式 | Windows 本地部署，在线调用图片、视频和语音模型 API |
| 目标平台 | TikTok，后续可扩展到 Instagram Reels 和 YouTube Shorts |
| 主要用户 | 服装电商运营、内容制作和广告投放人员 |

### 1.1 固定约束

以下范围在 v1.0 中固定，开发时不得自行扩大：

1. 一个商品只允许上传一张服装白底图。
2. 白底图必须是服装正面图，不支持背面、侧面和多图融合。
3. 一次工作流只处理一个商品的一张白底图。
4. 批量生产通过创建多个独立商品任务实现。
5. 图片、视频和语音生成调用在线厂商 API，本地不部署大模型。
6. 本地系统负责素材、队列、审核、重试、合成、成本和结果管理。
7. 模特穿着图和最终成片必须经过人工审核。
8. v1.0 不自动发布到 TikTok，只导出发布就绪文件。
9. v1.0 为单用户本地系统，只绑定本机地址。

### 1.2 单图限制

只有正面图时，系统不得生成或宣传无法确认的信息：

- 不生成背面展示和 360 度旋转。
- 不描述未提供的背面图案、口袋、开衩或结构。
- 不生成完整转身、复杂遮挡和大幅度舞蹈。
- 不依赖模型生成准确的商品文字、尺码、价格和 Logo。
- 镜头以正面、轻微侧身、正面细节和场景展示为主。

## 2. 项目目标与完成标准

用户在本地管理界面上传一张服装正面白底图，填写商品信息，选择模板后启动任务。系统自动完成图片预处理、模特穿着图生成、人工审核、三镜头生成、配音字幕、视频合成和最终质检，输出 TikTok 9:16 MP4 视频。

项目只有同时满足以下条件才算完成：

- 10 个验收 SKU 均能进入完整流程。
- 至少 9 个 SKU 无需人工修改数据库即可生成成片。
- 输出文件 100% 通过编码、分辨率、时长和音频检查。
- 服装主色、正面轮廓和主要设计均有人工审核记录。
- 已成功阶段在重试时不重复调用计费 API。
- 系统重启后，排队中和可恢复任务能够继续。
- 每个计费调用可查询供应商、模型、请求 ID 和成本。
- 全新 Windows 电脑能按照文档完成安装和首条视频生成。

## 3. 范围

### 3.1 包含范围

- 单张服装正面白底图上传和替换。
- 商品信息录入和 CSV 批量建任务。
- 图片校验、裁剪、色彩转换、抠图、缩略图和去重。
- 每轮生成两张模特穿着候选图。
- 人工选择、拒绝和重新生成候选图。
- 固定模板生成三个视频镜头。
- 单镜头失败重试。
- 英文配音、字幕、音乐和品牌覆盖层。
- FFmpeg 自动合成 9:16 视频。
- 队列、暂停、恢复、取消、日志和费用统计。
- 最终审核和本地下载。

### 3.2 不包含范围

- 多图输入、多视角融合和服装背面生成。
- 本地训练或微调模型。
- 自动发布到社交平台。
- 多用户、组织和权限系统。
- 实时协作和移动端 App。
- 无人工审核的自动商业发布。
- 自动编造商品价格、材质或功能卖点。

## 4. 用户流程

```text
创建商品
  -> 上传一张正面白底图
  -> 填写商品名称、类别和真实卖点
  -> 选择模特、场景、语言和视频模板
  -> 提交任务
  -> 校验并预处理图片
  -> 生成两张模特穿着图
  -> 人工选择一张
  -> 生成三个结构化分镜
  -> 分别生成三个视频镜头
  -> 生成配音和字幕
  -> FFmpeg 合成预览成片
  -> 人工审核成片
  -> 导出发布版、封面、字幕和项目清单
```

批量模式通过 CSV 创建多个独立商品。每一行仍是一个 SKU、一张白底图和一个独立工作流。

## 5. 输入与输出规范

### 5.1 白底图

| 项目 | 要求 |
|---|---|
| 数量 | 每个商品固定 1 张 |
| 内容 | 单件服装正面白底图，不含人物和其他商品 |
| 格式 | JPG、JPEG 或 PNG |
| 最大大小 | 15 MB |
| 最小尺寸 | 短边不低于 1024 px |
| 推荐尺寸 | 2048 x 2048 px 或更高 |
| 色彩空间 | sRGB；其他色彩空间由系统转换 |
| 主体占比 | 服装占画面面积 60%-90% |

不符合要求时必须返回明确错误，且不得创建计费任务。

### 5.2 商品字段

必填：SKU、商品名、服装类别、白底图、至少一个真实卖点、目标语言、视频模板。

选填：描述、材质、颜色名、价格、币种、Logo、CTA 和授权背景音乐。

系统只允许改写用户提供的卖点，不得自行增加防水、显瘦、保暖、环保或材质成分等事实性声明。

### 5.3 输出文件

| 输出 | 规范 |
|---|---|
| 发布视频 | MP4，H.264，AAC，1080 x 1920，30 fps，yuv420p |
| 默认时长 | 15-20 秒 |
| 音频 | AAC，48 kHz，双声道，峰值不超过 -1 dBTP |
| 封面 | JPG，1080 x 1920 |
| 字幕 | SRT 和烧录字幕版本 |
| 项目清单 | JSON，记录素材、提示词、模型、参数和成本 |

## 6. 详细业务流程

### 6.1 商品和图片

1. 创建商品并校验 SKU 唯一。
2. 上传一张白底图，保存原图并计算 SHA-256。
3. 再次上传时必须明确执行“替换”，不允许同时存在第二张商品输入图。
4. 相同 SKU 或相同文件哈希重复提交时提示确认。

### 6.2 图片预处理

1. 校验 MIME、文件头、大小和分辨率。
2. 根据 EXIF 修正方向并转换为 sRGB。
3. 检测主体，确认没有明显人物或多件商品。
4. 去除多余白边并按服装中心裁剪。
5. 生成透明 PNG、标准白底 PNG 和 512 px 缩略图。
6. 分别保存原图和处理图，不覆盖任何版本。

### 6.3 模特穿着图

系统将一张标准化服装图交给图片生成或编辑 API，每轮生成两张候选图。厂商通过配置选择，业务层只调用统一 `ImageProvider`。

固定约束：

- 9:16 竖屏，服装正面清晰可见。
- 模特动作幅度小，不遮挡服装主体。
- 不新增图案、Logo、纽扣、拉链和装饰。
- 不生成背面结构，不在图片中生成文案。
- 服装颜色、领口、袖口、下摆和主要图案以输入图为准。

每个商品最多自动生成两轮候选图。第三轮起必须显示预计费用并由用户确认。

### 6.4 图片审核

自动检查：文件可读、尺寸正确、单个人物、人体无明显缺失、服装未被大面积遮挡、没有明显文字块、主色差异未超过配置阈值。

人工检查：主色、正面版型、长度、领口、袖口、下摆、图案、配件和人物风格。

只有人工标记为 `APPROVED` 的候选图才能进入视频阶段。

### 6.5 三镜头模板

| 镜头 | 时长 | 目标 | 允许动作 |
|---|---:|---|---|
| S01 Hook | 5 秒 | 展示整体穿搭 | 正面入镜、轻微走动、镜头轻推 |
| S02 Detail | 5 秒 | 展示正面细节 | 中近景、轻触面料、轻微运镜 |
| S03 CTA | 5 秒 | 商品名、卖点和购买引导 | 正面定格或轻微摆动，文字后期叠加 |

禁止完整转身、背面展示、快速奔跑、大面积遮挡、复杂舞蹈和改变服装结构的动作。

每个镜头保存模板版本、时长、参考图、提示词、配音、字幕、模型参数、供应商任务 ID、尝试次数、状态和费用。

### 6.6 视频生成

每个镜头独立调用支持单图驱动的视频 API。供应商必须支持至少 5 秒视频、异步状态查询、结果下载、请求 ID 和商业使用。

本地电脑默认通过轮询查询任务，不依赖公网 Webhook。

重试规则：

- 网络错误、HTTP 429 和 5xx 自动重试，间隔 30、120、300 秒。
- 存在 `Retry-After` 时优先遵循供应商值。
- 参数错误、鉴权失败、政策拒绝不自动重试。
- 每个镜头最多自动尝试 3 次。
- 成功镜头不会因其他镜头失败而重新生成。

### 6.7 配音、字幕和音乐

1. 使用商品真实卖点生成英文配音文本。
2. 调用 TTS API 生成完整配音。
3. 按音频时长生成字幕时间轴。
4. 使用用户上传或本地授权音乐。
5. 自动压低音乐，避免遮盖配音。
6. 商品名、价格、Logo 和 CTA 通过后期渲染。

### 6.8 合成与审核

1. 使用 ffprobe 检查三个镜头。
2. 统一为 1080 x 1920、30 fps 和相同像素格式。
3. 按镜头编号拼接并混合配音、音乐。
4. 烧录字幕、Logo、商品信息和 CTA。
5. 输出预览版并等待人工审核。
6. 审核通过后输出发布版、封面、SRT 和 JSON 清单。

最终审核结果：

- `APPROVED`：输出发布版并完成任务。
- `REGENERATE_SHOT`：只重新生成指定镜头。
- `REJECTED`：结束任务，不生成发布版，保留记录。

## 7. 技术架构

### 7.1 固定技术栈

| 层级 | 技术 |
|---|---|
| 本地部署 | Docker Desktop + Docker Compose |
| 前端 | React + TypeScript + Vite |
| 后端 | Python 3.12 + FastAPI + Pydantic |
| ORM/迁移 | SQLAlchemy 2 + Alembic |
| 数据库 | PostgreSQL 16 |
| 队列 | Celery 5 + Redis 7 |
| 视频处理 | FFmpeg 7 |
| HTTP | HTTPX |
| 测试 | Pytest + Playwright |
| 本地入口 | Nginx，仅监听 127.0.0.1 |
| 文件存储 | Docker 挂载的本地目录 |

### 7.2 组件关系

```text
浏览器 http://127.0.0.1:17860
          |
        Nginx
       /     \
 React UI   FastAPI ---- PostgreSQL
                |
          Redis / Celery
                |
        Generation Worker
       /        |         \
 Image API   Video API   Voice API
                |
          FFmpeg Worker
                |
        本地 outputs 目录
```

### 7.3 Docker 服务与目录

服务：`web`、`api`、`worker`、`ffmpeg-worker`、`postgres`、`redis`。

持久化目录：

```text
data/postgres/
data/redis/
data/assets/original/
data/assets/processed/
data/assets/generated/
data/outputs/preview/
data/outputs/final/
data/backups/
data/logs/
```

## 8. 数据模型

### 8.1 products

`id UUID PK`、`sku varchar(100) UNIQUE`、`name`、`category`、`description`、`selling_points jsonb`、`color_name`、`material`、`price`、`currency`、`status`、`created_at`、`updated_at`。

### 8.2 assets

`id UUID PK`、`product_id FK`、`job_id FK NULL`、`type`、`path`、`sha256`、`mime_type`、`width`、`height`、`duration_ms`、`metadata jsonb`、`created_at`。

约束：每个商品最多一个 `GARMENT_ORIGINAL` 类型资产处于有效状态。

### 8.3 generation_jobs

`id UUID PK`、`product_id FK`、`batch_id FK NULL`、`workflow_version`、`status`、`current_stage`、`approved_image_asset_id`、`retry_count`、`estimated_cost`、`actual_cost`、`error_code`、`error_message`、`lease_until`、`created_at`、`updated_at`。

### 8.4 generation_batches

`id UUID PK`、`name`、`status`、`created_at`、`updated_at`。

批次状态为 `CREATED`、`RUNNING`、`PAUSED`、`CANCELLED` 或 `COMPLETED`；一个任务最多归属一个批次。

### 8.5 shots

`id UUID PK`、`job_id FK`、`shot_no 1..3`、`template_version`、`duration_ms`、`prompt`、`voice_text`、`status`、`provider`、`provider_job_id`、`output_asset_id`、`attempt_count`、`actual_cost`。

唯一约束：`(job_id, shot_no)`。

### 8.6 stage_executions

用于幂等和恢复：`id`、`job_id`、`stage`、`resource_key`、`attempt`、`idempotency_key UNIQUE`、`provider_request_id`、`status`、`started_at`、`finished_at`、`error_detail jsonb`。

### 8.7 reviews

`id`、`job_id`、`asset_id`、`review_type`、`decision`、`comment`、`created_at`。拒绝和重生成时 `comment` 必填。

### 8.8 provider_calls

`id`、`job_id`、`provider`、`operation`、`model`、`provider_request_id`、`request_summary jsonb`、`response_status`、`latency_ms`、`cost`、`created_at`。不得保存 API Key 和完整签名 URL。

### 8.9 provider_profiles

用于保存可选择的模型配置。API Key 不直接保存到数据库，数据库只保存密钥引用。

`id`、`capability`、`provider_code`、`display_name`、`protocol`、`mode`、`base_url`、`model_name`、`secret_ref`、`enabled`、`config_json`、`created_at`、`updated_at`。

约束：同一 `capability` 只能有一个启用 Profile；`capability` 取 `image`、`video`、`voice`；`mode` 取 `api` 或 `local`。远程 Profile 必须配置 API Key、Base URL 和 Model Name；本地语音 Profile 的 API Key 可以为空。

## 9. 状态机与幂等

### 9.1 任务状态

| 状态 | 中文显示 | 后续状态 |
|---|---|---|
| CREATED | 未开始 | PREPROCESSING、CANCELLED |
| PREPROCESSING | 图片处理中 | IMAGE_QUEUED、FAILED、CANCELLED |
| IMAGE_QUEUED | 图片排队中 | IMAGE_GENERATING、CANCELLED |
| IMAGE_GENERATING | 模特图生成中 | IMAGE_REVIEW、RETRY_WAIT、FAILED、CANCELLED |
| IMAGE_REVIEW | 待审核模特图 | STORYBOARD_READY、IMAGE_QUEUED、REJECTED、CANCELLED |
| STORYBOARD_READY | 分镜已生成 | VIDEO_QUEUED、FAILED、CANCELLED |
| VIDEO_QUEUED | 视频排队中 | VIDEO_GENERATING、CANCELLED |
| VIDEO_GENERATING | 视频生成中 | ASSEMBLING、RETRY_WAIT、FAILED、CANCELLED |
| ASSEMBLING | 成片合成中 | FINAL_REVIEW、RETRY_WAIT、FAILED、CANCELLED |
| FINAL_REVIEW | 待审核成片 | COMPLETED、VIDEO_QUEUED、REJECTED、CANCELLED |
| RETRY_WAIT | 等待重试 | 对应阶段、FAILED、CANCELLED |
| COMPLETED | 已完成 | 无 |
| REJECTED | 已拒绝 | 无 |
| FAILED | 失败 | 可恢复阶段、CANCELLED |
| CANCELLED | 已取消 | 无 |

镜头状态：`PENDING -> QUEUED -> GENERATING -> DOWNLOADING -> VALIDATING -> SUCCEEDED`；异常时进入 `RETRY_WAIT`，达到上限进入 `FAILED`。

### 9.2 幂等规则

1. 每个计费调用先创建唯一幂等键：`job_id:stage:resource_key:attempt`。
2. Worker 执行前检查相同阶段是否已有 `SUCCEEDED` 记录。
3. 供应商支持幂等头时传入内部幂等键。
4. 状态更新和任务派发使用数据库事务。
5. 下载完成后校验文件哈希，再标记阶段成功。
6. 重启时只恢复租约过期的运行任务。
7. 有供应商任务 ID 时先查状态，不直接创建新任务。
8. 取消后返回的供应商结果只记录，不进入后续流程。

## 10. 内部 API

接口前缀为 `/api/v1`。

### 10.1 商品

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/products` | 创建商品 |
| GET | `/products` | 查询商品 |
| GET | `/products/{id}` | 商品详情 |
| PATCH | `/products/{id}` | 修改商品 |
| POST | `/products/{id}/garment-image` | 上传或明确替换唯一白底图 |
| DELETE | `/products/{id}/garment-image` | 未创建任务前删除白底图 |
| POST | `/products/import` | CSV 批量创建 |

上传第二张且未声明替换时返回 HTTP 409。

### 10.2 任务

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/jobs` | 创建任务 |
| GET | `/jobs` | 查询任务 |
| GET | `/jobs/{id}` | 任务、镜头、成本和日志 |
| POST | `/jobs/{id}/start` | 启动 |
| POST | `/jobs/{id}/cancel` | 取消 |
| POST | `/jobs/{id}/retry` | 重试当前可恢复阶段 |
| POST | `/jobs/{id}/shots/{no}/retry` | 只重试指定镜头 |
| POST | `/jobs/{id}/image-review` | 模特图审核 |
| POST | `/jobs/{id}/final-review` | 成片审核 |
| GET | `/jobs/{id}/events` | 状态时间线 |

### 10.3 系统

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/settings/providers` | 查看配置，不返回密钥 |
| POST | `/settings/providers/test` | 测试连通性和权限 |
| GET | `/system/health` | 数据库、队列、FFmpeg 和磁盘状态 |
| GET | `/system/costs` | 费用汇总 |
| POST | `/system/cleanup` | 清理符合策略的临时文件 |

## 11. Provider 契约

```python
class ImageProvider(Protocol):
    async def create_worn_model(
        self, garment_image_path: str, prompt: str,
        aspect_ratio: str, idempotency_key: str
    ) -> ProviderTask: ...
    async def get_task(self, task_id: str) -> ProviderTask: ...
    async def download_result(self, task_id: str) -> bytes: ...

class VideoProvider(Protocol):
    async def create_video(
        self, reference_image_path: str, prompt: str,
        duration_seconds: int, aspect_ratio: str,
        idempotency_key: str
    ) -> ProviderTask: ...
    async def get_task(self, task_id: str) -> ProviderTask: ...
    async def download_result(self, task_id: str) -> bytes: ...

class VoiceProvider(Protocol):
    async def synthesize(
        self, text: str, voice: str,
        language: str, idempotency_key: str
    ) -> ProviderResult: ...
```

### 11.1 v1.0 Adapter 实现

| Adapter | 默认配置 | 说明 |
|---|---|---|
| `OpenAICompatibleImageProvider` | `IMAGE_PROVIDER=openai_compatible`、`IMAGE_MODEL_NAME=image2` | 使用 OpenAI 兼容图片请求格式；第三方兼容服务只需替换 Base URL、API Key 和 Model Name |
| `MiniMaxVideoProvider` | `VIDEO_PROVIDER=minimax`、`VIDEO_MODEL_NAME=M3` | v1.0 唯一视频实现；使用 MiniMax 原生 API 参数和任务查询方式 |
| `OpenSourceVoiceApiProvider` | `VOICE_MODE=api` | 调用远程开源语音模型 API |
| `OpenSourceVoiceLocalProvider` | `VOICE_MODE=local` | 调用本机或 Docker 内的开源语音模型 HTTP 服务 |

Provider 注册表根据 `capability` 和启用的 Profile 返回 Adapter。后续新增视频模型时，只需实现新的 `VideoProvider`、注册 Provider Code 和增加配置，不修改 `GenerationJob`、`Shot` 或状态机。

统一错误：

| 错误 | 自动重试 | 含义 |
|---|---|---|
| AUTH_FAILED | 否 | 密钥无效或无权限 |
| INVALID_INPUT | 否 | 输入或参数错误 |
| POLICY_REJECTED | 否 | 内容政策拒绝 |
| RATE_LIMITED | 是 | 限流 |
| PROVIDER_BUSY | 是 | 临时拥堵 |
| PROVIDER_TIMEOUT | 是 | 任务超时 |
| DOWNLOAD_FAILED | 是 | 下载失败 |
| INVALID_OUTPUT | 有条件 | 文件损坏或不合规范 |
| BUDGET_EXCEEDED | 否 | 超过预算 |

## 12. 提示词模板

图片模板：

```text
Create a realistic vertical fashion product image using the uploaded garment
as the only garment reference. Show one adult model wearing the exact garment.
Keep the visible front silhouette, color, neckline, sleeves, hem, fabric appearance,
prints, seams, buttons, zippers, and logo placement unchanged.
Do not redesign the garment, add details, invent a back view, or add text.
Keep the front clearly visible and avoid large occlusions.
Vertical 9:16, natural TikTok fashion UGC style.
```

视频模板：

```text
Use the reference image as the visual source of truth.
Keep the person's identity and the garment's visible front design unchanged.
Use subtle natural movement and smooth camera motion.
Do not turn the model around, reveal an invented back design, alter the garment,
add text, change colors, or cover the main product area.
Vertical 9:16 fashion product video.
```

模板必须有版本号。任务创建后锁定版本，后续修改不得影响已有任务。

## 13. 配置、安全和合规

### 13.1 Provider 选择规则

系统按能力分别选择 Provider，三类 Provider 互相独立：

| 能力 | v1.0 默认实现 | 协议/模式 | 后续扩展 |
|---|---|---|---|
| 图片生成 | OpenAI `image2` | OpenAI 兼容协议 | 其他 OpenAI 兼容图片服务 |
| 视频生成 | MiniMax M3 | MiniMax 原生 API Adapter | 其他视频模型 Adapter |
| 语音生成 | 开源语音模型 | 远程 API 或本地 HTTP 服务 | 其他开源或兼容 API |

图片 Provider 必须支持 OpenAI 兼容请求格式，因此可以通过更换 `BASE_URL` 和 `MODEL_NAME` 接入第三方兼容服务，不修改业务流程。

视频 Provider v1.0 只实现 MiniMax M3 Adapter，但业务层必须使用 Provider 注册表。后续新增模型时只增加 Adapter 和配置项，不修改任务状态机、数据库和前端流程。

语音 Provider 支持两种模式：

- `api`：调用远程开源语音模型服务。
- `local`：调用本机或 Docker 中运行的开源语音模型 HTTP 服务。

### 13.2 环境变量

```text
APP_BIND_HOST=127.0.0.1
APP_PORT=17860
DATABASE_URL=postgresql+psycopg://...
REDIS_URL=redis://redis:6379/0
ASSET_ROOT=/data/assets
OUTPUT_ROOT=/data/outputs

IMAGE_PROVIDER=openai_compatible
IMAGE_API_KEY=<secret>
IMAGE_BASE_URL=<openai_compatible_base_url>
IMAGE_MODEL_NAME=image2

VIDEO_PROVIDER=minimax
VIDEO_API_KEY=<secret>
VIDEO_BASE_URL=<minimax_base_url>
VIDEO_MODEL_NAME=M3

VOICE_PROVIDER=<open_source_voice_provider>
VOICE_MODE=api
VOICE_API_KEY=<secret_or_empty_for_local>
VOICE_BASE_URL=<voice_api_or_local_service_url>
VOICE_MODEL_NAME=<voice_model_name>

MAX_IMAGE_CONCURRENCY=2
MAX_VIDEO_CONCURRENCY=2
MAX_DAILY_COST_USD=50
TEMP_RETENTION_DAYS=7
FAILED_ASSET_RETENTION_DAYS=30
```

远程 Provider 的配置项固定为三项：`API_KEY`、`BASE_URL`、`MODEL_NAME`。本地语音模式下 `VOICE_API_KEY` 可以为空，但 `VOICE_BASE_URL` 必须指向本地服务地址，`VOICE_MODEL_NAME` 必须填写实际模型名称。

前端设置页以 Provider Profile 的形式管理这些配置。每个能力可以保存多个 Profile，但同一能力只能有一个 Profile 处于启用状态。保存 API Key 时写入本地密钥文件或操作系统凭据存储，数据库只保存脱敏标识和配置引用。

### 13.2 安全要求

- `.env` 不进入版本控制，API 不返回密钥明文。
- 日志不得记录授权头、完整密钥和签名 URL。
- 文件名由系统生成，所有路径限制在数据目录内。
- 上传文件必须校验文件头，不执行上传内容。
- Web 服务只监听 `127.0.0.1`。
- API 调用前提示商品素材会发送给第三方供应商。
- 人物、音乐、字体和 Logo 必须有商业授权。
- 商品事实只来自用户输入。
- 临时素材自动清理，最终成片由用户手动删除。

## 14. 前端页面

1. **仪表盘**：任务数量、状态、今日费用、供应商健康和磁盘空间。
2. **商品页**：SKU、商品信息、唯一白底图上传和替换。
3. **批量导入页**：CSV 逐行校验，每行只允许一个图片路径。
4. **模特图审核页**：原图和两张候选对比、放大、通过、拒绝、重生成和费用。
5. **任务详情页**：时间线、三个镜头、请求 ID、耗时、成本、错误和重试。
6. **最终审核页**：预览、通过、拒绝、指定镜头重生成和下载。
7. **设置页**：Provider 连通测试、预算、并发和存储设置。

## 15. 批量调度、成本和恢复

- 图片、视频和合成使用独立 Celery 队列。
- 每个 Provider 使用 Redis 信号量控制并发。
- 默认图片并发 2、视频并发 2。
- 429 后按 `Retry-After` 降速。
- 人工重试优先于新任务。
- 创建任务时显示预计成本。
- 达到每日预算后停止新的计费调用。
- 每次调用写入实际费用或费用估算。
- Worker 每 30 秒续租，超过 120 秒视为租约失效。
- 重启恢复时先查询已有供应商任务，不盲目重新创建。
- FFmpeg 使用临时文件，成功后原子移动到正式目录。
- 磁盘空间不足时停止新任务并显示告警。

## 16. 测试和验收

### 16.1 模型验证集

开发前准备 10 个真实 SKU，覆盖 T 恤、衬衫、连衣裙、外套、裤装或半身裙，以及纯色、条纹、印花、小型 Logo、深色和浅色款式。每个 SKU 记录 3-5 个必须保持的正面特征。

### 16.2 自动测试

- 单元测试：输入、状态、幂等、重试、成本和路径安全。
- Provider 契约测试：使用 Mock Server 覆盖成功、失败、超时和限流。
- 真实 Provider：各保留至少一个低成本集成测试。
- 端到端：上传、审核、三镜头、合成和导出。
- 故障：断网、429、500、超时、损坏文件、重复消息和重启。

### 16.3 量化标准

| 指标 | 通过条件 |
|---|---|
| 输入校验 | 合规文件 100% 可上传，不合规文件 100% 明确拒绝 |
| 技术成功率 | 10 个 SKU 中至少 9 个无需修改数据库即可完成 |
| 恢复 | 重启后排队和可恢复任务 100% 继续或明确失败 |
| 幂等 | 重复点击、队列消息和响应不产生重复计费调用 |
| 镜头隔离 | 单镜头重试不重新生成其他成功镜头 |
| 输出 | 发布视频 100% 通过 ffprobe 检查 |
| 商品审核 | 最终成片 100% 有人工一致性确认 |
| 成本 | 计费调用 100% 记录供应商、模型、请求 ID 和费用 |
| 安装 | 全新 Windows 电脑 60 分钟内完成部署 |

### 16.4 模型 Go/No-Go

- 每个 SKU 最多两轮、每轮两张候选图。
- 至少 8 个 SKU 获得一张业务认可的模特穿着图。
- 颜色、轮廓或主要图案严重错误的候选不得通过。
- 视频模型至少在 8 个 SKU 上产出一个无明显服装漂移的可用镜头。
- 不达标时不得进入批量开发；应更换供应商或接入专用虚拟试衣 Provider。

## 17. Windows 部署

### 17.1 环境

- Windows 10/11 64 位。
- 4 核 CPU，建议 8 核。
- 16 GB 内存，建议 32 GB。
- 至少 100 GB 可用磁盘。
- Docker Desktop、WSL2 和稳定网络。
- 图片、视频和语音 API Key。

本机不运行大模型，因此不强制要求独立 GPU。

### 17.2 安装

1. 安装 Docker Desktop 并启用 WSL2。
2. 解压项目到固定目录。
3. 从 `.env.example` 创建 `.env` 并填写图片、视频和语音 Provider 配置。
4. 运行配置检查，验证端口、磁盘、API Key、Base URL 和模型名称。
5. 启动 Docker Compose。
6. 执行 Alembic 数据库迁移。
7. 打开 `http://127.0.0.1:17860`。
8. 运行供应商连通测试。
9. 使用测试 SKU 完成一次端到端生成。

### 17.3 备份和升级

- 每日执行 PostgreSQL 逻辑备份。
- 每周备份 `assets`、`outputs` 和数据库备份。
- 升级前创建数据库和配置备份。
- 数据库只通过 Alembic 迁移。
- 升级失败时回滚应用镜像和数据库备份。

## 18. 项目任务状态

| 状态 | 含义 |
|---|---|
| 待确认 | 需要业务方、供应商或技术负责人决策 |
| 未开始 | 要求明确但尚未执行 |
| 进行中 | 已开始执行 |
| 待审核 | 交付物已提交，等待验收 |
| 阻塞 | 存在明确依赖，暂时无法继续 |
| 失败 | 未通过，需要重新规划 |
| 已取消 | 确认不再实施 |
| 已完成 | 交付物和验收标准均满足 |

## 19. 实施任务清单

任何任务进入 `已完成` 前，必须提供交付物和验收证据。

### 19.1 POC：供应商验证

| 编号 | 优先级 | 任务 | 完成条件 | 依赖 | 状态 |
|---|---|---|---|---|---|
| POC-001 | P0 | 准备 10 SKU 验证集 | 图片、真实卖点和特征清单齐全 | 无 | 已完成 |
| POC-002 | P0 | 确认图片 Provider | 锁定 OpenAI `image2`；支持 OpenAI 兼容协议的第三方 API；配置 API Key、Base URL、Model Name | 无 | 已完成 |
| POC-003 | P0 | 确认视频 Provider | v1.0 锁定 MiniMax M3；后续通过 Provider 注册表扩展其他模型 | 无 | 已完成 |
| POC-004 | P0 | 确认语音 Provider | v1.0 采用开源语音模型，支持远程 API 和本地 HTTP 服务，配置可选模型 | 无 | 已完成 |
| POC-005 | P0 | 验证图片模型 | 10 SKU 测试达到 Go 标准 | POC-001,POC-002 | 进行中 |
| POC-006 | P0 | 验证视频模型 | 10 SKU 镜头测试达到 Go 标准 | POC-003,POC-005 | 未开始 |
| POC-007 | P0 | 验证稳定性和耗时 | 单 SKU 成功率、P50/P95 时间、失败类型报告；成本只作记录，不作为选型阻塞条件 | POC-004,POC-006 | 未开始 |
| POC-008 | P0 | Go/No-Go 决策 | Go 后锁定首版 Provider 配置 | POC-007 | 未开始 |

#### 19.1 实施记录（2026-08-18）

- `POC-001` 已从“进行中”更新为“已完成”，交付物包括 `docs/poc/sku-validation-set.json`、10 张验证图片、生成脚本、校验脚本和测试；用户已确认临时卖点可用于当前 POC。
- `POC-001` 验收证据：`python scripts/validate_poc_dataset.py` 通过；`python -m pytest` 通过 12 项；manifest 包含 10 个唯一 SKU，每个 SKU 有卖点、3-5 个必须保持特征和对应图片引用。
- 业务边界：本批为 `mixed_fixture`，临时卖点已获用户确认并可用于当前 POC；正式业务验收前仍需用真实 SKU 事实复核商品名称、材质和卖点。
- 已接收 5 张用户提供的候选白底图：3 张已作为候选资源纳入 `POC-SKU-008` 至 `POC-SKU-010`，1 张保留为候补，1 张因含上下装两件商品不纳入主集；临时卖点根据图片可见内容生成，并标记为 `provisional_visual_inference`。图片接收记录、文件哈希和校验结果见 `docs/poc/incoming-image-review.md`。验证集因此调整为 `mixed_fixture`，但业务事实仍待确认。
- `POC-005` 已更新为“进行中”：开始建立 10 SKU 图片模型验证计划、提示词快照、两轮候选图限制、Go/No-Go 评分表和可重复运行脚本。
- `POC-005` 当前证据：`python scripts/run_image_model_poc.py` 已生成 10 SKU 验证计划，结果文件为 `docs/poc/image-model-validation.json`；报告显示 `image2`、每 SKU 两轮/每轮两张、Go 阈值 8 个 SKU。当前没有 `.env` 或 `IMAGE_API_KEY`，实际供应商调用数为 0，因此尚不能标记“已完成”。

### 19.2 ARCH/INF：架构和基础设施

| 编号 | 优先级 | 任务 | 完成条件 | 依赖 | 状态 |
|---|---|---|---|---|---|
| ARCH-001 | P0 | 初始化仓库 | 前端、后端、Worker、迁移和测试目录 | POC-008 | 待审核 |
| ARCH-002 | P0 | 数据库模型 | Alembic 初始迁移和数据字典 | ARCH-001 | 待审核 |
| ARCH-003 | P0 | 任务状态机 | 状态转换、非法转换测试和事件记录 | ARCH-002 | 待审核 |
| ARCH-004 | P0 | Provider 契约 | 三种 Adapter、Provider 注册表和统一错误码 | ARCH-001,POC-008 | 待审核 |
| ARCH-005 | P0 | 幂等和租约 | 唯一键、事务、租约及恢复测试 | ARCH-002,ARCH-003 | 待审核 |
| ARCH-006 | P1 | 模板版本规范 | 图片、视频和分镜模板版本化 | ARCH-001 | 待审核 |
| ARCH-007 | P0 | Provider Profile 配置 | API Key、Base URL、Model Name、模式、启用状态和能力选择 | ARCH-004 | 待审核 |
| INF-001 | P0 | Docker Compose | 六个服务在目标电脑启动 | ARCH-001 | 待审核 |
| INF-002 | P0 | PostgreSQL/Redis | 健康检查和持久卷 | INF-001 | 待审核 |
| INF-003 | P0 | 素材目录 | 安全路径和完整目录结构 | INF-001 | 待审核 |
| INF-004 | P0 | Celery 队列 | 图片、视频、合成独立队列 | INF-002 | 待审核 |
| INF-005 | P0 | Nginx 本地入口 | 只绑定 127.0.0.1:17860 | INF-001 | 待审核 |
| INF-006 | P1 | 日志和健康检查 | 可追踪、脱敏、显示磁盘和组件状态 | INF-002,INF-003 | 待审核 |
| INF-007 | P1 | 备份和恢复 | 脚本和一次恢复演练 | INF-002,INF-003 | 待审核 |

#### 19.2 实施记录（2026-08-18）

- 已交付前端、FastAPI 后端、Celery Worker、Alembic 初始迁移、测试目录、Compose 六服务、PostgreSQL/Redis 持久目录、Nginx 本地入口、Provider 契约/Profile、状态机、幂等租约、模板版本、脱敏日志、备份恢复脚本和数据字典。
- 验收证据：`python -m pytest` 通过 10 项；前端 `npm run build` 通过；Alembic 在 PostgreSQL 升级至 `0001_initial (head)`；六个 Compose 服务运行；`http://127.0.0.1:17860/healthz` 返回 200；系统健康接口四个组件均为 `ok`；通过入口完成商品创建、图片上传、任务启动并由 Worker 推进至 `IMAGE_QUEUED`；备份恢复到临时数据库包含 10 张业务表。
- `POC-008` 尚未完成，因此本节任务统一保留为 `待审核`，不提前标记 `已完成`。

### 19.3 BE：商品和工作流

| 编号 | 优先级 | 任务 | 完成条件 | 依赖 | 状态 |
|---|---|---|---|---|---|
| BE-001 | P0 | 商品 CRUD | API、校验和 SKU 唯一测试 | ARCH-002 | 已完成 |
| BE-002 | P0 | 单图上传 | 第二张返回 409；文件和路径校验通过 | BE-001,INF-003 | 已完成 |
| BE-003 | P0 | 图片预处理 | 色彩、裁剪、透明图、白底图和缩略图 | BE-002 | 已完成 |
| BE-004 | P0 | 任务创建 | 输入和预算不通过时不进入队列 | ARCH-003,BE-003 | 已完成 |
| BE-005 | P0 | 工作流编排 | 从预处理到最终审核的完整状态流 | ARCH-005,INF-004 | 已完成 |
| BE-006 | P0 | 重试和取消 | 错误分类、单镜头重试和取消正确 | BE-005 | 已完成 |
| BE-007 | P1 | 事件时间线 | 所有状态变化可审计 | BE-005 | 已完成 |
| BE-008 | P1 | CSV 批量导入 | 每行一个 SKU 和图片，逐行错误报告 | BE-001,BE-002 | 已完成 |
| BE-009 | P1 | 批次管理 | 创建、暂停、恢复、取消和汇总 | BE-005,BE-008 | 已完成 |
| BE-010 | P1 | 清理策略 | 临时、失败和最终素材按规则处理 | BE-005,INF-003 | 已完成 |

#### 19.3 实施记录（2026-08-18）

- `BE-005` 已从“进行中”更新为“已完成”。交付物包括 `backend/app/workflow.py` 的本地编排服务、分阶段 Worker 任务路由、`current_stage` 与 `job_events.stage` 同步，以及图片审核通过后幂等创建的三镜头分镜。
- `BE-005` 验收证据：`python -m pytest` 通过 33 项；`python -m compileall -q backend worker tests` 通过。`tests/test_workflow.py` 覆盖预处理、图片排队/生成/审核、分镜、视频排队/生成、三镜头完成检查、合成、最终审核和非法提前合成。
- 实施边界：本任务只实现本地状态编排和队列路由，未调用或模拟任何图片、视频或语音供应商 API；Provider 调用、轮询、下载与费用归属继续由后续 AI/VID 任务实现。
- `BE-006` 已从“进行中”更新为“已完成”。交付物包括错误码分类、`RETRY_WAIT`/`FAILED` 恢复、任务重试接口、单镜头重试接口和覆盖生成/合成阶段的取消处理；取消后未完成镜头进入 `CANCELLED`，后续 Worker 不得继续推进任务。
- `BE-006` 验收证据：`python -m pytest` 通过 38 项；覆盖可重试与不可重试错误、任务恢复、单镜头重试、生成中取消、取消后禁止重试，以及对应 HTTP 路由。
- `BE-007` 已从“进行中”更新为“已完成”。交付物包括任务创建初始事件、阶段化状态事件和稳定排序的事件时间线接口。
- `BE-007` 验收证据：`python -m pytest` 通过 39 项；覆盖创建事件、状态阶段、时间线查询和完整工作流事件顺序。
- `BE-008` 已从“进行中”更新为“已完成”。交付物包括 UTF-8 CSV 解析、逐行商品与白底图导入、路径安全校验、部分成功结果和容器 `CSV_IMPORT_ROOT` 配置。
- `BE-008` 验收证据：`python -m pytest` 通过 41 项；覆盖有效/无效混合行、缺少列、图片格式、重复 SKU、路径越界和逐行错误报告。
- `BE-009` 已从“进行中”更新为“已完成”。交付物包括批次模型和 `0002_batch_management` 迁移、批次创建/启动/暂停/恢复/取消接口、任务归属约束和状态/费用汇总；暂停批次阻止新的阶段派发，取消只停止未完成任务。
- `BE-009` 验收证据：`python -m pytest` 通过 43 项；`$env:DATABASE_URL='sqlite://'; alembic upgrade head` 在内存 SQLite 上升级成功，并覆盖批次生命周期、重复任务归属、汇总和暂停保护。
- `BE-010` 已从“进行中”更新为“已完成”。交付物包括安全白名单清理服务、默认 dry-run 的清理接口、CLI 清理脚本和清理策略文档；原图与最终输出目录始终不在删除范围内，数据库仍引用的临时资产会被保护。
- `BE-010` 验收证据：`python -m pytest` 通过 44 项；`python scripts/cleanup.py --dry-run --data-root data` 执行成功，报告当前无待清理文件。

### 19.4 AI：图片和分镜

| 编号 | 优先级 | 任务 | 完成条件 | 依赖 | 状态 |
|---|---|---|---|---|---|
| AI-001 | P0 | OpenAI 兼容 ImageProvider Adapter | image2 创建、轮询、下载、错误和成本；支持第三方兼容 Base URL | ARCH-004,POC-002 | 未开始 |
| AI-002 | P0 | 图片模板 | 单图约束、变量和版本号 | ARCH-006 | 未开始 |
| AI-003 | P0 | 两张候选图 | 每轮两张且完整追踪 | AI-001,AI-002,BE-005 | 未开始 |
| AI-004 | P0 | 图片自动检查 | 文件、尺寸、人物、遮挡、文字和颜色 | AI-003 | 未开始 |
| AI-005 | P0 | 图片人工审核 | 通过、拒绝、备注和重生成 | AI-004 | 未开始 |
| AI-006 | P0 | 三镜头分镜 | 只使用真实卖点并输出结构化 Shot | AI-005,ARCH-006 | 未开始 |
| AI-007 | P1 | 轮次费用确认 | 第三轮前必须确认 | AI-003 | 未开始 |

### 19.5 VID：视频、语音和合成

| 编号 | 优先级 | 任务 | 完成条件 | 依赖 | 状态 |
|---|---|---|---|---|---|
| VID-001 | P0 | MiniMax M3 VideoProvider Adapter | MiniMax M3 创建、轮询、下载、错误和成本 | ARCH-004,POC-003 | 未开始 |
| VID-002 | P0 | 三镜头生成 | 独立状态、重试和输出 | AI-006,VID-001,BE-005 | 未开始 |
| VID-003 | P0 | 镜头质检 | ffprobe、时长、比例、黑帧和损坏检查 | VID-002 | 未开始 |
| VID-004 | P0 | 开源 VoiceProvider Adapter | 支持远程 API 和本地 HTTP 两种模式、TTS、下载、错误和成本 | ARCH-004,POC-004 | 未开始 |
| VID-005 | P0 | 配音和字幕 | 音频、SRT 和镜头时间轴 | VID-004,AI-006 | 未开始 |
| VID-006 | P0 | FFmpeg 合成 | 拼接、混音、字幕、Logo 和 CTA | VID-003,VID-005 | 未开始 |
| VID-007 | P0 | 成片导出 | 预览、发布版、封面、SRT 和 JSON | VID-006 | 未开始 |
| VID-008 | P0 | 最终审核 | 通过、拒绝和指定镜头重生成 | VID-007,BE-006 | 未开始 |

### 19.6 FE：管理界面

| 编号 | 优先级 | 任务 | 完成条件 | 依赖 | 状态 |
|---|---|---|---|---|---|
| FE-001 | P0 | 应用框架和仪表盘 | 导航、状态、费用和健康信息 | INF-005,BE-007 | 已完成 |
| FE-002 | P0 | 商品和单图上传 | 输入校验和第二张图片限制可见 | BE-001,BE-002 | 已完成 |
| FE-003 | P0 | 模特图审核页 | 原图对比、选择、拒绝和重生成 | AI-005 | 未开始 |
| FE-004 | P0 | 任务详情页 | 时间线、镜头、错误、成本和重试 | BE-006,BE-007,VID-002 | 未开始 |
| FE-005 | P0 | 最终审核页 | 播放、审核、镜头重生成和下载 | VID-008 | 未开始 |
| FE-006 | P1 | CSV 导入页 | 逐行校验和批量提交 | BE-008 | 已完成 |
| FE-007 | P1 | 批次页 | 暂停、恢复、取消和进度 | BE-009 | 已完成 |
| FE-008 | P1 | 设置页 | Provider Profile、API Key、Base URL、Model Name、测试、预算、并发和存储 | INF-006,ARCH-007 | 未开始 |

### 19.7 OPS/QA：运行与验收

| 编号 | 优先级 | 任务 | 完成条件 | 依赖 | 状态 |
|---|---|---|---|---|---|
| OPS-001 | P0 | 并发和限流 | 独立并发、429 降速和 Retry-After | INF-004,AI-001,VID-001 | 未开始 |
| OPS-002 | P0 | 成本和预算 | 单调用、商品、每日费用及预算熔断 | AI-001,VID-001,VID-004 | 未开始 |
| OPS-003 | P0 | 重启恢复 | 租约、任务查询和幂等恢复 | ARCH-005,BE-005 | 未开始 |
| OPS-004 | P1 | 磁盘保护 | 低空间告警和停止新任务 | INF-006 | 未开始 |
| OPS-005 | P1 | 安全检查 | 无密钥泄漏和任意路径访问 | INF-006,BE-002 | 未开始 |
| OPS-006 | P1 | 运维手册 | 部署、备份、恢复和故障处理可执行 | INF-007,OPS-003 | 未开始 |
| QA-001 | P0 | 后端单元测试 | 覆盖输入、状态、幂等、重试和成本 | BE-006,AI-006,VID-008 | 未开始 |
| QA-002 | P0 | Provider 契约测试 | Mock 覆盖成功、失败、超时和限流 | AI-001,VID-001,VID-004 | 未开始 |
| QA-003 | P0 | 单 SKU 端到端 | 上传到发布版全部通过 | FE-005,OPS-003 | 未开始 |
| QA-004 | P0 | 故障恢复测试 | 断网、重启、重复消息和损坏文件通过 | OPS-003,QA-002 | 未开始 |
| QA-005 | P0 | 10 SKU 验收 | 达到第 16 节全部标准 | QA-003,QA-004 | 未开始 |
| QA-006 | P1 | 50 SKU 压力测试 | 无任务丢失，形成成本和耗时报告 | FE-007,OPS-001,OPS-002 | 未开始 |
| QA-007 | P0 | Windows 安装测试 | 60 分钟内安装并生成测试视频 | OPS-006,QA-005 | 未开始 |
| QA-008 | P0 | 业务验收 | 负责人签署上线清单 | QA-005,QA-007 | 未开始 |

#### 19.7 实施记录（2026-08-18）

- `FE-001`、`FE-002`、`FE-006`、`FE-007` 已完成。本轮交付 `frontend/src/App.tsx` 和 `frontend/src/styles.css` 的本地管理工作台：仪表盘指标与健康状态、商品创建和单图上传、CSV 导入结果、任务创建/启动、批次创建及启动/暂停/恢复/取消；新增 `GET /api/v1/batches` 支持批次列表刷新恢复，并补充批次列表接口测试。全程只调用本地内部接口，不调用图片、视频或语音供应商 API。
- 验收证据：`npm run build` 通过；`python -m pytest` 通过 45 项；`python -m compileall -q backend worker tests` 通过；浏览器验收通过默认桌面视图和 `390x844` 窄屏视图，导航、空态、表单、错误提示和批次视图均可加载，窄屏导航按钮具备可访问名称。

## 20. 里程碑

### M0：模型可行性

包含 POC-001 至 POC-008。图片和视频达到第 16.4 节 Go 标准，Provider、模型名称、Base URL 和 API Key 配置确认后退出。供应商价格不作为 M0 的阻塞条件；素材和发布授权仍按第 13 节在上线前检查。未通过时不得进入完整开发。

### M1：单商品 MVP

包含 ARCH-001 至 ARCH-007、INF-001 至 INF-005、BE-001 至 BE-007、AI-001 至 AI-006、VID-001 至 VID-008、FE-001 至 FE-005、OPS-001 至 OPS-003、QA-001 至 QA-004。

退出条件：一个商品可从一张白底图生成发布版；两次人工审核、单镜头重试、成本记录和重启恢复可用。

### M2：批量生产

包含 BE-008 至 BE-010、FE-006 至 FE-008、INF-006 至 INF-007、OPS-004 至 OPS-006、QA-005 至 QA-006。

退出条件：CSV 创建多个独立任务；10 SKU 验收和 50 SKU 压力测试通过；无任务丢失和重复计费调用。

### M3：稳定交付

包含 QA-007 至 QA-008。退出条件：全新 Windows 电脑部署通过，业务负责人确认上线。

## 21. 风险

| 风险 | 等级 | 应对 |
|---|---|---|
| 单图无法保持复杂服装细节 | 高 | M0 强制验证；限制动作；必要时更换或新增专用虚拟试衣 Provider |
| 视频服装漂移 | 高 | 只用审核图；小动作；镜头独立重试 |
| 限流和长队列 | 高 | 独立队列、轮询、Retry-After 和并发控制 |
| 重试重复费用 | 高 | stage_executions、幂等键和供应商状态查询 |
| 本机休眠或断电 | 高 | 持久状态、租约、重启恢复和常开设备 |
| 成本失控 | 高 | 预计成本、每日上限、第三轮确认和熔断 |
| 错误文字或虚假卖点 | 中 | 文字后期渲染，事实只来自用户输入 |
| API Key 泄漏 | 高 | 本地绑定、脱敏、`.env` 隔离 |
| 磁盘耗尽 | 中 | 空间检查、自动清理和停止新任务 |
| 授权不清 | 高 | 授权素材库和发布前人工确认 |

## 22. 上线清单

- [ ] POC-008 为 Go。
- [ ] QA-005 的 10 SKU 验收通过。
- [ ] QA-007 的全新 Windows 安装测试通过。
- [ ] 三类供应商商业授权已留档。
- [ ] `.env` 未入库，日志不存在密钥。
- [ ] 每日成本上限已设置。
- [ ] 备份和恢复完成实际演练。
- [ ] 临时文件清理已启用。
- [ ] 最终视频均有人工审核记录。
- [ ] 业务负责人完成 QA-008 签署。

## 23. 开始前材料

1. 10 个真实服装 SKU 的正面白底图。
2. 每个 SKU 的商品名称、类别、真实卖点和必须保持特征。
3. 图片模型 API Key、Base URL、Model Name 和调用文档；默认 `image2`。
4. 视频模型 API Key、Base URL、Model Name 和调用文档；默认 MiniMax M3。
5. 语音模型的 Provider 类型、API Key、Base URL、Model Name 和英文音色；本地模式可不填 API Key。
6. 品牌 Logo、字体和商业授权音乐。
7. 满足第 17.1 节要求的 Windows 电脑。

材料准备完成后从 `POC-001` 开始。任何 P0 任务阻塞时，不得绕过该任务进入批量生产。
