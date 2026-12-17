"""成都行政区事实库真实数据测试（1A 任务）。

数据源：民政部2022县以上区划代码 + 成都市政府区划人口页（2026-02）。
宪法 2.2：第一阶段仅覆盖市辖区，县级市与县不录入。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from admin_area_reference import load_dataset

EXPECTED_DISTRICTS = {
    "510104": "锦江区", "510105": "青羊区", "510106": "金牛区",
    "510107": "武侯区", "510108": "成华区", "510112": "龙泉驿区",
    "510113": "青白江区", "510114": "新都区", "510115": "温江区",
    "510116": "双流区", "510117": "郫都区", "510118": "新津区",
}
DATASET = ROOT / "data/reference/administrative-areas-chengdu.json"


class ChengduAdministrativeDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = load_dataset(DATASET)  # 业务校验层必须通过

    def test_exactly_twelve_districts_at_county_level(self):
        districts = [a for a in self.dataset["areas"]
                     if a["level"] == "county" and a["kind"] == "statutory_area"]
        self.assertEqual(12, len(districts))
        self.assertEqual(set(EXPECTED_DISTRICTS),
                         {a["administrative_codes"][0]["code"] for a in districts})
        for area in districts:
            self.assertEqual(EXPECTED_DISTRICTS[area["administrative_codes"][0]["code"]],
                             area["names"][0]["name"])

    def test_no_county_level_city_or_excluded_units(self):
        names = [a["names"][0]["name"] for a in self.dataset["areas"]]
        for excluded in ("都江堰市", "彭州市", "邛崃市", "崇州市", "简阳市",
                         "金堂县", "大邑县", "蒲江县"):
            self.assertNotIn(excluded, names)  # 县级市/县按宪法 2.2 不录入
        self.assertNotIn("成都高新区", names)  # 功能区不进法定主表（ADR-0002）

    def test_parent_chain_complete_and_acyclic(self):
        """完整父级链校验：省级无父级；成都→四川；12区→成都；
        无断裂引用；无循环引用（逐区域沿父链走到根）。"""
        by_id = {a["area_id"]: a for a in self.dataset["areas"]}
        province = next(a for a in self.dataset["areas"] if a["level"] == "province")
        self.assertIsNone(province["parents"][0]["parent_area_id"])  # 省级节点无父级
        city = by_id["AREA-510100"]
        self.assertEqual("AREA-510000", city["parents"][0]["parent_area_id"])  # 成都父级=四川
        districts = [a for a in self.dataset["areas"] if a["level"] == "county"]
        self.assertEqual(12, len(districts))
        for district in districts:
            self.assertEqual("AREA-510100",
                             district["parents"][0]["parent_area_id"])  # 12区父级=成都
        for area in self.dataset["areas"]:  # 无断裂引用 + 无循环
            seen = {area["area_id"]}
            parent = area["parents"][0]["parent_area_id"]
            while parent is not None:
                self.assertIn(parent, by_id)  # 断裂引用
                self.assertNotIn(parent, seen)  # 循环引用
                seen.add(parent)
                parent = by_id[parent]["parents"][0]["parent_area_id"]
            self.assertIn(province["area_id"], seen)  # 所有链终止于省级根

    def test_codes_are_strings_with_official_values(self):
        for area in self.dataset["areas"]:
            code = area["administrative_codes"][0]["code"]
            self.assertIsInstance(code, str)
            self.assertTrue(code.isdigit())
            self.assertTrue(code.startswith("51"))

    def test_sources_official_and_dated(self):
        self.assertGreaterEqual(len(self.dataset["sources"]), 2)
        for source in self.dataset["sources"]:
            self.assertTrue(source["url"].startswith("https://"))
            self.assertTrue(source["retrieved_on"])

    def test_xinjin_transition_noted(self):
        xinjin = next(a for a in self.dataset["areas"]
                      if a["area_id"] == "AREA-510118")
        self.assertIn("撤县设区", xinjin.get("notes", ""))


if __name__ == "__main__":
    unittest.main()
