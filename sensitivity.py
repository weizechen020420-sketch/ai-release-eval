"""Compare two fixed calibration recipes on the same retrieval questions.

This follow-up is a diagnostic. The original 30 questions were inspected before
the challenge set was written. Neither recipe uses their labels for fitting.
"""
import json
from dataclasses import asdict
from procedures import HELD_OUT, Question
from retrieval import CALIBRATION, case_rankings, choose_gate, metrics, rows_for

# These eight questions mention a covered subject but add an unsupported condition.
# Keep these separate from both the original calibration data and the audit pairs.
EXTRA = (
    "Does an invoice qualify me for a tax deduction?",
    "发票可以开外币金额吗",
    "Will a station accept my pickup code over the phone?",
    "取货码可以换成二维码吗",
    "Can I use a return label for a hazardous shipment?",
    "退货面单可以用于国际邮寄吗",
    "Can a refund include overdraft fees?",
    "退款能改到另一张银行卡吗",
)

# A separate challenge set pairs a supported question with a plausible gap.
# Each pair uses the same main topic and role.
PAIRS = (
    ("address/v1/cutoff", "Can I change my shipping address before packing?",
     "Is there a fee to change my shipping address before packing?"),
    ("damage/v1/photos", "运输破损时需要拍哪些照片", "运输破损时照片必须小于两兆吗"),
    ("exchange/v1/request", "换货时在哪里选择备货规格", "换货是否需要承担运费"),
    ("cancel/v1/cutoff", "打包前可以在哪里取消订单", "取消订单后原来的优惠券会恢复吗"),
    ("delay/v1/contact", "How do I report a delayed parcel with no new scan for 48 hours?",
     "Can I get store credit for a delayed parcel after 48 hours with no new scan?"),
    ("export/v2/download", "员工进行批量导出时要输入什么编号", "员工批量导出的文件能保留多久"),
)


def audit_questions():
    for i, (source, answerable, gap) in enumerate(PAIRS, 1):
        role = "staff" if source.startswith("export/") else "public"
        yield Question(f"p{i}a", answerable, source, "supported", role=role)
        yield Question(f"p{i}b", gap, None, "gap", role=role)


def experiment():
    extra = [Question(f"x{i}", q, None, "gap") for i, q in enumerate(EXTRA, 1)]
    audit = list(audit_questions())
    fit = [*CALIBRATION, *extra]
    texts = [q.text.strip().casefold() for q in [*fit, *HELD_OUT, *audit]]
    if len(texts) != len(set(texts)):
        raise ValueError("Duplicate questions across splits")

    def rank(qs):
        return case_rankings(qs, "multilingual")

    original = rank(HELD_OUT)
    probes = rank(audit)
    output = {"audit_questions": [asdict(q) for q in audit], "recipes": {}}
    for name, questions in (("base", CALIBRATION), ("augmented", fit)):
        gate, training = choose_gate(rank(questions))
        result = {"gate": asdict(gate), "calibration": training}
        for split, ranked in (("original", original), ("challenge", probes)):
            rows = rows_for(ranked, gate)
            result[split] = {"metrics": metrics(rows), "citations": {r["id"]: r["citation"] for r in rows}}
        output["recipes"][name] = result
    return output


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2, ensure_ascii=False))
