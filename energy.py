"""Сначала суммируем энергию, потом округляем для вывода."""
from decimal import Decimal, ROUND_HALF_UP


def rounded(value):
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def calculate(day):
    sums, missing = {}, set()
    for row in day["строки"]:
        meal, kcal = row["приём"], row["ккал_100"]
        sums.setdefault(meal, Decimal(0))
        if kcal is None:
            sums[meal] = None
            missing.add(row["код"])
        elif sums[meal] is not None:
            sums[meal] += row["г"] * Decimal(str(kcal)) / 100
    total = None if missing else rounded(sum(sums.values(), Decimal(0)))
    parts = {m: None if n is None else rounded(n) for m, n in sums.items()}
    return {"дата": day["дата"], "по_приёмам": parts,
            "всего_ккал": total, "нет_данных": sorted(missing)}
