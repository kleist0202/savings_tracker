import sys
import json
import os
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTreeWidget, QTreeWidgetItem, QHeaderView,
    QDialog, QFormLayout, QLineEdit, QDateEdit,
    QMessageBox, QDoubleSpinBox, QComboBox
)
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QFont, QColor, QBrush

DATA_FILE = os.path.join(os.path.dirname(__file__), "savings.json")

COL_NAME = 0
COL_AMOUNT = 1
COL_DELTA = 2

CURRENCIES = ["PLN", "EUR"]


class EntryDialog(QDialog):
    def __init__(self, parent=None, entry=None, prefill_date=None):
        super().__init__(parent)
        self.setWindowTitle("Dodaj wpis" if entry is None else "Edytuj wpis")
        self.setMinimumWidth(360)

        layout = QFormLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        if entry:
            self.date_edit.setDate(QDate.fromString(entry["date"], "yyyy-MM-dd"))
        elif prefill_date:
            self.date_edit.setDate(QDate.fromString(prefill_date, "yyyy-MM-dd"))
        else:
            self.date_edit.setDate(QDate.currentDate())

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("np. Lokata PKO, Konto ING...")
        if entry:
            self.name_edit.setText(entry["name"])

        self.currency_combo = QComboBox()
        self.currency_combo.addItems(CURRENCIES)
        current_currency = entry.get("currency", "PLN") if entry else "PLN"
        self.currency_combo.setCurrentText(current_currency)
        self.currency_combo.currentTextChanged.connect(self._update_suffix)

        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(-9_999_999, 9_999_999)
        self.amount_spin.setDecimals(2)
        self.amount_spin.setSingleStep(100)
        if entry:
            self.amount_spin.setValue(entry["amount"])
        self._update_suffix(current_currency)

        layout.addRow("Data:", self.date_edit)
        layout.addRow("Źródło:", self.name_edit)
        layout.addRow("Waluta:", self.currency_combo)
        layout.addRow("Kwota:", self.amount_spin)

        btn_row = QHBoxLayout()
        ok_btn = QPushButton("Zapisz")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("Anuluj")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        layout.addRow(btn_row)

    def _update_suffix(self, currency):
        suffix = " zł" if currency == "PLN" else " €"
        self.amount_spin.setSuffix(suffix)

    def get_entry(self):
        return {
            "date": self.date_edit.date().toString("yyyy-MM-dd"),
            "name": self.name_edit.text().strip() or "Bez nazwy",
            "currency": self.currency_combo.currentText(),
            "amount": self.amount_spin.value(),
        }


class RateDialog(QDialog):
    def __init__(self, parent=None, prefill_date=None, current_rate=None):
        super().__init__(parent)
        self.setWindowTitle("Kurs EUR / PLN")
        self.setMinimumWidth(320)

        layout = QFormLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        if prefill_date:
            self.date_edit.setDate(QDate.fromString(prefill_date, "yyyy-MM-dd"))
        else:
            self.date_edit.setDate(QDate.currentDate())

        self.rate_spin = QDoubleSpinBox()
        self.rate_spin.setRange(0.01, 99.99)
        self.rate_spin.setDecimals(4)
        self.rate_spin.setSuffix(" zł/EUR")
        self.rate_spin.setSingleStep(0.01)
        self.rate_spin.setValue(current_rate if current_rate else 4.25)

        layout.addRow("Dzień:", self.date_edit)
        layout.addRow("Kurs EUR:", self.rate_spin)

        btn_row = QHBoxLayout()
        ok_btn = QPushButton("Ustaw")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("Anuluj")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        layout.addRow(btn_row)

    def get_values(self):
        return self.date_edit.date().toString("yyyy-MM-dd"), self.rate_spin.value()


class CopyDayDialog(QDialog):
    def __init__(self, parent=None, available_dates=None):
        super().__init__(parent)
        self.setWindowTitle("Kopiuj dzień")
        self.setMinimumWidth(320)

        layout = QFormLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        self.src_combo = QComboBox()
        if available_dates:
            for d in sorted(available_dates, reverse=True):
                self.src_combo.addItem(d)
        self.src_combo.currentTextChanged.connect(self._update_target)

        self.dst_edit = QDateEdit()
        self.dst_edit.setCalendarPopup(True)
        self.dst_edit.setDisplayFormat("yyyy-MM-dd")
        self._update_target(self.src_combo.currentText())

        layout.addRow("Źródłowy dzień:", self.src_combo)
        layout.addRow("Docelowy dzień:", self.dst_edit)

        btn_row = QHBoxLayout()
        ok_btn = QPushButton("Kopiuj")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("Anuluj")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        layout.addRow(btn_row)

    def _update_target(self, src_text):
        if not src_text:
            return
        self.dst_edit.setDate(QDate.fromString(src_text, "yyyy-MM-dd").addDays(1))

    def get_values(self):
        return self.src_combo.currentText(), self.dst_edit.date().toString("yyyy-MM-dd")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Oszczędności")
        self.setMinimumSize(620, 520)
        self.entries = []
        self.rates: dict[str, float] = {}  # date -> EUR/PLN rate
        self._build_ui()
        self._load()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(10)
        root.setContentsMargins(16, 16, 16, 16)

        toolbar = QHBoxLayout()
        self.add_btn = QPushButton("+ Dodaj")
        self.edit_btn = QPushButton("Edytuj")
        self.del_btn = QPushButton("Usuń")
        self.copy_btn = QPushButton("Kopiuj dzień →")
        self.rate_btn = QPushButton("Kurs EUR")
        self.save_btn = QPushButton("Zapisz")
        for btn in (self.add_btn, self.edit_btn, self.del_btn, self.copy_btn, self.rate_btn, self.save_btn):
            btn.setFixedHeight(32)
            toolbar.addWidget(btn)
        toolbar.addStretch()
        root.addLayout(toolbar)

        self.add_btn.clicked.connect(self._add_entry)
        self.edit_btn.clicked.connect(self._edit_entry)
        self.del_btn.clicked.connect(self._delete_entry)
        self.copy_btn.clicked.connect(self._copy_day)
        self.rate_btn.clicked.connect(self._set_rate)
        self.save_btn.clicked.connect(self._save)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["Źródło / Data", "Kwota", "Zmiana"])
        self.tree.header().setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(COL_AMOUNT, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.header().setSectionResizeMode(COL_DELTA, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.setAlternatingRowColors(False)
        self.tree.itemDoubleClicked.connect(self._edit_entry)
        root.addWidget(self.tree)

    # ------------------------------------------------------------------
    def _to_pln(self, amount: float, currency: str, date_key: str) -> float | None:
        if currency == "PLN":
            return amount
        rate = self.rates.get(date_key)
        if rate is None:
            return None
        return amount * rate

    def _day_total_pln(self, date_key: str, day_entries: list) -> tuple[float, bool]:
        total = 0.0
        missing = False
        for e in day_entries:
            pln = self._to_pln(e["amount"], e.get("currency", "PLN"), date_key)
            if pln is None:
                missing = True
            else:
                total += pln
        return total, missing

    def _refresh_tree(self):
        self.tree.clear()

        by_date: dict[str, list[dict]] = {}
        for e in self.entries:
            by_date.setdefault(e["date"], []).append(e)

        sorted_dates = sorted(by_date.keys())
        # Pre-compute totals for delta calculation
        totals: dict[str, float] = {}
        for d in sorted_dates:
            total, _ = self._day_total_pln(d, by_date[d])
            totals[d] = total

        header_font = QFont()
        header_font.setBold(True)
        header_font.setPointSize(10)

        day_bg = QBrush(QColor("#ddeeff"))
        eur_color = QBrush(QColor("#7b5ea7"))
        warn_color = QBrush(QColor("#e67e22"))

        for i, date_key in enumerate(reversed(sorted_dates)):
            day_entries = by_date[date_key]
            rate = self.rates.get(date_key)
            day_total_pln, missing_rate = self._day_total_pln(date_key, day_entries)

            rate_info = f"  (kurs EUR: {rate:.4f} zł)" if rate else ("  (brak kursu EUR!)" if any(e.get("currency") == "EUR" for e in day_entries) else "")
            header_text = date_key + rate_info

            date_item = QTreeWidgetItem()
            date_item.setText(COL_NAME, header_text)
            sum_text = f"{day_total_pln:,.2f} zł" + (" + EUR?" if missing_rate else "")
            date_item.setText(COL_AMOUNT, sum_text)
            date_item.setFont(COL_NAME, header_font)
            date_item.setFont(COL_AMOUNT, header_font)
            date_item.setFont(COL_DELTA, header_font)
            for col in (COL_NAME, COL_AMOUNT, COL_DELTA):
                date_item.setBackground(col, day_bg)
            fg = QBrush(QColor("#27ae60") if day_total_pln >= 0 else QColor("#c0392b"))
            date_item.setForeground(COL_AMOUNT, fg)
            date_item.setData(COL_NAME, Qt.ItemDataRole.UserRole, None)

            # Delta vs previous (chronologically earlier) date
            date_idx = sorted_dates.index(date_key)
            if date_idx > 0:
                prev_date = sorted_dates[date_idx - 1]
                delta = day_total_pln - totals[prev_date]
                sign = "+" if delta >= 0 else ""
                arrow = "↑" if delta > 0 else ("↓" if delta < 0 else "→")
                date_item.setText(COL_DELTA, f"{sign}{delta:,.2f} zł {arrow}")
                delta_color = QColor("#27ae60") if delta > 0 else (QColor("#c0392b") if delta < 0 else QColor("#888888"))
                date_item.setForeground(COL_DELTA, QBrush(delta_color))

            for entry in day_entries:
                currency = entry.get("currency", "PLN")
                child = QTreeWidgetItem()
                child.setText(COL_NAME, f"  {entry['name']}")
                child.setData(COL_NAME, Qt.ItemDataRole.UserRole, entry)

                if currency == "PLN":
                    child.setText(COL_AMOUNT, f"{entry['amount']:,.2f} zł")
                    if entry["amount"] < 0:
                        child.setForeground(COL_AMOUNT, QBrush(QColor("#c0392b")))
                else:
                    pln = self._to_pln(entry["amount"], currency, date_key)
                    if pln is not None:
                        child.setText(COL_AMOUNT, f"{entry['amount']:,.2f} € → {pln:,.2f} zł")
                    else:
                        child.setText(COL_AMOUNT, f"{entry['amount']:,.2f} € (brak kursu)")
                        child.setForeground(COL_AMOUNT, warn_color)
                    child.setForeground(COL_NAME, eur_color)

                date_item.addChild(child)

            self.tree.addTopLevelItem(date_item)
            date_item.setExpanded(True)

    def _selected_entry(self):
        items = self.tree.selectedItems()
        if not items:
            return None
        return items[0].data(COL_NAME, Qt.ItemDataRole.UserRole)

    def _selected_date(self):
        items = self.tree.selectedItems()
        if not items:
            return None
        item = items[0]
        entry = item.data(COL_NAME, Qt.ItemDataRole.UserRole)
        if entry is None:
            # header — extract date (before any rate info)
            return item.text(COL_NAME).split("  ")[0]
        return entry["date"]

    # ------------------------------------------------------------------
    def _add_entry(self):
        prefill = self._selected_date()
        dlg = EntryDialog(self, prefill_date=prefill)
        if dlg.exec():
            self.entries.append(dlg.get_entry())
            self._refresh_tree()

    def _edit_entry(self, item=None, col=None):
        entry = self._selected_entry()
        if entry is None:
            return
        dlg = EntryDialog(self, entry=entry)
        if dlg.exec():
            idx = self.entries.index(entry)
            self.entries[idx] = dlg.get_entry()
            self._refresh_tree()

    def _delete_entry(self):
        entry = self._selected_entry()
        if entry is None:
            QMessageBox.information(self, "Brak wyboru", "Zaznacz konkretny wpis (nie nagłówek dnia).")
            return
        reply = QMessageBox.question(
            self, "Usuń", f"Usunąć '{entry['name']}' ({entry['date']})?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.entries.remove(entry)
            self._refresh_tree()

    def _copy_day(self):
        dates = sorted({e["date"] for e in self.entries})
        if not dates:
            QMessageBox.information(self, "Brak danych", "Brak dni do skopiowania.")
            return
        dlg = CopyDayDialog(self, available_dates=dates)
        if not dlg.exec():
            return
        src, dst = dlg.get_values()
        src_entries = [e for e in self.entries if e["date"] == src]
        for e in src_entries:
            self.entries.append({**e, "date": dst})
        if src in self.rates and dst not in self.rates:
            self.rates[dst] = self.rates[src]
        self._refresh_tree()
        QMessageBox.information(
            self, "Skopiowano",
            f"Skopiowano {len(src_entries)} wpis(ów) z {src} → {dst}.\n"
            "Zaznacz wpis i kliknij Edytuj aby zmienić kwotę."
        )

    def _set_rate(self):
        prefill = self._selected_date()
        current = self.rates.get(prefill) if prefill else None
        dlg = RateDialog(self, prefill_date=prefill, current_rate=current)
        if dlg.exec():
            date, rate = dlg.get_values()
            self.rates[date] = rate
            self._refresh_tree()
            self.statusBar().showMessage(f"Kurs EUR dla {date}: {rate:.4f} zł", 3000)

    # ------------------------------------------------------------------
    def _save(self):
        data = {"entries": self.entries, "rates": self.rates}
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.statusBar().showMessage(f"Zapisano {len(self.entries)} wpisów → {DATA_FILE}", 3000)

    def _load(self):
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            # backward compat: old format was a plain list
            if isinstance(data, list):
                self.entries = data
                self.rates = {}
            else:
                self.entries = data.get("entries", [])
                self.rates = data.get("rates", {})
        self._refresh_tree()

    def closeEvent(self, event):
        reply = QMessageBox.question(
            self, "Wyjście", "Zapisać przed wyjściem?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._save()
            event.accept()
        elif reply == QMessageBox.StandardButton.No:
            event.accept()
        else:
            event.ignore()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
