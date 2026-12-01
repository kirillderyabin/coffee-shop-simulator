import json
import shutil
import subprocess
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from main import CoffeeShop, load_game, main, save_game, start_game


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "progress.json"

    def saved_game(self):
        shop = CoffeeShop()
        shop.buy("coffee", 2)
        shop.buy_missing("latte", 3)
        shop.invite_visitor()
        shop.serve_order()
        shop.invite_visitor()
        save_game(shop, self.path)
        return shop

    def run_start(self, answers):
        output = StringIO()
        with patch("main.SAVE_PATH", self.path):
            with patch("builtins.input", side_effect=answers) as reader:
                with redirect_stdout(output):
                    result = start_game()
        return result, output.getvalue(), reader.call_count

    def run_main(self, answers):
        output = StringIO()
        with patch("main.SAVE_PATH", self.path):
            with patch("builtins.input", side_effect=answers):
                with redirect_stdout(output):
                    main()
        return output.getvalue()

    def test_no_save_starts_new_without_prompt_or_creating_file(self):
        shop, _, calls = self.run_start([])
        self.assertEqual(shop, CoffeeShop())
        self.assertEqual(calls, 0)
        self.assertFalse(self.path.exists())
        self.assertNotIn("Найдено сохранение", self.run_main(["0"]))

    def test_continue_restores_full_state_and_keeps_file(self):
        expected = self.saved_game()
        old = self.path.read_bytes()
        shop, text, calls = self.run_start(["1"])
        self.assertEqual(shop, expected)
        self.assertIn("Сохранённая игра продолжена", text)
        self.assertEqual(calls, 1)
        self.assertEqual(self.path.read_bytes(), old)

    def test_new_game_keeps_existing_save(self):
        self.saved_game()
        old = self.path.read_bytes()
        shop, _, _ = self.run_start(["2"])
        self.assertEqual(shop, CoffeeShop())
        self.assertEqual(self.path.read_bytes(), old)
        self.assertNotIn("Есть несохранённые изменения", self.run_main(["2", "0"]))

    def test_invalid_answer_repeats_choice(self):
        self.saved_game()
        shop, text, calls = self.run_start(["", "wrong", "2"])
        self.assertEqual(shop, CoffeeShop())
        self.assertEqual(calls, 3)
        self.assertEqual(text.count("Выберите 1 или 2"), 2)

    def test_bad_save_starts_new_and_preserves_original_bytes(self):
        for content in (b"broken", b"\xff", json.dumps({"version": 2, "state": {}}).encode()):
            with self.subTest(content=content):
                self.path.write_bytes(content)
                shop, text, _ = self.run_start(["1"])
                self.assertEqual(shop, CoffeeShop())
                self.assertIn("Не удалось продолжить игру", text)
                self.assertEqual(self.path.read_bytes(), content)

    def test_unreadable_file_starts_new(self):
        self.saved_game()
        old = self.path.read_bytes()
        with patch("main.load_game", side_effect=PermissionError("access denied")):
            shop, text, _ = self.run_start(["1"])
        self.assertEqual(shop, CoffeeShop())
        self.assertIn("Не удалось продолжить игру", text)
        self.assertEqual(self.path.read_bytes(), old)

    def test_continued_game_is_clean_until_changed(self):
        self.saved_game()
        text = self.run_main(["1", "12", "14", "16", "0"])
        self.assertNotIn("Есть несохранённые изменения", text)
        text = self.run_main(["1", "13", "0", "2"])
        self.assertIn("Заказ выполнен! Получено: 400 руб.", text)
        self.assertIn("Есть несохранённые изменения", text)

    def test_manual_save_still_requires_overwrite_confirmation(self):
        self.saved_game()
        old = self.path.read_bytes()
        text = self.run_main(["2", "17", "нет", "0"])
        self.assertIn("Сохранение отменено", text)
        self.assertEqual(self.path.read_bytes(), old)

    def test_manual_load_remains_available_after_new_game(self):
        expected = self.saved_game()
        text = self.run_main(["2", "18", "да", "12", "0"])
        self.assertIn("Игра загружена", text)
        self.assertIn("Текущий заказ: Латте, чашек: 2", text)
        self.assertNotIn("Есть несохранённые изменения", text)
        self.assertEqual(load_game(self.path), expected)

    def test_eof_during_startup_leaves_save_alone(self):
        self.saved_game()
        old = self.path.read_bytes()
        text = self.run_main(EOFError())
        self.assertIn("Запуск отменён", text)
        self.assertEqual(self.path.read_bytes(), old)

    def test_normal_script_launch_in_isolated_directory(self):
        script = Path(self.directory.name) / "main.py"
        shutil.copyfile(Path(__file__).with_name("main.py"), script)
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(script)], input="0\n",
            capture_output=True, encoding="utf-8", cwd=self.directory.name, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Добро пожаловать", result.stdout)
        self.assertIn("До встречи", result.stdout)
        self.assertNotIn("Найдено сохранение", result.stdout)
        self.assertFalse((script.parent / "saves").exists())


if __name__ == "__main__":
    unittest.main()
