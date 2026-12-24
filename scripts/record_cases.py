"""새 보고서가 형식에 맞고 지난 사례와 겹치지 않는지 확인합니다.

사용법:
  python scripts/record_cases.py          # 확인만 합니다
  python scripts/record_cases.py --save   # 통과하면 data/used-cases.csv 에 기록합니다

마지막에 GitHub에 올릴 파일의 SHA를 보여 줍니다. 올린 뒤 GitHub의 SHA와 같아야 합니다.
"""

import argparse
import csv
import hashlib
import re
import sys
from datetime import datetime

from send_report import KST, PARTS, PLATFORM_URLS, REPORT, ROOT, SECTIONS, check_report, report_date, split_by

USED = ROOT / "data" / "used-cases.csv"
FIELDS = ["date", "platform", "url", "case"]


def post_id(url: str) -> str:
    """주소가 조금 달라도 같은 게시물이면 같은 값이 나오게 합니다."""
    found = re.match(r"https://(?:x|www\.threads|www\.reddit)\.com/.*?/(?:status|article|post|comments)/([\w-]+)", url)
    return found.group(1) if found else url.split("?")[0].rstrip("/")


def cited_posts(text: str) -> list:
    """사례마다 (a) 항목에 적힌 원문 주소를 모읍니다. 원문을 소개한 다른 글의 주소는 뺍니다."""
    today = report_date(text).isoformat()
    posts = []
    for name, body in split_by(split_by(text, "##")[SECTIONS[1]], "###").items():
        source = re.sub(r"^- 확인한 .*$", "", body[:body.find(PARTS[1])], flags=re.M)
        for url in re.findall(r"<(https://[^>\s]+)>", source):
            platform = next(p for p, prefix in PLATFORM_URLS.items() if url.startswith(prefix))
            if f"플랫폼: {platform}" in source:
                posts.append({"date": today, "platform": platform, "url": url, "case": name})
    return posts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()

    text = REPORT.read_text(encoding="utf-8")
    problems = check_report(text)
    if problems:
        sys.exit("보고서 점검 실패:\n- " + "\n- ".join(problems))

    today = datetime.now(KST).date().isoformat()
    if report_date(text).isoformat() != today:
        sys.exit(f"조사 기준 날짜가 오늘({today})이 아닙니다: {report_date(text)}")

    used = []
    if USED.exists():
        with USED.open(encoding="utf-8", newline="") as f:
            used = list(csv.DictReader(f))
    posts = cited_posts(text)
    # 같은 날 다시 실행하면 오늘 기록과는 비교하지 않되, 먼저 소개한 글도 기록에 남겨 둡니다.
    seen = {post_id(r["url"]): r for r in used if r["date"] != today}
    new_ids = {post_id(p["url"]) for p in posts}
    used = [r for r in used if r["date"] != today or post_id(r["url"]) not in new_ids]
    repeated = [f"{p['case']}: {seen[post_id(p['url'])]['date']}에 이미 소개한 글 {p['url']}"
                for p in posts if post_id(p["url"]) in seen]
    if repeated:
        sys.exit("지난 사례와 겹칩니다:\n- " + "\n- ".join(repeated))
    print("형식·날짜·중복 점검 통과")

    if args.save:
        USED.parent.mkdir(exist_ok=True)
        with USED.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(used + posts)
        print(f"사용 기록 저장: 게시물 {len(posts)}개 추가, 전체 {len(used) + len(posts)}개")

    for path in (REPORT, USED):
        if path.exists():
            data = path.read_bytes()
            print(hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(), path.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
