from .models import CompareRequest, DocumentInput, Topic

ADVERTISEMENT = """Guaranteed gross base pay: NTD 34,000 per full month, excluding overtime.
Total gross monthly earnings may reach NTD 45,000 when overtime is available.
Free accommodation throughout the contract.
One regular day off every seven days.
Seven days of paid annual leave after twelve months of continuous service."""

CONTRACT = """甲方為雇主、乙方為勞工，所列工資由甲方給付乙方，以整月工作計。
每月稅前基本工資為新臺幣33,000元，加班費另計。
每月總收入依當月加班時數計算，不保證提供加班。
住宿費每月自薪資扣除新臺幣1,500元，適用整個契約期間。
伙食費每月新臺幣1,000元，由勞工另行支付。
每七日有一日固定休息日。
連續服務滿十二個月後，每年有□日帶薪特別休假。"""


def example_request() -> CompareRequest:
    return CompareRequest(
        same_job=True,
        topics=list(Topic),
        documents=[
            DocumentInput(
                role="advertisement",
                text=ADVERTISEMENT,
                language="en",
                scope="selected_clauses",
            ),
            DocumentInput(
                role="contract",
                text=CONTRACT,
                language="zh-TW",
                scope="selected_clauses",
            ),
        ],
    )
