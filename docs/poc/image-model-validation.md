# POC-005 图片模型验证

当前验证对象是 OpenAI 兼容协议的 `image2`。验证计划由 `scripts/run_image_model_poc.py` 生成，输入固定为 POC-001 的 10 个 SKU，提示词只引用 manifest 中的卖点和必须保持特征。

## 规则

- 每个 SKU 最多 2 轮。
- 每轮生成 2 张候选图。
- 颜色、轮廓或主要图案严重错误的候选不得通过。
- 每个 SKU 需要人工记录颜色、轮廓、主要图案、正面可见性和遮挡结果。
- 至少 8 个 SKU 获得一张业务认可的候选图，才能达到 Go 标准。

## 当前状态

验证计划已生成，但当前环境没有 `.env` 和图片 Provider API Key，本轮没有产生真实供应商调用、费用或候选图。因此 `POC-005` 继续保持“进行中”，不能据此宣布图片模型 Go。

```powershell
python scripts/run_image_model_poc.py
python -m pytest tests/test_image_model_poc.py
```

结果文件：`image-model-validation.json`。配置好 `IMAGE_API_KEY`、`IMAGE_BASE_URL` 和 `IMAGE_MODEL_NAME` 后，真实调用和人工审核结果必须回填该文件，并保留每个请求 ID、耗时、费用和候选图路径。
