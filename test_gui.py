from copy import deepcopy
import tkinter as tk
import unittest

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


if __name__ == "__main__":
    unittest.main()
