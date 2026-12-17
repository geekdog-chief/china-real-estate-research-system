# 使用指南（给项目的主人，不是给开发者）

这个系统是"数据进仓库 → 程序检查 → 网页展示"的循环。你日常只需要四件事。

## 一、看网页（每天/随时）

双击 `launch-frontend.bat`。黑窗口是服务器别关，浏览器自动打开。
看完关掉黑窗口就行。页面打不开见文末排障。

## 二、收新数据后更新（每次新数据入库后跑一次）

黑窗口里已经自动跑：数据转换 → 检查 → 开网页。
所以你什么都不用做，看就行。

## 三、批准数据（新数据进来后，抽查过再点"通过"）

数据文件里每条都有 `"review_status": "pending"`（待审核）。
**必须一条一条核对、一条一条批准，禁止批量替换**——批量替换等于没核。
正确做法：
- 用 VS Code 打开那个 JSON 文件
- 逐条看 evidence 字段（原文证据）与数值是否对得上
- 确认一条，把这一条改成 approved，并在 review_log 里加你的名字和日期
- 没把握的保持 pending
不改也能看网页，只是系统记着"这条没人确认过"。

## 四、存档（成果保存到 GitHub）

```powershell
python scripts/check_all.py     # 全绿才推
git add -A
git commit -m "说明这一批做了什么"
git push
```

## 仓库里一堆文件夹都是啥

| 文件夹 | 是什么 | 你要动吗 |
|--------|--------|----------|
| data/auxiliary/ | 最原始的转录数据（统计局指数） | 不，只看不改 |
| data/standardized/ | 整理好等批准的数据 | 批准时改 pending |
| data/summary/ | 给网页看的汇总 | 不，程序生成 |
| scripts/ | 干活的程序 | 不，除非 Kimi 说 |
| tests/ | 检查程序 | 不 |
| site/ | 网页 | 不 |
| docs/ | 各种调查笔记 | 偶尔翻翻 |

## 排障（按出现频率排序）

1. **双击 bat 闪退** → 右键文件夹空白处+Shift → 终端里输 `cmd /k launch-frontend.bat`
2. **网页转圈/空** → 八成是 8000 端口被旧程序占着：
   `Get-NetTCPConnection -LocalPort 8000 -State Listen | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }` 然后重开
3. **页面显示"标准化数据无法读取"** → 数据文件没生成，在仓库目录跑 `python scripts/standardize_nbs.py`
4. **测试红了** → 把红的字原样发给 Kimi，别自己改测试

## 一个原则

任何东西看不懂、不确定能不能改——**先问，别动**。这个系统的每条数据都有出处，
改错了很难发现。
