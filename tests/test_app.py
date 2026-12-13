"""Проверяем полное приложение в отдельной папке. Данные пользователя не трогаем."""
import os
import tempfile
import unittest as ut
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtCore import Qt, QLocale
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QPushButton
import energy
import shopping
import recipes
import session
from main import Catalog, Planner

APP = QApplication.instance() or QApplication([])
APP.setStyle("Fusion")
QLocale.setDefault(QLocale(QLocale.Russian))
D = recipes.DEMO
BASE = {"101": 80, "102": 250, "103": 150}


class Screen(ut.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "menu.json"
        self.w = Planner(self.path)
        self.w.show()
        self.addCleanup(self.w.close)
        APP.processEvents()

    def press(self, widget):
        QTest.mouseClick(widget, Qt.LeftButton)
        APP.processEvents()

    def record(self, meal, recipe, n):
        combo, count, _, remove = self.w.controls[meal]
        combo.setCurrentIndex(combo.findData(recipe))
        count.selectAll()
        QTest.keyClicks(count, str(n))
        buttons = remove.parent().findChildren(QPushButton)
        self.press(next(b for b in buttons if b.text() == "Записать"))

    def verify(self, grams, kcal, marked=()):
        actual = {}
        for line in self.w.lines:
            name, weight = line[4:].split(" — ")
            actual[name] = int(weight.split()[0])
        names = {self.w.db["products"][k][0]: g for k, g in grams.items()}
        self.assertEqual(actual, names)
        self.assertEqual(len(self.w.lines), len(grams))
        self.assertEqual(self.w.total.text(), str(kcal) + " ккал")
        checked = {k for k, v in self.w.checks.items() if v.isChecked()}
        self.assertEqual(checked, set(marked))

    def test_01_menu(self):
        self.press(self.w.controls["завтрак"][3])
        self.press(self.w.controls["ужин"][3])
        self.verify({}, 0)
        self.record("завтрак", "11", 2)
        self.record("ужин", "12", 1)
        self.verify(BASE, 563)
        self.assertEqual(self.w.controls["завтрак"][2].text(), "388 ккал")
        self.assertEqual(self.w.controls["ужин"][2].text(), "175 ккал")

    def test_02_marks(self):
        for key in ("102", "103"):
            self.press(self.w.checks[key])
        self.record("завтрак", "11", 2)
        self.verify(BASE, 563, ("102", "103"))
        self.record("завтрак", "11", 1)
        self.verify({"101": 40, "102": 150, "103": 150}, 369, ("103",))

    def test_03_invalid(self):
        for number in ("0", "1,5"):
            self.record("завтрак", "11", number)
            self.assertEqual(self.w.status.text(),
                             "Введите целое число порций больше нуля")
            self.assertEqual(self.w.controls["завтрак"][1].text(), "2")
            self.verify(BASE, 563)

    def test_04_dates(self):
        dinner = {"102": 50, "103": 150}
        self.w.move(1)
        self.record("ужин", "12", 1)
        self.w.move(-1)
        self.press(self.w.controls["завтрак"][3])
        self.verify(dinner, 175)
        self.press(self.w.controls["ужин"][3])
        self.verify({}, 0)
        self.w.move(1)
        self.assertEqual(self.w.day(), "2026-11-27")
        self.verify(dinner, 175)

    def test_05_yogurt(self):
        grams = {"101": 80, "102": 250, "104": 125}
        self.record("ужин", "13", 1)
        self.verify(grams, "—")
        self.assertIn("Йогурт", self.w.hint.text())
        self.assertEqual(self.w.controls["завтрак"][2].text(), "388 ккал")
        self.assertEqual(self.w.controls["ужин"][2].text(), "— ккал")
        dialog = Catalog(self.w, True)
        dialog.show()
        dialog.pick.setCurrentIndex(dialog.pick.findData("104"))
        QTest.keyClicks(dialog.kcal, "60")
        self.press(dialog.save)
        self.verify(grams, 488)
        self.assertEqual(self.w.controls["ужин"][2].text(), "100 ккал")

    def test_06_large_input(self):
        self.record("завтрак", "11", "1000000")
        saved = self.w.db["menu"][D]["завтрак"][1]
        self.assertEqual(saved, 2)

        self.assertIn("6 цифр", self.w.status.text())
        self.verify(BASE, 563)

    def test_07_new_recipe(self):
        p = Catalog(self.w, True)
        p.name.setText("Рис")
        p.kcal.setText("350")
        p.submit()
        r = Catalog(self.w, False)
        r.name.setText("Рис отварной")
        r.fields["105"].setText("60")
        r.submit()
        self.record("обед", "14", 1)
        self.verify({**BASE, "105": 60}, 773)
        self.assertEqual(session.load(self.path), self.w.db)

    def test_08_remove_return(self):
        self.press(self.w.checks["103"])
        self.press(self.w.controls["ужин"][3])
        self.record("ужин", "12", 1)
        self.verify(BASE, 563)
        self.assertEqual(session.load(self.path)["marks"][D], {})

    def test_09_storage(self):
        self.record("завтрак", "11", 2)
        old = self.path.read_bytes()
        with patch.object(Path, "replace", side_effect=OSError):
            self.record("завтрак", "11", 1)
        self.assertIn("Не удалось записать", self.w.status.text())
        self.verify(BASE, 563)
        self.assertEqual(old, self.path.read_bytes())


class Logic(ut.TestCase):
    def test_15_limit(self):
        self.assertEqual(recipes.positive("999999", "порций"), 999999)
        for value in ["1000000", "-1", "1.5", "", "три"]:
            with self.assertRaises(ValueError):
                recipes.positive(value, "порций")

    def test_16_missing_last(self):
        db = recipes.sample()
        recipes.set_meal(db, D, "ужин", "13", "1")
        day = recipes.make_day(db, D)
        day["строки"].reverse()
        data = energy.calculate(day)
        self.assertEqual(data["нет_данных"], [104])
        self.assertIsNone(data["всего_ккал"])
        self.assertIsNone(data["по_приёмам"]["ужин"])

    def test_10_zero(self):
        db = recipes.sample()
        recipes.product(db, "104", "Йогурт", "0")
        recipes.set_meal(db, D, "ужин", "13", "1")
        result = energy.calculate(recipes.make_day(db, D))
        self.assertEqual(result["нет_данных"], [])
        self.assertEqual(result["всего_ккал"], 413)

    def test_11_precision(self):
        day = {"дата": D, "строки": [
            {"приём": m, "г": 1, "код": 1, "ккал_100": 4}
            for m in ("обед", "ужин")]}
        result = energy.calculate(day)
        self.assertEqual(result["по_приёмам"], {"обед": 0, "ужин": 0})
        self.assertEqual(result["всего_ккал"], 0.1)

    def broken(self, module, name):
        def fail(*args):
            raise RuntimeError("Имитация отказа")
        with patch.object(module, name, fail), self.assertLogs(level="ERROR"):
            return session.evaluate(recipes.sample(), D)

    def test_12_recipes_off(self):
        self.assertEqual(self.broken(recipes, "make_day"), (None, None))

    def test_13_shopping_off(self):
        items, kcal = self.broken(shopping, "build")
        self.assertIsNone(items)
        self.assertEqual(kcal["всего_ккал"], 563)

    def test_14_energy_off(self):
        items, kcal = self.broken(energy, "calculate")
        self.assertIsNone(kcal)
        self.assertEqual([i["г"] for i in items["покупки"]], [80, 250, 150])
