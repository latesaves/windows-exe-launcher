import os
import shlex
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest import mock

import steam

HADES = ("PROTON_REMOTE_DEBUG_CMD=\"'/home/user/Downloads/Hades II Early Access Plus 14 "
         "Trainer Updated 2024.10.19.exe'\" PRESSURE_VESSEL_FILESYSTEMS_RW="
         "\"/home/user/Downloads\" %command%")
EXE = "/home/user/Downloads/Hades II Early Access Plus 14 Trainer Updated 2024.10.19.exe"


class Options(unittest.TestCase):
    def test_known_working_string(self):
        self.assertEqual(steam.set_program("", EXE), HADES)
        self.assertEqual(steam.get_program(HADES), EXE)
        self.assertEqual(steam.set_program(HADES, EXE), HADES)
        self.assertEqual(steam.set_program(HADES, ""), "")

    def test_keeps_other_options(self):
        for old in ("gamescope -W 3840 -f -- %command%", "PROTON_ENABLE_HDR=1 %command% -dx11"):
            new = steam.set_program(old, EXE)
            self.assertTrue(new.endswith(old))
            self.assertEqual(steam.set_program(new, ""), old)
        self.assertTrue(steam.set_program("-dx11", EXE).endswith("%command% -dx11"))

    def test_keeps_other_folders(self):
        new = steam.set_program('PRESSURE_VESSEL_FILESYSTEMS_RW="/mnt/a" %command%', EXE)
        self.assertIn('"/mnt/a:/home/user/Downloads"', new)
        self.assertIn('RW="/mnt/a:/x"', steam.set_program(new, "/x/t.exe"))

    def test_shell_and_proton_see_the_real_path(self):
        for path in (EXE, "/tmp/a b/Assassin's Creed (v1) & co.exe", '/tmp/x"y/$HOME `id` \\ !.exe'):
            options = steam.set_program("", path)
            code = "import os;print(os.environ['PROTON_REMOTE_DEBUG_CMD']);print(os.environ['PRESSURE_VESSEL_FILESYSTEMS_RW'])"
            command = options.replace("%command%", f"python3 -c {shlex.quote(code)}")
            out = subprocess.check_output(["/bin/sh", "-c", command], text=True).splitlines()
            self.assertEqual(shlex.split(out[0]), [path])
            self.assertEqual(out[1], os.path.dirname(path))
            self.assertEqual(steam.get_program(options), path)


class Vdf(unittest.TestCase):
    BASE = ('"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
            '\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t\t"1"\n\t\t\t\t\t{\n\t\t\t\t\t\t"LastPlayed"\t\t"5"\n'
            '\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n\t"apps"\n\t{\n\t\t"1"\n\t\t{\n\t\t}\n\t}\n}\n')

    def test_insert_replace_and_new_app(self):
        for appid in ("1", "2"):
            text = steam.replace_options(self.BASE, appid, HADES)
            self.assertEqual(steam.options_in(text, appid), HADES)
            again = steam.replace_options(text, appid, 'a \\ "b"')
            self.assertEqual(steam.options_in(again, appid), 'a \\ "b"')
            self.assertEqual(steam.replace_options(again, appid, HADES), text)

    def test_truncated_file_is_refused(self):
        with self.assertRaises(steam.SteamError):
            steam.replace_options(self.BASE[:-3], "2", HADES)


class Processes(unittest.TestCase):
    def test_exited_steam_is_not_running(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = shutil.copy(shutil.which("sleep"), os.path.join(folder, "steam"))
            process = subprocess.Popen([exe, "30"])
            proc = steam.Path("/proc") / str(process.pid)
            with mock.patch.object(steam.Path, "glob", return_value=[proc]):
                time.sleep(0.1)
                self.assertTrue(steam.steam_running())
                process.kill()
                time.sleep(0.1)  # now a zombie: not waited for yet
                self.assertTrue(proc.exists())
                self.assertFalse(steam.steam_running())
            process.wait()


if __name__ == "__main__":
    unittest.main()
