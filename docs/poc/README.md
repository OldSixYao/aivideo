# POC-001 SKU 验证集

`sku-validation-set.json` 是供应商 POC 的唯一数据清单，包含 10 个 SKU、商品事实、真实卖点字段和每个商品需要保持的正面特征。图片为 RGB PNG，短边不低于 1024 px，白底、单件服装、无人物和无其他商品。

当前提交的验证集是 `mixed_fixture`：7 条为合成夹具，3 条使用用户提供的候选白底图。候选图的卖点是基于图片的临时推断，已获用户批准用于当前 POC；正式业务验收前仍需由业务方确认。另有 1 张蓝色上衣候补图和 1 张被拒绝的整套图记录在 manifest 的 `candidate_assets` 中。

## 生成和校验

```powershell
python scripts/generate_poc_validation_images.py
python scripts/validate_poc_dataset.py
python -m pytest tests/test_poc_dataset.py
```

收到真实素材后，按 manifest 中的 `sku` 替换对应图片和商品事实；不要修改 SKU 作为图片模型横向对比的主键。生成脚本只会更新带 `render_style` 的合成夹具，不会覆盖用户提供的图片。替换后必须重新运行校验，并由业务方确认卖点和 `must_keep_features`。
