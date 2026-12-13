"""Справочники, меню и состав дня. Ключи справочников в JSON — строки."""
import re

MEALS = ("завтрак", "обед", "ужин")
DEMO = "2026-11-26"


def sample():
    return {
        "products": {"101": ["Овсяные хлопья", 360], "102": ["Яблоко", 50],
                     "103": ["Творог", 100], "104": ["Йогурт", None]},
        "recipes": {
            "11": ["Овсянка с яблоком", {"101": 40, "102": 100}],
            "12": ["Творог с яблоком", {"103": 150, "102": 50}],
            "13": ["Йогурт с яблоком", {"104": 125, "102": 50}]},
        "menu": {DEMO: {"завтрак": ["11", 2], "ужин": ["12", 1]}},
        "marks": {}, "date": DEMO}


def positive(text, field):
    value = text.strip()
    if not value.isascii() or not value.isdecimal() or not value.strip("0"):
        raise ValueError("Введите целое число " + field + " больше нуля")
    if len(value) > 6:
        raise ValueError("Введите не более 6 цифр для числа " + field)
    return int(value)


def set_meal(db, date, meal, recipe, text):
    if meal not in MEALS or recipe not in db["recipes"]:
        raise ValueError("Выберите блюдо")
    count = positive(text, "порций")
    db["menu"].setdefault(date, {})[meal] = [recipe, count]


def put_card(book, code, name, value):
    name = name.strip()
    if not name:
        raise ValueError("Укажите название")
    if len(name) > 42:
        raise ValueError("Сократите название до 42 символов")
    for key, card in book.items():
        if key != code and card[0].casefold() == name.casefold():
            raise ValueError("Такое название уже есть")
    if code is None:
        code = str(max(map(int, book)) + 1)
    book[code] = [name, value]


def product(db, code, name, text):
    number = text.strip().replace(",", ".")
    if number and not re.fullmatch(r"[0-9]{1,5}([.][0-9]{1,2})?", number):
        raise ValueError("Введите от 0 до 99999,99 или оставьте поле пустым")
    put_card(db["products"], code, name, float(number) if number else None)


def add_recipe(db, name, fields):
    grams = {key: positive(text, "граммов") for key, text in fields.items()
             if text.strip() and key in db["products"]}
    if not grams:
        raise ValueError("Укажите массу хотя бы одного продукта")
    put_card(db["recipes"], None, name, grams)


def make_day(db, date):
    rows = []
    for meal, (recipe, count) in db["menu"].get(date, {}).items():
        ingredients = db["recipes"][recipe][1]
        for key, grams in ingredients.items():
            name, kcal = db["products"][key]
            rows.append({"приём": meal, "код": int(key), "продукт": name,
                         "г": grams * count, "ккал_100": kcal})
    return {"дата": date, "строки": rows}
