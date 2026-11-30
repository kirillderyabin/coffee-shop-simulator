import json
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from main import CoffeeShop, load_game, main, save_game


class SaveTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "saves" / "progress.json"

    def progressed_game(self):
        shop = CoffeeShop()
        shop.buy("coffee", 2)
        shop.buy_missing("latte", 4)
        shop.invite_visitor()
        shop.serve_order()
        shop.invite_visitor()
        shop.decline_order()
        shop.invite_visitor()
        return shop

    def menu(self, shop, inputs):
        output = StringIO()
        answers = iter(inputs)

        def answer(prompt):
            if prompt == "Действие при выходе (1/2/3): ":
                return "2"
            return next(answers)

        with patch("main.SAVE_PATH", self.path):
            with patch("builtins.input", side_effect=answer):
                with redirect_stdout(output):
                    main(shop)
        return output.getvalue()

    def test_full_roundtrip_and_continued_sale(self):
        original = self.progressed_game()
        before = deepcopy(original)
        save_game(original, self.path)
        self.assertEqual(original, before)
        self.assertIn("Эспрессо", self.path.read_text(encoding="utf-8"))
        restored = load_game(self.path)
        self.assertEqual(restored, original)
        restored.serve_order()
        original.serve_order()
        self.assertEqual(restored, original)
        self.assertEqual(restored.receipts[-1].number, 2)
        self.assertEqual(restored.invite_visitor().drink, "espresso")
        restored.stock["coffee"] = 0
        self.assertNotEqual(restored.stock, original.stock)

    def test_new_game_roundtrip(self):
        save_game(CoffeeShop(), self.path)
        self.assertEqual(load_game(self.path), CoffeeShop())

    def test_invalid_data_is_rejected_without_changing_live_game(self):
        shop = self.progressed_game()
        before = deepcopy(shop)
        save_game(shop, self.path)
        valid = json.loads(self.path.read_text(encoding="utf-8"))
        cases = []
        for key, value in (("budget", -1), ("budget", True), ("revenue", 1.5),
                           ("visitors_invited", 0), ("purchase_expenses", -1)):
            data = deepcopy(valid)
            data["state"][key] = value
            cases.append(data)
        for key, value in (("stock", {"coffee": -1, "milk": 0}),
                           ("stock", {"coffee": 0}), ("sales", {}),
                           ("receipts", []), ("current_order", {"drink": "unknown", "quantity": 1}),
                           ("current_order", {"drink": "latte", "quantity": True})):
            data = deepcopy(valid)
            data["state"][key] = value
            cases.append(data)
        for version in (2, True):
            data = deepcopy(valid)
            data["version"] = version
            cases.append(data)
        data = deepcopy(valid)
        data["state"]["receipts"][0]["unit_price"] = 999
        cases.append(data)
        cases.extend([[], {"version": 1, "state": {}}, None])
        for data in cases:
            with self.subTest(data=data):
                self.path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_game(self.path)
                self.assertEqual(shop, before)

    def test_missing_corrupt_and_invalid_utf8(self):
        with self.assertRaises(FileNotFoundError):
            load_game(self.path)
        self.path.parent.mkdir()
        for content in (b"{broken", b"\xff\xfe"):
            self.path.write_bytes(content)
            with self.assertRaisesRegex(ValueError, "повреждён"):
                load_game(self.path)

    def test_overwrite_requires_opt_in_and_failed_replace_preserves_old_file(self):
        save_game(CoffeeShop(), self.path)
        old = self.path.read_bytes()
        shop = self.progressed_game()
        with self.assertRaises(FileExistsError):
            save_game(shop, self.path)
        self.assertEqual(self.path.read_bytes(), old)
        with patch("main.os.replace", side_effect=OSError("disk error")):
            with self.assertRaises(OSError):
                save_game(shop, self.path, overwrite=True)
        self.assertEqual(self.path.read_bytes(), old)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])
        save_game(shop, self.path, overwrite=True)
        self.assertEqual(load_game(self.path), shop)

    def test_invalid_state_cannot_overwrite_good_save(self):
        save_game(CoffeeShop(), self.path)
        old = self.path.read_bytes()
        shop = CoffeeShop(budget=-1)
        with self.assertRaises(ValueError):
            save_game(shop, self.path, overwrite=True)
        self.assertEqual(self.path.read_bytes(), old)

    def test_failed_write_preserves_old_save_and_removes_temporary_file(self):
        save_game(CoffeeShop(), self.path)
        old = self.path.read_bytes()
        with patch("main.json.dump", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                save_game(self.progressed_game(), self.path, overwrite=True)
        self.assertEqual(self.path.read_bytes(), old)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_menu_confirmed_overwrite(self):
        save_game(CoffeeShop(), self.path)
        shop = self.progressed_game()
        text = self.menu(shop, ["17", "да", "0"])
        self.assertIn("Игра сохранена", text)
        self.assertEqual(load_game(self.path), shop)

    def test_menu_cancellation_preserves_game_and_file(self):
        save_game(CoffeeShop(), self.path)
        old = self.path.read_bytes()
        shop = self.progressed_game()
        before = deepcopy(shop)
        text = self.menu(shop, ["17", "нет", "18", "нет", "0"])
        self.assertIn("Сохранение отменено", text)
        self.assertIn("Загрузка отменена", text)
        self.assertEqual(shop, before)
        self.assertEqual(self.path.read_bytes(), old)

    def test_menu_successful_save_load_and_continuation(self):
        shop = self.progressed_game()
        text = self.menu(shop, ["17", "13", "18", "да", "13", "0"])
        self.assertIn("Игра сохранена", text)
        self.assertIn("Игра загружена", text)
        # Загрузка вернула активный заказ; его продажа не удвоила сохранённую выручку.
        self.assertIn("Получено: 540 руб.", text)
        saved = load_game(self.path)
        self.assertEqual(saved.revenue, 120)
        self.assertIsNotNone(saved.current_order)

    def test_failed_menu_load_keeps_current_game(self):
        for content in (None, "not JSON", json.dumps({"version": 9, "state": {}})):
            with self.subTest(content=content):
                if content is not None:
                    self.path.parent.mkdir(exist_ok=True)
                    self.path.write_text(content, encoding="utf-8")
                shop = self.progressed_game()
                before = deepcopy(shop)
                text = self.menu(shop, ["18", "да", "1", "0"])
                self.assertIn("Текущая игра не изменена", text)
                self.assertEqual(shop, before)


if __name__ == "__main__":
    unittest.main()
