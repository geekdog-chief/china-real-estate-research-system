# 前端本地测试指南（2026-12-17）

前端数据层已切换到标准化层（data/standardized/nbs-price-index.json）。
本地打开步骤（每次更新数据后重跑第 2 步）：

1. 应用 dev8 标准化脚本：解压后 `python scripts/standardize_nbs.py`
2. 起本地服务（必须 HTTP，file:// 会被浏览器拦 fetch）：
   `python -m http.server 8000`
3. 打开 `http://localhost:8000/site/`
4. 逻辑回归（无需浏览器）：`node tests/test_frontend_logic.mjs`

数据政策调整（用户 2026-12-17）：不再依赖政府 API 密钥通道；
scripts/import_shenzhen_volume.py / import_wenzhou_area.py 保留存档，
不作为主线。新数据走公开网页/公众号 + 大模型搜索，按观测 Schema 入库。
