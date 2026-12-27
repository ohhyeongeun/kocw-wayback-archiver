//! High-speed zero-dependency Rust Wayback CDX & KOCW URL coverage analyzer for `kocw-wayback-archiver`.

use std::collections::HashSet;
use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::time::Instant;

pub fn diff_missing_urls<R1: BufRead, R2: BufRead>(
    catalog: R1,
    cdx_archived: R2,
) -> (usize, usize, Vec<String>) {
    let mut archived = HashSet::new();
    for line in cdx_archived.lines().map_while(Result::ok) {
        let u = line.trim();
        if !u.is_empty() && !u.starts_with('#') {
            let url_col = u.split_whitespace().nth(2).unwrap_or(u);
            archived.insert(url_col.to_string());
        }
    }
    let mut total_catalog = 0usize;
    let mut missing = Vec::new();
    let mut seen = HashSet::new();
    for line in catalog.lines().map_while(Result::ok) {
        let u = line.trim();
        if u.is_empty() || u.starts_with('#') || !seen.insert(u.to_string()) {
            continue;
        }
        total_catalog += 1;
        if !archived.contains(u) {
            missing.push(u.to_string());
        }
    }
    (total_catalog, archived.len(), missing)
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.len() < 2 {
        eprintln!("Usage: kocw-archiver-rs <catalog_urls.txt> <cdx_archived.txt>");
        std::process::exit(1);
    }
    let t0 = Instant::now();
    let f1 = BufReader::new(File::open(&args[0]).expect("open catalog"));
    let f2 = BufReader::new(File::open(&args[1]).expect("open cdx"));
    let (total, arch, missing) = diff_missing_urls(f1, f2);
    let dt = t0.elapsed().as_secs_f64();
    println!(
        "kocw-archiver-rs: checked {total} catalog URLs against {arch} CDX entries in {dt:.4}s ({:.0} urls/s) -> {} missing",
        (total + arch) as f64 / dt.max(1e-6),
        missing.len()
    );
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    #[test]
    fn test_diff_missing_urls() {
        let cat = "http://www.kocw.net/home/cview.do?cid=1\nhttp://www.kocw.net/home/cview.do?cid=2\nhttp://www.kocw.net/home/cview.do?cid=2\n";
        let cdx = "net,kocw)/home/cview.do?cid=1 20260101 http://www.kocw.net/home/cview.do?cid=1 text/html 200\n";
        let (total, arch, missing) = diff_missing_urls(Cursor::new(cat), Cursor::new(cdx));
        assert_eq!(total, 2);
        assert_eq!(arch, 1);
        assert_eq!(missing, vec!["http://www.kocw.net/home/cview.do?cid=2"]);
    }
}
