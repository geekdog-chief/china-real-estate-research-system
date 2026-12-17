# NBS 指数 → 观测记录字段映射（observation schema v1.0）

## 通用规则
- 70 城指数为**官方调查指数**（宪法 D 章辅助序列）：trust_tier=A，
  coverage_type=SAMPLE（调查样本，非全量）。
- value_raw / value_std 为该期指数值（数值），unit="index previous_period=100"
  （环比口径）或对应同比口径，indicator 须注明口径。
- 基期轮换期记录必须在 notes 保留断点说明（2025 基期 vs 2026 基期不混算）。

## legacy v1 格式（2025-12 至 2026-10）
| observation 字段 | NBS legacy 来源 |
|---|---|
| city | observations[].city |
| district | null（指数仅城市级） |
| stat_period | 数据集级 reference_month |
| published_at | 数据集级 published_on |
| collected_at | 台账 transcription.at（未知则经台账登记，不得填造） |
| source.url/evidence | source.url / source.table |

## current v2 格式（2026-11 起）
| observation 字段 | NBS current 来源 |
|---|---|
| stat_period | observations[].reference_month |
| published_at | observations[].published_on |
| 其余 | 同上 |

## 法拍宏观记录（ADR-0003）
- trust_tier=C（待验证第三方来源）；deal_rate 对象存 value_raw，
  numerator/denominator/statistical_object/quote 存 notes 或 review_log，
  禁止存自动计算的当月成交÷挂拍比值。
