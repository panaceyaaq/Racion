"""Меню на день. Для запуска выполните python main.py."""
import sys
from pathlib import Path
from PyQt5.QtCore import QDate, QDir, QLocale, Qt
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QFormLayout,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar,
    QPushButton, QScrollArea, QVBoxLayout, QWidget)
import recipes
import session
import shopping

ROOT = Path(__file__).resolve().parent
QDir.setSearchPaths("icons", [str(ROOT)])


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    return widget


def button(text, slot, style=""):
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(slot)
    return widget


def row(parent, *widgets):
    line = QHBoxLayout()
    parent.addLayout(line)
    for widget in widgets:
        if widget is None:
            line.addStretch()
        else:
            line.addWidget(widget)
    return line


def panel(parent, style="card"):
    frame = QFrame()
    frame.setObjectName(style)
    parent.addWidget(frame)
    box = QVBoxLayout(frame)
    box.setContentsMargins(20, 14, 20, 14)
    box.setSpacing(10)
    return box


def fill(combo, book, first):
    combo.clear()
    combo.addItem(first, None)
    for key, card in book.items():
        combo.addItem(key + "   " + card[0], key)


def number(value):
    if value is None:
        return "—"
    return str(value).removesuffix(".0").replace(".", ",")


class Catalog(QDialog):
    def __init__(self, owner, products):
        super().__init__(owner)
        self.owner, self.products = owner, products
        self.setWindowTitle("Продукты" if products else "Рецепты")
        self.setMinimumWidth(460)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(13)
        box.addWidget(label(self.windowTitle(), "title"))
        self.pick, self.name = QComboBox(), QLineEdit()
        self.book = owner.db["products" if products else "recipes"]
        fill(self.pick, self.book, "Новый продукт" if products else "Новый рецепт")
        box.addWidget(self.pick)
        self.name.setPlaceholderText("Название")
        box.addWidget(self.name)
        if products:
            box.addWidget(label("Килокалории на 100 г", "head"))
            self.kcal = QLineEdit()
            self.kcal.setPlaceholderText("Оставьте пустым, если неизвестно")
            box.addWidget(self.kcal)
        else:
            box.addWidget(label("Граммы на одну порцию", "head"))
            box.addWidget(label("Заполните только нужные строки", "muted"))
            scroll, sheet = QScrollArea(), QWidget()
            form = QFormLayout(sheet)
            self.fields = {}
            for key, (name, _) in owner.db["products"].items():
                self.fields[key] = QLineEdit()
                form.addRow(label(name[:26]), self.fields[key])
            scroll.setWidgetResizable(True)
            scroll.setWidget(sheet)
            scroll.setMinimumHeight(225)
            box.addWidget(scroll)
        self.error = label("", "alert")
        self.error.setWordWrap(True)
        box.addWidget(self.error)
        self.save = button("Сохранить", self.submit, "action")
        self.save.setDefault(True)
        row(box, button("Закрыть", self.reject), None, self.save)
        self.pick.currentIndexChanged.connect(self.select)

    def select(self):
        self.error.clear()
        key = self.pick.currentData()
        name, data = self.book.get(key, ("", None if self.products else {}))
        self.name.setText(name)
        if self.products:
            self.kcal.setText("" if data is None else number(data))
        else:
            self.name.setReadOnly(key is not None)
            self.save.setEnabled(key is None)
            for code, field in self.fields.items():
                field.setReadOnly(key is not None)
                field.setText(str(data.get(code, "")))

    def submit(self):
        def change(db):
            if self.products:
                recipes.product(db, self.pick.currentData(),
                                self.name.text(), self.kcal.text())
            else:
                fields = {k: v.text() for k, v in self.fields.items()}
                recipes.add_recipe(db, self.name.text(), fields)
        if self.owner.apply(change):
            self.accept()
        else:
            self.error.setText(self.owner.status.text())


class Planner(QWidget):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.db = session.load(path)
        self.setObjectName("main")
        self.setWindowTitle("Рацион  •  Меню и покупки")
        self.resize(1010, 690)
        self.setStyleSheet((ROOT / "style.qss").read_text(encoding="utf-8"))
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 23, 28, 19)
        root.setSpacing(12)
        row(root, label("Р", "logo"), label("Рацион", "title"), None,
            button("Продукты", lambda: Catalog(self, True).exec_()),
            button("Рецепты", lambda: Catalog(self, False).exec_()))
        self.date = QDateEdit(QDate.fromString(self.db["date"], Qt.ISODate))
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("dd MMMM yyyy")
        self.date.setMinimumWidth(190)
        row(root, label("Меню на день", "head"), None,
            button("‹", lambda: self.move(-1)), self.date,
            button("›", lambda: self.move(1)),
            button("Сегодня", lambda: self.date.setDate(QDate.currentDate())))
        columns = QHBoxLayout()
        columns.setSpacing(18)
        root.addLayout(columns, 1)
        left, right = QVBoxLayout(), QVBoxLayout()
        columns.addLayout(left, 3)
        columns.addLayout(right, 2)
        self.controls = {}
        for meal in recipes.MEALS:
            self.add_meal(left, meal)
        total = panel(right, "total")
        total.addWidget(label("Энергия за день  /  все порции", "light"))
        self.total, self.hint = label("", "number"), label("", "note")
        self.hint.setWordWrap(True)
        total.addWidget(self.total)
        total.addWidget(self.hint)
        self.shop = panel(right)
        self.progress = label("", "tag")
        row(self.shop, label("Покупки", "head"), None, self.progress)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.shop.addWidget(self.bar)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.shop.addWidget(self.scroll, 1)
        self.copy = button("Скопировать список", self.copy_list)
        self.shop.addWidget(self.copy)
        self.status = label("", "muted")
        row(root, self.status, None, button("Обновить", self.refresh))
        self.date.dateChanged.connect(lambda: self.refresh())
        self.refresh()

    def move(self, days):
        self.date.setDate(self.date.date().addDays(days))

    def day(self):
        return self.date.date().toString(Qt.ISODate)

    def add_meal(self, parent, meal):
        box = panel(parent)
        energy = label("", "tag")
        row(box, label(meal.capitalize(), "head"), None, energy)
        combo, count = QComboBox(), QLineEdit()
        combo.setMinimumWidth(205)
        count.setFixedWidth(90)
        count.setAlignment(Qt.AlignCenter)
        count.returnPressed.connect(lambda: self.save_meal(meal))
        save = button("Записать", lambda: self.save_meal(meal), "action")
        remove = button("Убрать", lambda: self.remove_meal(meal), "remove")
        row(box, combo, label("Порций", "muted"), count).setStretch(0, 1)
        row(box, save, remove, None)
        self.controls[meal] = combo, count, energy, remove

    def save_meal(self, meal):
        combo, count, _, _ = self.controls[meal]
        self.apply(lambda db: recipes.set_meal(
            db, self.day(), meal, combo.currentData(), count.text()))

    def remove_meal(self, meal):
        self.apply(lambda db: db["menu"][self.day()].pop(meal))

    def apply(self, change):
        try:
            self.db = session.commit(self.db, self.path, self.day(), change)
        except (OSError, ValueError) as error:
            self.refresh()
            self.status.setText(str(error) if isinstance(error, ValueError)
                                else "Не удалось записать файл. Проверьте доступ к папке")
            self.status.setStyleSheet("color:#a33921")
            return False
        self.refresh()
        self.status.setText("Сохранено   /   " + self.day())
        return True

    def refresh(self):
        self.status.setStyleSheet("")
        self.status.setText("Записывайте каждый приём пищи отдельно")
        items, result = session.evaluate(self.db, self.day())
        menu = self.db["menu"].get(self.day(), {})
        for meal, (combo, count, energy, remove) in self.controls.items():
            key, portions = menu.get(meal, (None, 1))
            fill(combo, self.db["recipes"], "Выберите блюдо")
            combo.setCurrentIndex(combo.findData(key) if key else 0)
            count.setText(str(portions))
            remove.setEnabled(key is not None)
            kcal = result["по_приёмам"].get(meal) if result else None
            energy.setText(number(kcal) + " ккал" if key else "Свободно")
        self.total.setText(number(result["всего_ккал"]) + " ккал" if result else "—")
        text = "Расчёт недоступен" if not result else ""
        if result and result["нет_данных"]:
            names = [self.db["products"][str(k)][0] for k in result["нет_данных"]]
            text = "Уточните ккал: " + ", ".join(names)
        self.hint.setText(text)
        self.hint.setVisible(bool(text))
        self.draw_list(items)

    def draw_list(self, result):
        sheet = QWidget()
        sheet.setObjectName("sheet")
        box = QVBoxLayout(sheet)
        box.setContentsMargins(0, 4, 5, 4)
        self.lines, self.checks = [], {}
        items = result["покупки"] if result else []
        done = sum(item["куплено"] for item in items)
        self.progress.setText(f"{done} из {len(items)}" if result else "—")
        self.bar.setRange(0, max(1, len(items)))
        self.bar.setValue(done)
        self.copy.setEnabled(bool(items))
        if not items:
            msg = "Добавьте блюдо в меню" if result else "Список недоступен"
            box.addWidget(label(msg, "muted"))
        for item in items:
            key = str(item["код"])
            name = self.db["products"][key][0]
            mass = str(item["г"]) + " г"
            tick = QCheckBox(name.replace("&", "&&"))
            tick.setToolTip(name)
            tick.setMinimumWidth(100)
            tick.setChecked(item["куплено"])
            tick.clicked.connect(lambda on, i=item: self.mark(i, on))
            row(box, tick, None, label(mass, "head"))
            self.checks[key] = tick
            prefix = "[x] " if item["куплено"] else "[ ] "
            self.lines.append(prefix + name + " — " + mass)
        box.addStretch()
        self.scroll.setWidget(sheet)

    def mark(self, item, checked):
        self.apply(lambda db: shopping.check(db["marks"], self.day(), item, checked))

    def copy_list(self):
        text = self.day() + "\n" + "\n".join(self.lines)
        QApplication.clipboard().setText(text)
        self.status.setText("Список скопирован")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    QLocale.setDefault(QLocale(QLocale.Russian))
    try:
        window = Planner(ROOT / "menu.json")
    except Exception as error:
        QMessageBox.critical(None, "Ошибка запуска",
                             "Проверьте файлы проекта и menu.json.\n" + str(error))
        sys.exit(1)
    window.show()
    sys.exit(app.exec_())
