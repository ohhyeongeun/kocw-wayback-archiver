# KOCW Wayback Archiver

**KOCW (Korea Open CourseWare, http://www.kocw.net) 강의 페이지의 Wayback Machine 아카이브 현황을 점검하고, 누락된 페이지를 자동으로 백업하는 오픈소스 Python CLI 도구입니다.**

An open-source, zero-dependency Python CLI tool for auditing Internet Archive Wayback Machine coverage of KOCW (Korea Open CourseWare) course pages and politely archiving missing URLs.

---

## 주요 기능 (Features)

- **Zero External Dependencies:** Python 3.10+ 표준 라이브러리만으로 동작합니다.
- **KOCW 강의 URL 탐색 (`discover`):** KOCW 메인/목록 페이지에서 `cid` / `kemId` 기반 강의 URL을 추출합니다.
- **Wayback Machine 현황 조회 (`cdx`):** Wayback Machine CDX API로 이미 아카이브된 고유 강의 ID와 연도별 수집 통계를 조회합니다. (503/429 자동 백오프 재시도 포함)
- **누락 페이지 자동 대조 (`diff`):** 현재 KOCW 페이지와 Wayback Machine 인덱스를 비교해 빠진 강의 URL만 `.txt` 또는 Google Sheets 호환 `.csv`로 출력합니다.
- **이어받기 지원 아카이빙 (`archive`):** Save Page Now (SPN / SPN2 API)로 누락 페이지를 예의 있는 속도 제한(기본 12초 간격)으로 제출하며, 중단 시에도 상태 파일(`.kocw_archiver_state.json`)을 통해 이어서 실행할 수 있습니다.

---

## 설치 (Installation)

```bash
git clone https://github.com/ohhyeongeun/kocw-wayback-archiver.git
cd kocw-wayback-archiver
pip install -e .
```

설치 없이 바로 실행할 수도 있습니다:

```bash
PYTHONPATH=src python -m kocw_archiver --help
```

---

## 사용법 (Usage)

### 1. Wayback Machine 기존 아카이브 현황 조회

```bash
kocw-archiver cdx --save-ids archived_cids.txt
```

### 2. 누락된 강의 페이지 찾기

```bash
# CDX를 직접 조회해 메인 페이지 기준 누락 강의 찾기
kocw-archiver diff -o missing.csv

# 미리 저장해 둔 archived_cids.txt로 빠르게 오프라인 대조하기
kocw-archiver diff --archived-ids-file archived_cids.txt -o missing.txt
```

### 3. 누락 페이지 Wayback Machine에 백업하기

```bash
# 먼저 대상 목록 확인 (Dry-run)
kocw-archiver archive -i missing.txt --dry-run

# 실제 제출 (기본 12초 간격, 중단 후 재실행 시 이미 완료된 URL 자동 건너뜀)
kocw-archiver archive -i missing.txt --delay 12
```

#### Internet Archive SPN2 API 키 사용 (권장)
대량 백업 시 [Internet Archive S3 API Keys](https://archive.org/account/s3.php)를 환경 변수로 설정하면 공식 SPN2 API 인증을 통해 더 안정적으로 제출할 수 있습니다.

```bash
# PowerShell
$env:IA_ACCESS_KEY="your_access_key"
$env:IA_SECRET_KEY="your_secret_key"
kocw-archiver archive -i missing.txt --delay 8
```

```bash
# bash / zsh
export IA_ACCESS_KEY="your_access_key"
export IA_SECRET_KEY="your_secret_key"
kocw-archiver archive -i missing.txt --delay 8
```

> **대규모 목록 백업 팁:** 수천 건 이상의 URL은 `kocw-archiver diff -o missing.csv`로 추출한 뒤, Wayback Machine이 공식 지원하는 **Google Sheets 일괄 저장 기능**에 업로드하는 것도 좋은 방법입니다.

---

## 한계 및 주의사항 (Limitations & Ethics)

- **동영상 스트리밍 미포함:** Wayback Machine은 HTML·텍스트·이미지 중심의 웹 아카이브이므로, 각 대학 미디어 서버에서 스트리밍되는 강의 동영상 파일 자체는 저장되지 않을 수 있습니다.
- **서버 부하 준수 (Polite Crawling):** KOCW 및 Internet Archive 서버에 과도한 부하를 주지 않도록 `--delay` 값을 충분히 유지해 주세요.

---

## 테스트 (Testing)

```bash
python -m unittest discover -s tests -v
```

---

## 기여 (Contributing)

버그 리포트, KOCW 카테고리/검색 페이지 탐색기 확장, 테스트 추가 등 모든 기여를 환영합니다. 자세한 내용은 [CONTRIBUTING.md](CONTRIBUTING.md)를 참고해 주세요.

## 라이선스 (License)

MIT License — 자세한 내용은 [LICENSE](LICENSE)를 참고하세요.
