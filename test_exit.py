from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from main import CoffeeShop, load_game, main, save_game


class ExitTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "progress.json"

    def run_menu(self, inputs, shop=None):
        shop = CoffeeShop() if shop is None else shop
        output = StringIO()
        with patch("main.SAVE_PATH", self.path):
            with patch("builtins.input", side_effect=inputs) as reader:
                with redirect_stdout(output):
                    main(shop)
        return shop, output.getvalue(), reader.call_args_list

    def test_clean_game_views_and_failed_actions_exit_without_prompt(self):
        shop, text, _ = self.run_menu([
            "1", "7", "12", "14", "16", "4", "13", "2", "0", "0",
        ])
        self.assertNotIn("Есть несохранённые изменения", text)
        self.assertEqual(shop, CoffeeShop())
        self.assertFalse(self.path.exists())

    def test_save_and_exit_writes_actual_progress(self):
        shop, text, _ = self.run_menu(["2", "1", "11", "0", "1"])
        self.assertIn("Игра сохранена", text)
        self.assertEqual(load_game(self.path), shop)

    def test_discard_does_not_overwrite_existing_save(self):
        save_game(CoffeeShop(), self.path)
        old = self.path.read_bytes()
        _, text, _ = self.run_menu(["2", "1", "0", "2"])
        self.assertIn("Есть несохранённые изменения", text)
        self.assertEqual(self.path.read_bytes(), old)

    def test_stay_and_invalid_choice_keep_playing_and_remain_dirty(self):
        _, text, _ = self.run_menu(["11", "0", "3", "12", "0", "непонятно", "0", "2"])
        self.assertEqual(text.count("Есть несохранённые изменения"), 3)
        self.assertEqual(text.count("Вы остались в игре"), 2)
        self.assertIn("Текущий заказ: Эспрессо", text)

    def test_cancelled_overwrite_keeps_game_open_and_save_unchanged(self):
        save_game(CoffeeShop(), self.path)
        old = self.path.read_bytes()
        _, text, _ = self.run_menu(["11", "0", "1", "нет", "12", "0", "2"])
        self.assertIn("Сохранение отменено", text)
        self.assertIn("Вы остались в игре", text)
        self.assertEqual(text.count("Есть несохранённые изменения"), 2)
        self.assertEqual(self.path.read_bytes(), old)

    def test_confirmed_overwrite_on_exit(self):
        save_game(CoffeeShop(), self.path)
        shop, text, _ = self.run_menu(["11", "0", "1", "да"])
        self.assertIn("Игра сохранена", text)
        self.assertEqual(load_game(self.path), shop)

    def test_write_failure_keeps_game_open_and_dirty(self):
        with patch("main.save_game", side_effect=OSError("disk full")):
            shop, text, _ = self.run_menu(["11", "0", "1", "12", "0", "2"])
        self.assertIn("Не удалось сохранить игру", text)
        self.assertEqual(text.count("Есть несохранённые изменения"), 2)
        self.assertIn("Вы остались в игре", text)
        self.assertIsNotNone(shop.current_order)
        self.assertFalse(self.path.exists())

    def test_manual_save_resets_baseline_then_new_change_marks_dirty(self):
        _, text, _ = self.run_menu(["11", "17", "0"])
        self.assertNotIn("Есть несохранённые изменения", text)
        _, text, _ = self.run_menu(["11", "17", "да", "15", "да", "0", "2"])
        self.assertEqual(text.count("Есть несохранённые изменения"), 1)

    def test_successful_load_resets_baseline_without_mutating_old_game(self):
        saved = CoffeeShop()
        saved.buy("coffee", 1)
        save_game(saved, self.path)
        original = CoffeeShop()
        original.invite_visitor()
        before = deepcopy(original)
        _, text, _ = self.run_menu(["18", "да", "0"], original)
        self.assertIn("Игра загружена", text)
        self.assertNotIn("Есть несохранённые изменения", text)
        self.assertEqual(original, before)
        _, text, _ = self.run_menu(["18", "да", "11", "0", "2"])
        self.assertIn("Есть несохранённые изменения", text)

    def test_failed_save_or_cancelled_or_failed_load_does_not_reset_baseline(self):
        with patch("main.save_game", side_effect=OSError("disk full")):
            _, text, _ = self.run_menu(["11", "17", "0", "2"])
        self.assertIn("Есть несохранённые изменения", text)
        for confirmation in ("да", "нет"):
            with self.subTest(confirmation=confirmation):
                _, text, _ = self.run_menu(["11", "18", confirmation, "0", "2"])
                self.assertIn("Есть несохранённые изменения", text)


if __name__ == "__main__":
    unittest.main()
