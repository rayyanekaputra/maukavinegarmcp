import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tests import _env  # noqa: F401

from maukavinegarmcp import detect


def make_vinegar(root: Path, versions=("version-aaa",)) -> Path:
    data = root / "vinegar"
    (data / "kombucha-1" / "bin").mkdir(parents=True)
    (data / "kombucha-1" / "bin" / "wine").write_text("")
    (data / "kombucha").symlink_to("kombucha-1")
    (data / "prefixes" / "studio").mkdir(parents=True)
    for v in versions:
        (data / "versions" / v).mkdir(parents=True)
        (data / "versions" / v / "StudioMCP.exe").write_text("")
    return data


class StudioCmdline(unittest.TestCase):
    def test_windows_argv0(self):
        self.assertTrue(detect.is_studio_cmdline(b"C:\\Program Files\\Roblox\\RobloxStudioBeta.exe\0-ide\0"))

    def test_unix_argv0(self):
        self.assertTrue(detect.is_studio_cmdline(b"/x/versions/v/RobloxStudioBeta.exe\0"))

    def test_mention_in_args_is_not_studio(self):
        self.assertFalse(detect.is_studio_cmdline(b"/usr/bin/zsh\0-c\0pgrep RobloxStudioBeta.exe\0"))


class StudioEnv(unittest.TestCase):
    def test_finds_everything(self):
        with TemporaryDirectory() as d:
            data = make_vinegar(Path(d))
            env = detect.studio_env(detect.Install("vinegar", "custom", None, str(data), data))
            self.assertTrue(env.ok, env.problems)
            self.assertEqual(env.studio_version, "version-aaa")

    def test_newest_version_by_mtime(self):
        import os
        with TemporaryDirectory() as d:
            data = make_vinegar(Path(d), ("version-zzz", "version-aaa"))
            os.utime(data / "versions/version-zzz/StudioMCP.exe", (1, 1))  # zzz sorts last but is older
            env = detect.studio_env(detect.Install("vinegar", "custom", None, str(data), data))
            self.assertEqual(env.studio_version, "version-aaa")

    def test_missing_exe_is_a_problem(self):
        with TemporaryDirectory() as d:
            data = make_vinegar(Path(d), ())
            env = detect.studio_env(detect.Install("vinegar", "custom", None, str(data), data))
            self.assertFalse(env.ok)
            self.assertIn("StudioMCP.exe", " ".join(env.problems))

    def test_flatpak_launch_uses_vinegar_wine(self):
        with TemporaryDirectory() as d:
            data = make_vinegar(Path(d))
            env = detect.studio_env(detect.Install("vinegar", "flatpak (system)", "1", "org.vinegarhq.Vinegar", data))
            cmd = env.launch_cmd(["--stdio"])
            self.assertEqual(cmd[:2], ["flatpak", "run"])
            self.assertIn(f"--command={data}/kombucha/bin/wine", cmd)
            self.assertEqual(cmd[-1], "--stdio")


if __name__ == "__main__":
    unittest.main()


class NativeDetectTest(unittest.TestCase):
    """detection must never execute vinegar: it's a gtk app and opens a window."""

    def _native(self, root: Path, metainfo: str | None):
        import os
        from unittest import mock
        bindir = root / "bin"
        bindir.mkdir()
        marker = root / "ran"
        fake = bindir / "vinegar"
        fake.write_text(f"#!/bin/sh\ntouch {marker}\necho 9.9.9\n")
        fake.chmod(0o755)
        if metainfo is not None:
            (root / "share/metainfo").mkdir(parents=True)
            (root / "share/metainfo/org.vinegarhq.Vinegar.metainfo.xml").write_text(metainfo)
        with mock.patch.dict(os.environ, {"PATH": str(bindir)}), \
                mock.patch.object(detect, "_package_version", return_value=None):
            found = detect._native_installs()
        return found, marker

    def test_never_runs_the_binary(self):
        with TemporaryDirectory() as t:
            found, marker = self._native(Path(t), None)
            self.assertFalse(marker.exists(), "detection executed vinegar")
            self.assertEqual([i.app for i in found], ["vinegar"])

    def test_version_from_metainfo(self):
        xml = ('<component><releases><release version="1.9.4" date="2026-06-24"/>'
               '<release version="1.9.3"/></releases></component>')
        with TemporaryDirectory() as t:
            found, marker = self._native(Path(t), xml)
            self.assertFalse(marker.exists())
            self.assertEqual(found[0].version, "1.9.4")
            self.assertEqual(found[0].kind, "native")

    def test_bad_metainfo_is_unknown(self):
        with TemporaryDirectory() as t:
            self.assertIsNone(detect._metainfo_version(Path(t) / "bin/vinegar", "org.nope.Nope"))
