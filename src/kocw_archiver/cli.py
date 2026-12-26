"""Command-line interface for kocw-wayback-archiver."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

from kocw_archiver import __version__
from kocw_archiver.kocw import (
    KOCW_INDEX_URL,
    discover_from_urls,
    normalize_cview_url,
)
from kocw_archiver.state import ArchiveState
from kocw_archiver.wayback import fetch_cdx_coverage, save_page_now


def _cmd_discover(args: argparse.Namespace) -> int:
    source_urls = args.url or [KOCW_INDEX_URL]
    discovered = discover_from_urls(source_urls, delay_seconds=args.delay)
    urls = discovered.cview_urls()
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(urls) + ("\n" if urls else ""), encoding="utf-8")
        print(f"Saved {len(urls)} course URLs to {out}")
    else:
        for u in urls:
            print(u)
    return 0


def _cmd_cdx(args: argparse.Namespace) -> int:
    report = fetch_cdx_coverage(
        url_pattern=args.pattern,
        param_name=args.param,
    )
    summary = report.to_summary_dict()
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"Pattern          : {report.url_pattern}")
        print(f"Total unique URLs: {report.total_unique_urls:,}")
        print(f"Unique {report.param_name:<10}: {len(report.unique_ids):,}")
        print(f"Date range       : {report.earliest_timestamp} ~ {report.latest_timestamp}")
        print(f"By year          : {report.by_year}")
    if args.save_ids:
        out = Path(args.save_ids)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(sorted(report.unique_ids)) + "\n", encoding="utf-8")
        print(f"Saved {len(report.unique_ids):,} archived IDs to {out}")
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    source_urls = args.url or [KOCW_INDEX_URL]
    discovered = discover_from_urls(source_urls, delay_seconds=args.delay)

    if args.archived_ids_file:
        archived_ids = {
            line.strip()
            for line in Path(args.archived_ids_file).read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
    else:
        report = fetch_cdx_coverage(
            url_pattern="www.kocw.net/home/cview.do*",
            param_name="cid",
        )
        archived_ids = report.unique_ids

    missing_cids = [cid for cid in discovered.cids if cid not in archived_ids]
    missing_urls = [normalize_cview_url(cid) for cid in missing_cids]

    print(
        f"Discovered: {len(discovered.cids)} | "
        f"Already archived: {len(discovered.cids) - len(missing_cids)} | "
        f"Missing: {len(missing_cids)}"
    )

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.suffix.lower() == ".csv":
            with out.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["URL"])
                for u in missing_urls:
                    writer.writerow([u])
        else:
            out.write_text(
                "\n".join(missing_urls) + ("\n" if missing_urls else ""),
                encoding="utf-8",
            )
        print(f"Wrote {len(missing_urls)} missing URLs to {out}")
    else:
        for u in missing_urls:
            print(u)
    return 0


def _cmd_archive(args: argparse.Namespace) -> int:
    targets: list[str] = []
    if args.input:
        for line in Path(args.input).read_text(encoding="utf-8").splitlines():
            clean = line.strip()
            if clean and not clean.startswith("#") and clean.lower() != "url":
                targets.append(normalize_cview_url(clean))
    if args.url:
        for u in args.url:
            targets.append(normalize_cview_url(u))

    # Deduplicate preserving order
    targets = list(dict.fromkeys(targets))
    if not targets:
        print("No target URLs provided. Use --input <file> or --url <url>.", file=sys.stderr)
        return 2

    state = ArchiveState(Path(args.state))
    pending = [u for u in targets if args.force or not state.is_archived(u)]
    if args.limit is not None:
        pending = pending[: args.limit]

    print(
        f"Total targets: {len(targets)} | "
        f"Skipped (already in state): {len(targets) - len(pending)} | "
        f"Queued: {len(pending)}"
    )

    if args.dry_run:
        for u in pending:
            print(f"[DRY-RUN] Would archive: {u}")
        return 0

    succeeded = 0
    failed = 0
    for idx, url in enumerate(pending, start=1):
        print(f"[{idx}/{len(pending)}] Archiving {url} ...", flush=True)
        res = save_page_now(
            url,
            capture_outlinks=args.outlinks,
        )
        if res.ok:
            succeeded += 1
            state.mark_archived(
                url,
                snapshot_url=res.snapshot_url,
                job_id=res.job_id,
                message=res.message,
            )
            detail = res.snapshot_url or res.job_id or res.message
            print(f"  OK: {detail}", flush=True)
        else:
            failed += 1
            state.mark_failed(url, message=res.message)
            print(f"  FAILED: {res.message}", flush=True)

        if idx < len(pending) and args.delay > 0:
            time.sleep(args.delay)

    print(f"Finished. Succeeded: {succeeded}, Failed: {failed}")
    return 0 if failed == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kocw-archiver",
        description="Discover missing KOCW course pages and archive them to the Wayback Machine.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_disc = sub.add_parser("discover", help="Discover KOCW course URLs from live pages.")
    p_disc.add_argument("--url", action="append", help="KOCW page URL(s) to scan (default: KOCW index).")
    p_disc.add_argument("--delay", type=float, default=1.0, help="Delay between requests in seconds.")
    p_disc.add_argument("-o", "--output", help="Write discovered URLs to a file.")
    p_disc.set_defaults(func=_cmd_discover)

    p_cdx = sub.add_parser("cdx", help="Inspect existing Wayback Machine coverage via CDX API.")
    p_cdx.add_argument("--pattern", default="www.kocw.net/home/cview.do*", help="CDX URL pattern.")
    p_cdx.add_argument("--param", default="cid", help="Query parameter to deduplicate (default: cid).")
    p_cdx.add_argument("--save-ids", help="Save unique archived IDs to a text file for offline diffing.")
    p_cdx.add_argument("--json", action="store_true", help="Output summary as JSON.")
    p_cdx.set_defaults(func=_cmd_cdx)

    p_diff = sub.add_parser("diff", help="Find live KOCW courses missing from Wayback Machine.")
    p_diff.add_argument("--url", action="append", help="KOCW page URL(s) to scan (default: KOCW index).")
    p_diff.add_argument("--archived-ids-file", help="Use a cached ID list from `cdx --save-ids`.")
    p_diff.add_argument("--delay", type=float, default=1.0, help="Delay between KOCW requests in seconds.")
    p_diff.add_argument("-o", "--output", help="Write missing URLs to .txt or .csv (Google Sheets compatible).")
    p_diff.set_defaults(func=_cmd_diff)

    p_arch = sub.add_parser("archive", help="Submit missing URLs to Wayback Machine Save Page Now.")
    p_arch.add_argument("-i", "--input", help="Text/CSV file containing KOCW URLs or bare cids.")
    p_arch.add_argument("--url", action="append", help="Single KOCW URL or cid to archive.")
    p_arch.add_argument("--state", default=".kocw_archiver_state.json", help="Resumable state JSON file.")
    p_arch.add_argument("--delay", type=float, default=12.0, help="Polite delay between SPN submissions (seconds).")
    p_arch.add_argument("--limit", type=int, help="Maximum number of URLs to submit in this run.")
    p_arch.add_argument("--outlinks", action="store_true", help="Request Wayback Machine to capture outlinks.")
    p_arch.add_argument("--force", action="store_true", help="Re-archive URLs even if recorded in state.")
    p_arch.add_argument("--dry-run", action="store_true", help="Preview queued URLs without submitting.")
    p_arch.set_defaults(func=_cmd_archive)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
