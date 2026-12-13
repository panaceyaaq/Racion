"""Объединение продуктов и проверка отметок."""


def build(day, marks):
    date = day["дата"]
    bought = marks.get(date, {})
    amounts = {}
    for row in day["строки"]:
        code = row["код"]
        amounts[code] = amounts.get(code, 0) + row["г"]
    items = []
    for code, grams in sorted(amounts.items()):
        same = bought.get(str(code)) == grams
        items.append({"код": code, "г": grams, "куплено": same})
    return {"дата": date, "покупки": items}


def keep_marks(marks, result):
    marks[result["дата"]] = {
        str(item["код"]): item["г"] for item in result["покупки"]
        if item["куплено"]}


def check(marks, date, item, checked):
    today = marks.setdefault(date, {})
    key = str(item["код"])
    if checked:
        today[key] = item["г"]
    else:
        today.pop(key, None)
