# Review Reply Assistant（评论回复助手）

给电商与本地商家用的评论运营工具：把每天几十上百条平台评论自动分类（情感 + 主题），
按商家信息生成可直接改的回复草稿，差评和高风险评论自动预警升级，回复发出前做质量检查，
最后产出可复盘的批量报表。零依赖，Python 3.11+，纯标准库，离线可跑。

## 使用场景

- **餐饮 / 本地商家**：大众点评、美团、饿了么评论逐条回复耗时，差评（食品安全、退款）
  必须第一时间处理。本工具先把评论分好类、草稿写好、预警清单排好，店员只需确认后发送。
- **电商卖家**：淘宝、京东、拼多多评价批量处理。物流慢、质量破损、价格争议各有对应话术，
  补偿政策与联系方式自动注入，不再复制粘贴改错店名。
- **代运营 / AI 客服服务商**：把本库作为回复流水线的规则层：分类、草稿、质检、报表全部
  结构化输出，可接自己的工单系统或大模型润色层（先过规则质检再润色，避免过度承诺）。

## 功能

| 模块 | 能力 |
| --- | --- |
| `classifier.py` | 规则 + 中英词典情感分类（positive / neutral / negative）；主题分类（物流 / 质量 / 价格 / 服务 / 口味 / 环境，可自定义词典）；否定短语遮罩（“不好”不误计为“好”）；星级修正 |
| `generator.py` | 按情感 × 主题生成回复草稿；注入店名 / 联系方式 / 补偿政策；语气三档（正式 formal / 亲切 friendly / 简洁 concise）；正向评论用致谢话术，负向评论用道歉 + 补偿话术 |
| `alerts.py` | 1–2 星或负面情感触发 warning 预警；投诉 / 退款 / 食品安全等关键词触发 escalation 升级；预警清单按升级优先排序输出 |
| `quality.py` | 违禁词拦截（好评返现、刷单、删评等）；过度承诺拦截（保证 / 绝对 / 100% 等）；过长 / 过短检查；医疗 / 法律敏感话题标记 `needs_human` 转人工 |
| `report.py` | CSV 批量导入（中英表头兼容）；分类分布、预警率、升级率、质检通过率、平均回复长度；响应时效建议（升级 2 小时 / 预警 24 小时 / 常规 48 小时）；报表导出 Markdown / JSON / CSV，逐条结果导出 CSV |

## 安装

零依赖，不装包也能跑：

```bash
PYTHONPATH=src python3 examples/demo.py
PYTHONPATH=src python3 -m unittest discover -s tests
```

也可以用 pip 安装（需要 setuptools 构建后端）：

```bash
pip install .
```

## 快速上手

```python
from review_reply_assistant import (
    Merchant, classify, generate_reply, check_reply, Review, evaluate_alert,
)

merchant = Merchant(
    name="巷子口面馆",
    contact="电话 010-55550101",
    compensation_policy="可免费重做一份或退还餐费",
)

cls = classify("快递太慢了面都凉了要求退款", rating=1)
print(cls.sentiment, cls.topic)          # negative logistics

reply = generate_reply(cls, merchant, tone="friendly")
print(reply)

quality = check_reply(reply)
print(quality.passed, quality.issues)    # True ()

alert = evaluate_alert(Review("r002", "快递太慢了面都凉了要求退款", rating=1))
print(alert.level, alert.reasons)        # escalation (...)
```

批量处理：把平台导出的评论存成 CSV（表头支持 `id/text/rating/platform` 或
`编号/评论/星级/平台`），然后：

```python
from review_reply_assistant import Merchant, load_reviews_csv, process_batch, render_report

reviews = load_reviews_csv("reviews.csv")
result = process_batch(reviews, merchant, tone="friendly")
print(render_report(result.stats, fmt="markdown"))
```

## 真实示例输出

下面是 `PYTHONPATH=src python3 examples/demo.py` 的完整真实输出（6 条餐饮评论，
含好评、物流差评、价格争议、食品安全升级、服务差评），与仓库内 demo 逐字一致：

```text
=== 逐条处理 ===
r001 rating=5 sentiment=positive topic=taste alert=无 quality_passed=True
  评论：味道很好吃口味美味环境干净
  回复草稿：亲，看到您的好评我们太开心啦，谢谢您喜欢巷子口面馆！您喜欢我们的口味，我们很开心，会继续保持配方与火候。我们会继续加油的，期待下次再见啦！
r002 rating=1 sentiment=negative topic=logistics alert=escalation quality_passed=True
  评论：快递太慢了面都凉了要求退款
  回复草稿：亲，真的很抱歉这次让您失望了，先跟您说声对不起。您提到的物流配送问题我们已记录，会和配送方核对时效并改进打包与出餐顺序。补偿方面：可免费重做一份或退还餐费。您可以联系我们：电话 010-55550101，我们马上帮您处理。
r003 rating=3 sentiment=negative topic=price alert=warning quality_passed=True
  评论：价格有点贵分量一般
  回复草稿：亲，真的很抱歉这次让您失望了，先跟您说声对不起。您提到的价格问题我们已记录，会结合成本与份量再评估定价的合理性。补偿方面：可免费重做一份或退还餐费。您可以联系我们：电话 010-55550101，我们马上帮您处理。
r004 rating=2 sentiment=negative topic=quality alert=escalation quality_passed=True
  评论：怀疑食材不新鲜吃了肚子不舒服食品安全有问题
  回复草稿：亲，真的很抱歉这次让您失望了，先跟您说声对不起。您提到的产品质量问题我们已记录，会加强出品前的检查环节。补偿方面：可免费重做一份或退还餐费。您可以联系我们：电话 010-55550101，我们马上帮您处理。
r005 rating=2 sentiment=negative topic=service alert=warning quality_passed=True
  评论：服务员态度敷衍排队很久
  回复草稿：亲，真的很抱歉这次让您失望了，先跟您说声对不起。您提到的服务态度问题我们已记录，会加强对员工的服务培训。补偿方面：可免费重做一份或退还餐费。您可以联系我们：电话 010-55550101，我们马上帮您处理。
r006 rating=5 sentiment=positive topic=taste alert=无 quality_passed=True
  评论：性价比很高味道美味推荐
  回复草稿：亲，看到您的好评我们太开心啦，谢谢您喜欢巷子口面馆！您喜欢我们的口味，我们很开心，会继续保持配方与火候。我们会继续加油的，期待下次再见啦！

=== 差评预警清单 ===
[escalation] r002 rating=1 sentiment=negative topic=logistics reasons=escalation_keyword:退款;low_rating:1;negative_sentiment excerpt=快递太慢了面都凉了要求退款
[escalation] r004 rating=2 sentiment=negative topic=quality reasons=escalation_keyword:食品安全;low_rating:2;negative_sentiment excerpt=怀疑食材不新鲜吃了肚子不舒服食品安全有问题
[warning] r003 rating=3 sentiment=negative topic=price reasons=negative_sentiment excerpt=价格有点贵分量一般
[warning] r005 rating=2 sentiment=negative topic=service reasons=low_rating:2;negative_sentiment excerpt=服务员态度敷衍排队很久

=== 质量检查示例（过度承诺稿）===
passed=False issues=['overpromise:保证,绝对,100%'] needs_human=False

=== 敏感话题示例（转人工）===
passed=False issues=['sensitive_topic:medical:医院,过敏,就医'] needs_human=True

=== 批量报表 ===
# 评论回复运营报表

- 评论总数：6
- 情感分布：positive=2 neutral=0 negative=4
- 主题分布：logistics=1, price=1, quality=1, service=1, taste=2
- 预警数：4（预警率 0.6667）
- 升级预警数：2
- 回复质检通过：6（通过率 1.0）
- 需人工处理：0
- 平均回复长度：93.67 字
- 响应建议：升级预警2小时内由专人处理，普通预警24小时内回复，常规好评48小时内回复即可。
```

## 质量门

- 测试：80 个 unittest 全部通过（`PYTHONPATH=src python3 -m unittest discover -s tests`，
  结果 `Ran 80 tests ... OK`）。
- 随机对照：随机生成 200 条评论，分类结果与独立暴力计数逐条一致；120 条批量统计与
  暴力计数对照一致（分布、预警率、质检通过率、平均长度）；同输入重复分类结果恒定，
  批量顺序不影响单条结果。
- 无占位代码：源码与文档扫描占位标记零命中。
- README 示例输出由 demo 实跑生成并逐字校验一致。

## 限制（先说清）

- **规则词典不是语义模型**：反讽（“真是太‘快’了”）、长难句、方言、新梗可能误判；
  词典可按行业扩展（`classify(..., topics=...)` 自定义主题，词表在 `classifier.py` 顶部）。
- **草稿需要人确认**：生成的是可改草稿，不是自动发送。升级预警与敏感话题（医疗 / 法律）
  本来就设计为转人工，商家应保留发送前确认环节。
- **主题只取最高分一个**：一条评论同时谈物流和口味时只归一类（并列时按词典顺序）；
  需要多标签时可读取 `topic_scores` 自行阈值化。
- **星级修正是粗粒度**：4–5 星 +1 分、1–2 星 −1 分，与文本情感冲突时以总分为准，
  报表里建议结合 `sentiment_score` 复核边界样本。
- **平台合规靠商家自查**：违禁词表覆盖常见刷评 / 返现话术，但各平台规则会变，
  上线前请按目标平台最新规则扩充 `BANNED_WORDS`。

## 变现对接

本仓库是可直接交付的规则引擎，变现路径按“先服务、后产品”排：

1. **AI 客服 / 评论运营服务（立即可卖）**：给餐饮、电商商家提供“评论托管回复”服务——
   每日批量导入评论 → 草稿 + 预警清单 → 商家确认发送。按店 / 按月收费，本库负责
   分类、话术、质检、周报，人工只处理升级与敏感件，人效比纯人工逐条回复高数倍。
2. **代运营工具包**：把 CSV 导入 + 报表导出包装成给代运营团队的内部工具，
   按商家数授权；报表（预警率、主题分布）直接变成给商家的运营复盘材料。
3. **大模型润色层（增值）**：规则草稿过质检后再交大模型按品牌语气润色，
   质检在润色前后各跑一次，杜绝模型编造补偿承诺；按调用量或套餐收费。
4. **行业词典包**：餐饮、美妆、3C、家居等行业主题词典与话术模板单独售卖，
   本库的 `topics` 参数与模板结构就是词典包的交付格式。

## 路线图

- [ ] 多标签主题（阈值化 `topic_scores`）与情感强度分级
- [ ] 平台评论 API / 导出格式适配器（点评、美团、淘宝评价导出）
- [ ] 回复效果回流：记录草稿采纳率与改稿率，反哺模板排序
- [ ] 行业词典包：餐饮、零售、美业首批三包
- [ ] Web 控制台：预警看板 + 一键确认发送（商家自有账号内操作）

## 许可

MIT，见 [LICENSE](LICENSE)。版本记录见 [CHANGELOG.md](CHANGELOG.md)。
