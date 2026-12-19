"""Tests that exercise validation, storage and the manager against a throw-away settings folder."""

import os
import shutil
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

os.environ["RITIKTHEME_BACKEND"] = "dummy"


def make_png(path, rgb=(1, 2, 3)):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + bytes(rgb) * 2 for _ in range(2))
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        os.environ["RITIKTHEME_HOME"] = os.path.join(self.tmp, "home")
        self.pics = Path(self.tmp) / "pics folder"  # a space on purpose
        self.pics.mkdir()
        self.day = self.pics / "day.png"
        self.night = self.pics / "night.png"
        make_png(self.day)
        make_png(self.night, (9, 9, 9))


class Validation(Base):
    def test_good_path_and_quotes_and_tilde(self):
        from ritiktheme import validators

        self.assertEqual(validators.resolve_image_path(str(self.day)), self.day.resolve())
        self.assertEqual(validators.resolve_image_path(f'"{self.day}"'), self.day.resolve())
        self.assertEqual(validators.resolve_image_path(f"'{self.day}'"), self.day.resolve())
        self.assertEqual(validators.resolve_image_path(self.day.as_uri()), self.day.resolve())

    def test_not_found_is_sweet(self):
        from ritiktheme import validators
        from ritiktheme.errors import UserError

        with self.assertRaises(UserError) as ctx:
            validators.resolve_image_path(str(self.pics / "ghost.png"))
        self.assertIn("couldn't find", ctx.exception.message)
        self.assertIn("add some other wallpaper", ctx.exception.hint)

    def test_folder_empty_wrongtype_and_fake_image(self):
        from ritiktheme import validators
        from ritiktheme.errors import UserError

        txt = self.pics / "notes.txt"
        txt.write_text("hello")
        fake = self.pics / "fake.png"
        fake.write_text("i am not a png")
        empty = self.pics / "empty.png"
        empty.write_bytes(b"")
        for bad in ("", str(self.pics), str(txt), str(fake), str(empty)):
            with self.subTest(bad=bad):
                with self.assertRaises(UserError):
                    validators.resolve_image_path(bad)


class Manager(Base):
    def test_add_copy_remove_and_edit(self):
        from ritiktheme import manager, store
        from ritiktheme.errors import UserError

        cfg = store.load()
        a = manager.add_entry(cfg, self.day, 6 * 60 + 30, "Day")
        b = manager.add_entry(cfg, self.night, 18 * 60 + 30, "")
        self.assertEqual(b.name, "night")
        self.assertTrue(Path(a.path).is_file())
        self.assertNotEqual(a.path, str(self.day))

        # the stored copy survives the original being deleted / moved
        self.day.unlink()
        self.assertTrue(Path(a.path).is_file())

        # reload from disk
        cfg2 = store.load()
        self.assertEqual([e.name for e in manager.entries_in_order(cfg2)], ["Day", "night"])

        with self.assertRaises(UserError):  # same minute
            manager.add_entry(cfg2, self.night, 6 * 60 + 30)
        with self.assertRaises(UserError):
            manager.find(cfg2, "7")
        self.assertEqual(manager.find(cfg2, "1").name, "Day")

        manager.set_time(cfg2, manager.find(cfg2, "2"), 20 * 60)
        self.assertEqual(store.load().entries[1].start, 20 * 60)

        manager.remove_entry(cfg2, manager.find(cfg2, "1"))
        self.assertFalse(Path(a.path).exists())
        self.assertEqual(len(store.load().entries), 1)

    def test_corrupt_config_is_recovered(self):
        from ritiktheme import paths, store

        paths.config_file().write_text("{ definitely not json", encoding="utf-8")
        cfg = store.load()
        self.assertEqual(cfg.entries, [])
        self.assertTrue(Path(str(paths.config_file()) + ".bad").exists())


class ApplyNow(Base):
    def test_apply_now_uses_correct_entry(self):
        from datetime import datetime

        from ritiktheme import daemon, manager, paths, store

        cfg = store.load()
        manager.add_entry(cfg, self.day, 6 * 60 + 30, "Day")
        manager.add_entry(cfg, self.night, 18 * 60 + 30, "Night")
        shown = daemon.apply_now(cfg, datetime(2026, 12, 19, 16, 2))
        self.assertEqual(shown.name, "Day")
        self.assertEqual((paths.config_dir() / "current_wallpaper.txt").read_text(), shown.path)
        shown = daemon.apply_now(cfg, datetime(2026, 12, 19, 18, 30))
        self.assertEqual(shown.name, "Night")
        shown = daemon.apply_now(cfg, datetime(2026, 12, 19, 2, 0))
        self.assertEqual(shown.name, "Night")


class CLI(Base):
    def test_cli_add_list_errors(self):
        from ritiktheme import cli

        self.assertEqual(cli.main(["add", str(self.day), "--at", "6:30 AM"]), 0)
        self.assertEqual(cli.main(["add", str(self.night), "--at", "6:30 PM", "--name", "Night"]), 0)
        self.assertEqual(cli.main(["add", str(self.pics / "nope.png"), "--at", "7 AM"]), 1)
        self.assertEqual(cli.main(["add", str(self.night), "--at", "6:30"]), 1)
        self.assertEqual(cli.main(["add", str(self.night), "--at", "6:30 am"]), 1)  # duplicate time
        self.assertEqual(cli.main(["list"]), 0)
        self.assertEqual(cli.main(["time", "2", "7:45 PM"]), 0)
        self.assertEqual(cli.main(["remove", "9"]), 1)
        self.assertEqual(cli.main(["remove", "2"]), 0)
        self.assertEqual(cli.main(["doctor"]), 0)


if __name__ == "__main__":
    unittest.main()
