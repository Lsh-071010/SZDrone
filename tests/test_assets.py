from hashlib import sha256
from io import BytesIO, TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from assets import check_file, download


class AssetTests(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dest = Path(d.name) / "model.bin"
        self.digest = sha256(b"sample").hexdigest()

    def test_download_then_reuse(self):
        with patch("assets.urlopen", return_value=BytesIO(b"sample")) as fetch:
            for _ in range(2):
                download("https://example.com/model", self.dest, self.digest, 10)
            fetch.assert_called_once()
            self.assertTrue(check_file(self.dest, self.digest))

    def test_invalid_content_removed(self):
        for payload in (b"wrong", b"too many bytes"):
            with (
                patch("assets.urlopen", return_value=BytesIO(payload)),
                self.assertRaises(ValueError),
            ):
                download("https://example.com/model", self.dest, self.digest, 10)
            self.assertEqual(list(self.dest.parent.iterdir()), [])

    def test_download_on_legacy_windows_stdout(self):
        with (
            TextIOWrapper(BytesIO(), encoding="cp1252", errors="strict") as output,
            patch("sys.stdout", output),
            patch("assets.urlopen", return_value=BytesIO(b"sample")),
        ):
            download("https://example.com/model", self.dest, self.digest, 10)
            self.assertTrue(check_file(self.dest, self.digest))

    def test_existing_file_unchanged(self):
        self.dest.write_bytes(b"another model")
        with self.assertRaises(ValueError):
            download("https://example.com/model", self.dest, self.digest, 100)
        self.assertEqual(self.dest.read_bytes(), b"another model")
