"""Unit tests for kocw-wayback-archiver."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from kocw_archiver.cli import main
from kocw_archiver.http_client import HttpResponse
from kocw_archiver.kocw import extract_cids, extract_kem_ids, normalize_cview_url
from kocw_archiver.state import ArchiveState
from kocw_archiver.wayback import parse_cdx_lines, save_page_now


class TestKocwParsing(unittest.TestCase):
    def test_extract_cids_deduplicates_preserving_order(self) -> None:
        html = """
        <a href="/home/cview.do?cid=6db95abd6eef84f7">A</a>
        <a href="/home/cview.do?cid=cc6a35937f642dce">B</a>
        <a href="/home/cview.do?cid=6db95abd6eef84f7">A again</a>
        """
        self.assertEqual(
            extract_cids(html),
            ["6db95abd6eef84f7", "cc6a35937f642dce"],
        )

    def test_extract_kem_ids(self) -> None:
        html = '<a href="/home/search/kemView.do?kemId=1234567">Course</a>'
        self.assertEqual(extract_kem_ids(html), ["1234567"])

    def test_normalize_cview_url(self) -> None:
        self.assertEqual(
            normalize_cview_url("6db95abd6eef84f7"),
            "http://www.kocw.net/home/cview.do?cid=6db95abd6eef84f7",
        )
        full = "http://www.kocw.net/home/cview.do?cid=6db95abd6eef84f7"
        self.assertEqual(normalize_cview_url(full), full)


class TestWayback(unittest.TestCase):
    def test_parse_cdx_lines(self) -> None:
        lines = [
            "http://www.kocw.net/home/cview.do?cid=aaaa1111bbbb2222 20250101000000",
            "http://www.kocw.net/home/cview.do?cid=cccc3333dddd4444&tab=1 20261224140626",
            "http://www.kocw.net/home/cview.do?cid=aaaa1111bbbb2222&foo=bar 20261224140700",
        ]
        report = parse_cdx_lines(lines, "www.kocw.net/home/cview.do*", "cid")
        self.assertEqual(report.total_unique_urls, 3)
        self.assertEqual(report.unique_ids, {"aaaa1111bbbb2222", "cccc3333dddd4444"})
        self.assertEqual(report.earliest_timestamp, "20250101000000")
        self.assertEqual(report.latest_timestamp, "20261224140700")
        self.assertEqual(report.by_year, {"2025": 1, "2026": 2})

    def test_save_page_now_spn2_json(self) -> None:
        mock_client = MagicMock()
        mock_client.request.return_value = HttpResponse(
            status=200,
            body=json.dumps({"url": "http://www.kocw.net/home/cview.do?cid=12345678", "job_id": "spn2-abc"}),
            headers={},
            url="https://web.archive.org/save",
        )
        res = save_page_now(
            "http://www.kocw.net/home/cview.do?cid=12345678",
            client=mock_client,
            access_key="ak",
            secret_key="sk",
        )
        self.assertTrue(res.ok)
        self.assertEqual(res.job_id, "spn2-abc")

    def test_save_page_now_content_location(self) -> None:
        mock_client = MagicMock()
        mock_client.request.return_value = HttpResponse(
            status=200,
            body="<html>saved</html>",
            headers={"content-location": "/web/20261226163542/http://www.kocw.net/home/cview.do?cid=12345678"},
            url="https://web.archive.org/save",
        )
        res = save_page_now(
            "http://www.kocw.net/home/cview.do?cid=12345678",
            client=mock_client,
        )
        self.assertTrue(res.ok)
        self.assertEqual(
            res.snapshot_url,
            "https://web.archive.org/web/20261226163542/http://www.kocw.net/home/cview.do?cid=12345678",
        )


class TestStateAndCli(unittest.TestCase):
    def test_state_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            state = ArchiveState(state_path)
            url = "http://www.kocw.net/home/cview.do?cid=6db95abd6eef84f7"
            self.assertFalse(state.is_archived(url))
            state.mark_archived(url, snapshot_url="https://web.archive.org/web/20261226/test")

            reloaded = ArchiveState(state_path)
            self.assertTrue(reloaded.is_archived(url))

    def test_cli_archive_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            url_file = Path(tmp) / "missing.txt"
            url_file.write_text("6db95abd6eef84f7\ncc6a35937f642dce\n", encoding="utf-8")
            state_file = Path(tmp) / "state.json"
            rc = main(["archive", "-i", str(url_file), "--state", str(state_file), "--dry-run"])
            self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
