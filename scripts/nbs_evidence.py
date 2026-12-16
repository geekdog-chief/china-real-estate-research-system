"""NBS 转录记录的原始证据台账：sha256、转录状态、独立复核状态。

只读取、只报告，不修改任何数据文件；复核状态缺失时按
"not_independently_reviewed" 如实报告，不得默认已复核。
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    files = sorted((ROOT / "data/auxiliary").glob("nbs-*.json"))
    if not files:
        print("未发现 NBS 转录记录。")
        return
    for path in files:
        raw = path.read_bytes()
        payload = json.loads(raw.decode("utf-8-sig"))
        review = payload.get("review", {})
        print(f"{path.name}")
        print(f"  sha256={hashlib.sha256(raw).hexdigest()}")
        print(f"  transcription={payload['source'].get('transcription')}")
        print(f"  review={review.get('status', 'not_independently_reviewed')}")
    print("提示：status 为 not_independently_reviewed 的记录不得标注为已复核。")


if __name__ == "__main__":
    main()
