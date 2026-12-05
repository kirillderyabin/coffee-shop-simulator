from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch

from gui import CoffeeShopApp
from main import CoffeeShop


class GuiTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Графический дисплей Tk недоступен: {error}")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def test_initial_labels_and_purchase_buttons(self):
        app = CoffeeShopApp(self.root)
        self.assertEqual(app.budget_text.get(), "3 000 ₽")
        self.assertEqual(app.stock_text["coffee"].get(), "0 г")
        self.assertEqual(app.stock_text["milk"].get(), "0 мл")
        app.buy_buttons["coffee"].invoke()
        app.buy_buttons["milk"].invoke()
        self.root.update_idletasks()
        self.assertEqual(app.budget_text.get(), "2 600 ₽")
        self.assertEqual(app.stock_text["coffee"].get(), "250 г")
        self.assertEqual(app.stock_text["milk"].get(), "1000 мл")
        self.assertEqual(app.shop.purchase_expenses, 400)

    def test_insufficient_money_shows_error_without_state_change(self):
        shop = CoffeeShop(budget=99)
        app = CoffeeShopApp(self.root, shop)
        before = deepcopy(shop)
        app.buy_buttons["milk"].invoke()
        self.assertIn("Недостаточно денег", app.message_text.get())
        self.assertEqual(shop, before)
        self.assertEqual(app.budget_text.get(), "99 ₽")
        self.assertEqual(app.stock_text["milk"].get(), "0 мл")

    def test_exact_budget_then_failed_second_click(self):
        app = CoffeeShopApp(self.root, CoffeeShop(budget=300))
        app.buy_buttons["coffee"].invoke()
        self.assertEqual(app.budget_text.get(), "0 ₽")
        before = deepcopy(app.shop)
        app.buy_buttons["coffee"].invoke()
        self.assertEqual(app.shop, before)
        self.assertIn("Недостаточно денег", app.message_text.get())

    def test_real_window_opens_updates_and_closes(self):
        app = CoffeeShopApp(self.root)
        self.root.deiconify()
        self.root.update()
        self.assertTrue(self.root.winfo_viewable())
        self.assertLessEqual(
            app.message_label.winfo_rooty() + app.message_label.winfo_height(),
            self.root.winfo_rooty() + self.root.winfo_height(),
        )
        app.buy_buttons["coffee"].invoke()
        self.root.update()
        self.assertEqual(app.budget_text.get(), "2 700 ₽")
        self.root.after(20, self.root.quit)
        self.root.mainloop()
        # tearDown через addCleanup закрывает настоящее окно.

    def test_save_on_window_close_and_continue_order(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "progress.json"
            first_window = tk.Toplevel(self.root)
            app = CoffeeShopApp(first_window, save_path=path)
            app.invite_button.invoke()
            app.serve_button.invoke()
            self.assertIn("Недостаточно кофе", app.message_text.get())
            self.assertIsNotNone(app.shop.current_order)
            app.buy_buttons["coffee"].invoke()
            app.serve_button.invoke()
            app.serve_button.invoke()
            self.assertEqual(app.shop.stock["coffee"], 232)
            self.assertEqual(app.budget_text.get(), "2 820 ₽")
            self.assertIn("Выручка 120 ₽", app.sales_text.get())
            self.assertEqual(len(app.receipts.get_children()), 1)
            app.invite_button.invoke()
            expected = deepcopy(app.shop)
            with patch("gui.messagebox.askyesnocancel", return_value=True) as save_on_exit:
                first_window.tk.call(first_window.protocol("WM_DELETE_WINDOW"))
            save_on_exit.assert_called_once()
            self.assertFalse(first_window.winfo_exists())
            self.assertTrue(path.is_file())
            restored_root = tk.Toplevel(self.root)
            restored = CoffeeShopApp(restored_root, save_path=path)
            with patch("gui.messagebox.askyesno", return_value=True):
                restored.offer_continue()
            self.assertEqual(restored.shop, expected)
            self.assertIn("Латте", restored.order_text.get())
            self.assertEqual(len(restored.receipts.get_children()), 1)
            restored.buy_buttons["milk"].invoke()
            restored.serve_button.invoke()
            self.assertEqual(restored.shop.revenue, 520)
            self.assertEqual(restored.budget_text.get(), "3 120 ₽")
            self.assertEqual(restored.stock_text["coffee"].get(), "196 г")
            self.assertEqual(restored.stock_text["milk"].get(), "600 мл")
            rows = [restored.receipts.item(row, "values") for row in restored.receipts.get_children()]
            self.assertEqual(rows, [
                ("1", "Эспрессо", "1", "120 ₽", "120 ₽"),
                ("2", "Латте", "2", "200 ₽", "400 ₽"),
            ])
            with patch("gui.messagebox.askyesno", return_value=True):
                self.assertTrue(restored.save())
                restored.load(backup=True)
            self.assertEqual(restored.shop, expected)
            self.assertEqual(len(restored.receipts.get_children()), 1)
            with patch("gui.messagebox.askyesnocancel") as question:
                restored.close()
                question.assert_not_called()

    def test_practice_and_decline_leave_sales_unchanged(self):
        app = CoffeeShopApp(self.root)
        app.invite_button.invoke()
        order = app.shop.current_order
        app.recipe.current(1)
        app.quantity.set("abc")
        app.prepare_button.invoke()
        self.assertIn("целое", app.message_text.get())
        app.quantity.set("2")
        with patch("gui.messagebox.askyesno", return_value=False):
            app.supply_button.invoke()
            app.decline_button.invoke()
        self.assertEqual(app.shop.budget, 3000)
        with patch("gui.messagebox.askyesno", return_value=True):
            app.supply_button.invoke()
            app.prepare_button.invoke()
            self.assertEqual(app.shop.current_order, order)
            self.assertEqual(app.shop.stock, {"coffee": 214, "milk": 600})
            app.decline_button.invoke()
        self.assertIsNone(app.shop.current_order)
        self.assertEqual(app.shop.receipts, [])
        self.assertEqual(app.shop.revenue, 0)

    def test_cancel_or_failed_save_and_load_keep_progress(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "progress.json"
            path.write_text("invalid", encoding="utf-8")
            app = CoffeeShopApp(self.root, save_path=path)
            app.invite_button.invoke()
            before = deepcopy(app.shop)
            with patch("gui.messagebox.askyesno", return_value=True):
                app.load()
            self.assertIn("Не удалось загрузить", app.message_text.get())
            with patch("gui.messagebox.askyesnocancel", return_value=None):
                app.close()
            with patch("gui.messagebox.askyesnocancel", return_value=True):
                with patch("gui.messagebox.askyesno", return_value=False):
                    app.close()
                with patch("gui.messagebox.askyesno", return_value=True), patch(
                    "gui.save_game", side_effect=OSError("ошибка записи")
                ):
                    app.close()
            self.assertEqual(app.shop, before)
            self.assertNotEqual(app.shop, app.saved_shop)
            self.assertTrue(self.root.winfo_exists())
            self.assertEqual(path.read_text(encoding="utf-8"), "invalid")


if __name__ == "__main__":
    unittest.main()
