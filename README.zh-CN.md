# sheetguard

**导入、渲染或发布之前，用一份小小的 JSON 规则校验 CSV 数据——必填、类型、
范围、枚举、正则、重复值，报错带行号，拿到就能改。**

**Validate CSV data against a small JSON rules file before you import it,
render it, or ship it — required fields, types, ranges, enums, patterns, and
duplicates, with row numbers you can act on.**

[English](README.md) · [中文](#快速开始)

客户给的表、别的系统导出的表、手工改过的表，迟早会出现价格写成
`not-a-price`、名字重复、状态值没人约定过这类问题。sheetguard 是数据进入
数据库导入、批量渲染或客户页面之前的一道小关卡：一份 JSON 描述每列应该
长什么样，检查器把每一处违规按数据行号（从 1 开始）、列名、规则和出错的
值报出来。

- 零依赖，Python 3.9+，只用标准库，完全离线
- 规则是纯 JSON，可以在 PR 里 review，不用写代码
- 有错误时退出码为 `1`，可以直接放进 CI 或导入前脚本
- `--json` 输出机器可读报告；`--strict` 时警告（比如没写规则的列）也判失败

## 快速开始

```bash
pip install sheetguard        # 发布到 PyPI 后
# 或从源码：
git clone https://github.com/Jacksonx01/sheetguard.git
cd sheetguard && pip install -e .
```

```bash
sheetguard check examples/stations.csv --rules examples/rules.json
# 4 rows checked, 0 errors, 0 warnings
# OK

sheetguard check examples/stations-bad.csv --rules examples/rules.json
# row 2 [name] error (unique): duplicate value "Anxin Central" (first seen on row 1)
# row 2 [price_92] error (type): expected a number, got "not-a-price"
# 3 rows checked, 2 errors, 0 warnings   （退出码 1）
```

还没有规则文件？先按表头生成一份起步版，再逐步收紧：

```bash
sheetguard init data.csv > rules.json
```

## 规则格式

```json
{
  "required_columns": ["name", "city", "price_92", "status"],
  "columns": {
    "name":     {"required": true, "max_length": 40, "unique": true},
    "city":     {"required": true, "max_length": 30},
    "price_92": {"required": true, "type": "number", "min": 0, "max": 20},
    "status":   {"required": true, "enum": ["on", "off"]},
    "code":     {"pattern": "^[A-Z]{2}-[0-9]+$"},
    "opened":   {"type": "date"}
  }
}
```

| 规则 | 含义 |
|---|---|
| `required` | 值不能为空（且该列必须存在） |
| `type` | `string`（默认）、`number`、`integer`、`date`（ISO `YYYY-MM-DD`） |
| `min` / `max` | 数字列的上下界 |
| `min_length` / `max_length` | 文本长度上下界 |
| `enum` | 值必须是列出的选项之一 |
| `pattern` | 值必须匹配正则表达式 |
| `unique` | 该列不允许重复值 |
| `required_columns`（顶层） | 表头里必须有这些列 |

CSV 里有、规则里没写的列会报 `unknown_column` 警告；加 `--strict` 时警告
也判失败——列被改名或新增时，能在出事前先发现。

## 作为库使用

```python
from sheetguard import load_rules, parse_csv, validate_rows

headers, rows = parse_csv(open("data.csv", encoding="utf-8-sig").read())
rules = load_rules(open("rules.json", encoding="utf-8").read())
report = validate_rows(headers, rows, rules)
for issue in report.errors:
    print(issue.row, issue.column, issue.rule, issue.message)
```

## 边界，说清楚

sheetguard 查的是形状，不是真伪：价格写 `7.98` 能通过，哪怕真实价格昨天
已经变了。它只读 CSV（`.xlsx` 请先导出为 CSV），日期必须是 ISO 格式，
规则是逐列的——「结束日期晚于开始日期」这类跨列校验暂不支持。

## 贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。附一对能复现错误判定的小 CSV +
规则文件，是最有用的 bug 报告。

## 许可证

MIT，见 [LICENSE](LICENSE)。
