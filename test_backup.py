from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from main import CoffeeShop, backup_path, load_game, main, save_game


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "progress.json"
        self.backup = backup_path(self.path)

    def versions(self):
        shop = CoffeeShop()
        save_game(shop, self.path)
        first = deepcopy(shop)
        shop.buy("coffee", 1)
        save_game(shop, self.path, overwrite=True)
        return first, shop

    def menu(self, shop, inputs):
        output = StringIO()
        with patch("main.SAVE_PATH", self.path):
            with patch("builtins.input", side_effect=inputs):
                with redirect_stdout(output):
                    main(shop)
        return output.getvalue()

    def test_backup_is_previous_valid_version_and_rotates(self):
        first, second = self.versions()
        self.assertEqual(load_game(self.backup), first)
        self.assertEqual(load_game(self.path), second)
        previous = deepcopy(second)
        second.invite_visitor()
        save_game(second, self.path, overwrite=True)
        self.assertEqual(load_game(self.backup), previous)
        self.assertEqual(load_game(self.path), second)

    def test_first_save_does_not_create_backup(self):
        save_game(CoffeeShop(), self.path)
        self.assertFalse(self.backup.exists())

    def test_corrupt_primary_does_not_replace_valid_backup(self):
        first, shop = self.versions()
        before = self.backup.read_bytes()
        for bad in (b"broken", b"\xff", b'{"version": 999, "state": {}}'):
            with self.subTest(bad=bad):
                self.path.write_bytes(bad)
                save_game(shop, self.path, overwrite=True)
                self.assertEqual(self.backup.read_bytes(), before)
                self.assertEqual(load_game(self.backup), first)
                self.assertEqual(load_game(self.path), shop)

    def test_refused_overwrite_and_failed_write_keep_both_files(self):
        _, shop = self.versions()
        original = (self.path.read_bytes(), self.backup.read_bytes())
        shop.invite_visitor()
        with self.assertRaises(FileExistsError):
            save_game(shop, self.path)
        with patch("main.json.dump", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                save_game(shop, self.path, overwrite=True)
        self.assertEqual((self.path.read_bytes(), self.backup.read_bytes()), original)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_primary_replace_failure_rolls_back_existing_backup(self):
        _, shop = self.versions()
        original = (self.path.read_bytes(), self.backup.read_bytes())
        shop.invite_visitor()
        real_replace = os.replace

        def fail_primary(source, destination):
            if Path(destination) == self.path:
                raise OSError("primary replacement failed")
            return real_replace(source, destination)

        with patch("main.os.replace", side_effect=fail_primary):
            with self.assertRaises(OSError):
                save_game(shop, self.path, overwrite=True)
        self.assertEqual((self.path.read_bytes(), self.backup.read_bytes()), original)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_failed_first_backup_replacement_preserves_primary(self):
        save_game(CoffeeShop(), self.path)
        old = self.path.read_bytes()
        with patch("main.os.replace", side_effect=OSError("denied")):
            with self.assertRaises(OSError):
                save_game(CoffeeShop(), self.path, overwrite=True)
        self.assertEqual(self.path.read_bytes(), old)
        self.assertFalse(self.backup.exists())

    def test_failed_rollback_retains_old_backup_in_recovery_file(self):
        _, shop = self.versions()
        old_primary, old_backup = self.path.read_bytes(), self.backup.read_bytes()
        real_replace = os.replace
        calls = 0

        def fail_after_backup(source, destination):
            nonlocal calls
            calls += 1
            if calls > 1:
                raise OSError("disk unavailable")
            return real_replace(source, destination)

        with patch("main.os.replace", side_effect=fail_after_backup):
            with self.assertRaisesRegex(OSError, "Прежняя копия сохранена"):
                save_game(shop, self.path, overwrite=True)
        self.assertEqual(self.path.read_bytes(), old_primary)
        recovery_files = list(self.path.parent.glob("*.tmp"))
        self.assertEqual(len(recovery_files), 1)
        self.assertEqual(recovery_files[0].read_bytes(), old_backup)

    def test_menu_cancel_preserves_both_files_and_game(self):
        _, shop = self.versions()
        original = (self.path.read_bytes(), self.backup.read_bytes())
        before = deepcopy(shop)
        text = self.menu(shop, ["17", "нет", "19", "нет", "0"])
        self.assertIn("Загрузка отменена", text)
        self.assertEqual(shop, before)
        self.assertEqual((self.path.read_bytes(), self.backup.read_bytes()), original)

    def test_backup_load_is_clean_and_never_replaces_primary(self):
        first, shop = self.versions()
        original = (self.path.read_bytes(), self.backup.read_bytes())
        text = self.menu(shop, ["19", "да", "1", "0"])
        self.assertIn("Игра загружена", text)
        self.assertIn("Бюджет: 3000 руб.", text)
        self.assertNotIn("Есть несохранённые изменения", text)
        self.assertEqual((self.path.read_bytes(), self.backup.read_bytes()), original)
        self.assertEqual(load_game(self.backup), first)
        text = self.menu(shop, ["19", "да", "11", "0", "2"])
        self.assertIn("Есть несохранённые изменения", text)

    def test_missing_or_corrupt_backup_does_not_replace_live_game(self):
        shop = CoffeeShop()
        before = deepcopy(shop)
        for content in (None, b"bad JSON"):
            if content is not None:
                self.backup.write_bytes(content)
            text = self.menu(shop, ["19", "да", "0"])
            self.assertIn("Текущая игра не изменена", text)
            self.assertEqual(shop, before)


if __name__ == "__main__":
    unittest.main()
