"""Zero-JS CSP-hardened KOCW Wayback archival coverage HTML dashboard."""

from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Iterable, Mapping


def render_coverage_html(
    courses: Iterable[Mapping[str, object]],
    title: str = "KOCW Wayback 아카이빙 현황 대시보드",
) -> str:
    items = list(courses)
    counts = {"archived": 0, "missing": 0, "failed": 0}
    for it in items:
        st = str(it.get("status", "missing")).lower()
        if st in counts:
            counts[st] += 1
    pct = (counts["archived"] / len(items) * 100.0) if items else 0.0
    rows = "".join(
        f"<tr class='st-{escape(str(it.get('status', 'missing')).lower())}'>"
        f"<td><span class='tag st-{escape(str(it.get('status', 'missing')).lower())}'>"
        f"{escape(str(it.get('status', 'missing')).upper())}</span></td>"
        f"<td class='mono'>{escape(str(it.get('cid', '-')))}</td>"
        f"<td>{escape(str(it.get('title', '')))}</td>"
        f"<td class='mono'>{escape(str(it.get('url', '')))}</td></tr>"
        for it in items
    )
    return (
        "<!doctype html><html lang='ko'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'\">"
        f"<title>{escape(title)}</title><style>"
        ":root{--bg:#f4f7fb;--sf:#fff;--soft:#eef3fa;--ink:#111827;--mute:#5b6b88;--line:#d8e1ef;--ok:#16a34a;--warn:#d97706;--bad:#dc2626;--acc:#2563eb}"
        "@media(prefers-color-scheme:dark){:root{--bg:#0b1020;--sf:#121a2e;--soft:#192440;--ink:#e8eefc;--mute:#94a3c4;--line:#253456;--ok:#22c55e;--warn:#fbbf24;--bad:#f87171;--acc:#4f8cff}}"
        "*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 system-ui,'Noto Sans KR',sans-serif}"
        "main{max-width:1080px;margin:0 auto;padding:28px 20px 64px}"
        ".hero,.panel{background:var(--sf);border:1px solid var(--line);border-radius:14px;padding:18px 22px;margin-bottom:16px}"
        "h1{margin:0;font-size:21px}.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:14px}"
        ".kpi{background:var(--soft);border:1px solid var(--line);border-radius:10px;padding:10px 14px}"
        ".kpi span{display:block;font-size:12px;color:var(--mute)}.kpi b{font-size:20px}"
        "table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left}"
        "th{color:var(--mute);font-size:12px}.mono{font-family:ui-monospace,Consolas,monospace;font-size:12px}"
        ".tag{padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700}"
        ".tag.st-archived{background:rgba(22,163,74,.14);color:var(--ok)}.tag.st-missing{background:rgba(217,119,6,.15);color:var(--warn)}.tag.st-failed{background:rgba(220,38,38,.14);color:var(--bad)}"
        "</style></head><body><main>"
        f"<header class='hero'><h1>{escape(title)}</h1>"
        "<div class='kpis'>"
        f"<div class='kpi'><span>전체 강좌</span><b>{len(items):,}</b></div>"
        f"<div class='kpi'><span>아카이빙 완료</span><b>{counts['archived']:,} ({pct:.1f}%)</b></div>"
        f"<div class='kpi'><span>미보존 (Missing)</span><b>{counts['missing']:,}</b></div>"
        f"<div class='kpi'><span>실패 (Failed)</span><b>{counts['failed']:,}</b></div>"
        "</div></header>"
        "<section class='panel'><table><thead><tr><th>상태</th><th>CID</th><th>강좌명</th><th>URL</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></section></main></body></html>"
    )


def write_coverage_html(courses: Iterable[Mapping[str, object]], output: str | Path) -> Path:
    p = Path(output)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_coverage_html(courses), encoding="utf-8")
    return p
