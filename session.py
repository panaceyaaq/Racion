"""Связь трёх модулей с окном и файлом. Все изменения идут через commit."""
from copy import deepcopy
import json
import logging
import recipes
import shopping
import energy


def attempt(function, *args):
    try:
        return function(*args)
    except Exception:
        logging.exception("Сбой при вызове %s", function.__name__)
        return None


def evaluate(db, date):
    day = attempt(recipes.make_day, db, date)
    if day is None:
        return None, None
    items = attempt(shopping.build, day, db["marks"])
    kcal = attempt(energy.calculate, day)
    return items, kcal


def load(path):
    if not path.exists():
        return recipes.sample()
    db = json.loads(path.read_text(encoding="utf-8"))
    for name in ("products", "recipes", "menu", "marks"):
        if not isinstance(db.get(name), dict):
            raise ValueError("Ошибка раздела " + name)
    for date in db["menu"]:
        recipes.make_day(db, date)
    return db


def commit(db, path, date, change):
    draft = deepcopy(db)
    change(draft)
    draft["date"] = date
    items, kcal = evaluate(draft, date)
    if items is None:
        raise ValueError("Список недоступен. Изменения не сохранены")
    shopping.keep_marks(draft["marks"], items)
    temp = path.with_suffix(".tmp")
    text = json.dumps(draft, ensure_ascii=False, indent=2)
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)
    return draft
