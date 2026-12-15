"""課堂練習。兩邊都是同一人、同期間、同幣別的固定月費。"""


def compare_fee(offer, contract, offer_method, contract_method):
    if offer is None or contract is None:
        return "資訊不足"
    if offer_method is None or contract_method is None:
        return "資訊不足"
    if offer != contract:  # 只改這行，讓同額但收法不同也能被發現
        return "可比差異"
    return "一致"


cases = [
    ("同額同收法", 900, 900, "另付", "另付", "一致"),
    ("不同金額", 900, 950, "扣薪", "扣薪", "可比差異"),
    ("缺金額", None, 900, "另付", "扣薪", "資訊不足"),
    ("缺收法", 900, 900, None, "扣薪", "資訊不足"),
    ("同額不同收法", 900, 900, "另付", "扣薪", "可比差異"),
    # 在這裡補一筆反向測試，保留上面的題目與預期結果。
]

if __name__ == "__main__":
    passed = 0
    for label, offer, contract, left, right, expected in cases:
        actual = compare_fee(offer, contract, left, right)
        correct = actual == expected
        passed += int(correct)
        print("通過" if correct else "待修", label, "預期", expected, "得到", actual)
    print(f"通過 {passed}/{len(cases)}")
