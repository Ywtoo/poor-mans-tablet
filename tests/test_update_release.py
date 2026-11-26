"""Release checking: version order, asset selection and archive safety."""
import io
import json
import tarfile
import tempfile
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (puts src/ on sys.path)
import unittest

from poor_mans_tablet.core import update


def opener_for(payload):
    return lambda request, timeout: io.BytesIO(payload)


def release(tag, assets=(), draft=False, prerelease=False):
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease,
            "html_url": f"https://example.test/{tag}", "assets": list(assets)}


def asset(tag, digest="sha256:abc"):
    name = f"poor-mans-tablet-{tag}.tar.gz"
    return {"name": name, "browser_download_url": f"https://example.test/{name}",
            "digest": digest}


class VersionOrder(unittest.TestCase):
    def test_release_and_describe_versions_compare_by_base(self):
        self.assertEqual(update.version_key("v0.2.0"), (0, 2, 0))
        self.assertEqual(update.version_key("0.2.0"), (0, 2, 0))
        self.assertEqual(update.version_key("v0.1.0-6-g11eaf35-dirty"), (0, 1, 0))
        self.assertIsNone(update.version_key("unknown"))


class CheckReleases(unittest.TestCase):
    def check(self, releases, current="v0.1.0", installed=True):
        payload = json.dumps(releases).encode()
        with mock.patch.object(update, "is_installed", return_value=installed):
            return update.check_releases(
                opener=opener_for(payload), current=current, api="https://example.test")

    def test_picks_the_newest_published_release_and_its_asset(self):
        info = self.check([
            release("v0.1.0", [asset("v0.1.0")]),
            release("v0.2.0", [asset("v0.2.0")]),
            release("v0.3.0", draft=True),
            release("v0.4.0", prerelease=True),
            release("nonsense"),
        ])
        self.assertTrue(info["available"])
        self.assertTrue(info["installable"])
        self.assertEqual(info["latest"], "v0.2.0")
        self.assertEqual(info["asset_name"], "poor-mans-tablet-v0.2.0.tar.gz")
        self.assertEqual(info["digest"], "sha256:abc")

    def test_same_version_is_not_an_update(self):
        info = self.check([release("v0.1.0", [asset("v0.1.0")])])
        self.assertFalse(info["available"])
        self.assertFalse(info["installable"])

    def test_a_checkout_is_never_installable_from_here(self):
        info = self.check([release("v0.2.0", [asset("v0.2.0")])], installed=False)
        self.assertTrue(info["available"])
        self.assertFalse(info["installable"])

    def test_release_without_a_verified_asset_is_not_installable(self):
        info = self.check([release("v0.2.0", [asset("v0.2.0", digest="")])])
        self.assertTrue(info["available"])
        self.assertFalse(info["installable"])
        self.assertEqual(info["url"], "https://example.test/v0.2.0")

    def test_no_published_release_is_an_error(self):
        with self.assertRaises(update.UpdateError):
            self.check([release("v0.2.0", draft=True)])

    def test_network_failure_is_an_error(self):
        def failing(_request, timeout):
            raise update.urllib.error.URLError("offline")
        with self.assertRaises(update.UpdateError):
            update.check_releases(opener=failing, current="v0.1.0")


class ArchiveSafety(unittest.TestCase):
    def archive(self, name, payload=b"x"):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as tar:
            member = tarfile.TarInfo(name)
            member.size = len(payload)
            tar.addfile(member, io.BytesIO(payload))
        data.seek(0)
        return data

    def test_a_parent_directory_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as destination:
            with self.assertRaises(update.UpdateError):
                with tarfile.open(fileobj=self.archive("../evil"), mode="r:gz") as tar:
                    update._safe_extract(tar, Path(destination))

    def test_normal_files_extract(self):
        with tempfile.TemporaryDirectory() as destination:
            with tarfile.open(fileobj=self.archive("ok/file"), mode="r:gz") as tar:
                update._safe_extract(tar, Path(destination))
            self.assertTrue((Path(destination) / "ok" / "file").exists())


if __name__ == "__main__":
    unittest.main()
