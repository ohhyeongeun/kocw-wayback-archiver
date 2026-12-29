//! High-speed zero-dependency Rust Wayback CDX & KOCW URL coverage analyzer for `kocw-wayback-archiver`.

use std::collections::HashSet;
use std::env;
use std::fs::File;
use std::io::{self, BufRead, BufReader};
use std::time::Instant;

pub fn diff_missing_urls<R1: BufRead, R2: BufRead>(
    catalog: R1,
    cdx_archived: R2,
) -> io::Result<(usize, usize, Vec<String>)> {
    let mut archived = HashSet::new();
    for line in cdx_archived.lines() {
        let line = line?;
        let u = line.trim();
        if !u.is_empty() && !u.starts_with('#') {
            let cols: Vec<&str> = u.split_whitespace().collect();
            let url_col = match cols.as_slice() {
                [single] => *single,
                [original, _timestamp] => *original,
                [_, _, original, ..] => *original,
                [] => continue,
            };
            archived.insert(url_col.to_string());
        }
    }
    let mut total_catalog = 0usize;
    let mut missing = Vec::new();
    let mut seen = HashSet::new();
    for line in catalog.lines() {
        let line = line?;
        let u = line.trim();
        if u.is_empty() || u.starts_with('#') || !seen.insert(u.to_string()) {
            continue;
        }
        total_catalog += 1;
        if !archived.contains(u) {
            missing.push(u.to_string());
        }
    }
    Ok((total_catalog, archived.len(), missing))
}

fn main() -> io::Result<()> {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.len() < 2 {
        eprintln!("Usage: kocw-archiver-rs <catalog_urls.txt> <cdx_archived.txt>");
        std::process::exit(1);
    }
    let t0 = Instant::now();
    let f1 = BufReader::new(File::open(&args[0])?);
    let f2 = BufReader::new(File::open(&args[1])?);
    let (total, arch, missing) = diff_missing_urls(f1, f2)?;
    let dt = t0.elapsed().as_secs_f64();
    println!(
        "kocw-archiver-rs: checked {total} catalog URLs against {arch} CDX entries in {dt:.4}s ({:.0} urls/s) -> {} missing",
        (total + arch) as f64 / dt.max(1e-6),
        missing.len()
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    #[test]
    fn test_diff_missing_urls() {
        let cat = "http://www.kocw.net/home/cview.do?cid=1\nhttp://www.kocw.net/home/cview.do?cid=2\nhttp://www.kocw.net/home/cview.do?cid=2\n";
        let cdx = "net,kocw)/home/cview.do?cid=1 20260101 http://www.kocw.net/home/cview.do?cid=1 text/html 200\n";
        let (total, arch, missing) = diff_missing_urls(Cursor::new(cat), Cursor::new(cdx)).unwrap();
        assert_eq!(total, 2);
        assert_eq!(arch, 1);
        assert_eq!(missing, vec!["http://www.kocw.net/home/cview.do?cid=2"]);
    }

    #[test]
    fn test_diff_missing_urls_1col_and_2col_cdx() {
        let cat = "http://a.example/1\nhttp://b.example/2\nhttp://c.example/3\nhttp://d.example/4\n";
        let cdx = concat!(
            "http://a.example/1\n",
            "http://b.example/2 20260101000000\n",
            "example,c)/3 20260101 http://c.example/3 text/html 200\n",
        );
        let (total, arch, missing) = diff_missing_urls(Cursor::new(cat), Cursor::new(cdx)).unwrap();
        assert_eq!(total, 4);
        assert_eq!(arch, 3);
        assert_eq!(missing, vec!["http://d.example/4"]);
    }

    #[test]
    fn test_diff_missing_urls_propagates_utf8_error() {
        let bad_utf8: &[u8] = b"http://a.example/1\n\xff\xfe\n";
        assert!(diff_missing_urls(Cursor::new(bad_utf8), Cursor::new("")).is_err());
        assert!(diff_missing_urls(Cursor::new(""), Cursor::new(bad_utf8)).is_err());
    }
}
