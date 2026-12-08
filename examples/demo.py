"""Demo: classify reviews, draft replies, raise alerts, print a report.

Run from the repository root:

    PYTHONPATH=src python3 examples/demo.py
"""

from review_reply_assistant import (
    Merchant,
    build_alert_list,
    check_reply,
    format_alert_list,
    load_reviews_csv,
    process_batch,
    render_report,
)

CSV_TEXT = """id,text,rating,platform
r001,味道很好吃口味美味环境干净,5,大众点评
r002,快递太慢了面都凉了要求退款,1,美团
r003,价格有点贵分量一般,3,大众点评
r004,怀疑食材不新鲜吃了肚子不舒服食品安全有问题,2,美团
r005,服务员态度敷衍排队很久,2,饿了么
r006,性价比很高味道美味推荐,5,大众点评
"""


def main() -> None:
    merchant = Merchant(
        name="巷子口面馆",
        contact="电话 010-55550101",
        compensation_policy="可免费重做一份或退还餐费",
    )
    reviews = load_reviews_csv(CSV_TEXT)
    result = process_batch(reviews, merchant, tone="friendly")

    print("=== 逐条处理 ===")
    for item in result.items:
        cls = item.classification
        alert = item.alert.level if item.alert else "无"
        print(
            f"{item.review.review_id} rating={item.review.rating} "
            f"sentiment={cls.sentiment} topic={cls.topic} alert={alert} "
            f"quality_passed={item.quality.passed}"
        )
        print(f"  评论：{item.review.text}")
        print(f"  回复草稿：{item.reply}")

    print()
    print("=== 差评预警清单 ===")
    print(format_alert_list(build_alert_list(reviews)))

    print()
    print("=== 质量检查示例（过度承诺稿）===")
    bad = check_reply("亲，我们保证食材100%新鲜，绝对不会再出问题！")
    print(f"passed={bad.passed} issues={list(bad.issues)} needs_human={bad.needs_human}")

    print()
    print("=== 敏感话题示例（转人工）===")
    sensitive = check_reply("您提到的过敏情况建议先到医院就医，我们会配合提供食材信息。")
    print(
        f"passed={sensitive.passed} issues={list(sensitive.issues)} "
        f"needs_human={sensitive.needs_human}"
    )

    print()
    print("=== 批量报表 ===")
    print(render_report(result.stats, fmt="markdown"), end="")


if __name__ == "__main__":
    main()
