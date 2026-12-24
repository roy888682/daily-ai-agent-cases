"""조사 앞뒤에 쓰는 도구입니다. 로그인이나 키가 필요 없습니다.

  python scripts/research_tools.py find     # 새 후보를 모아 out/found.md 에 적습니다
  python scripts/research_tools.py verify   # 보고서의 X·Threads 원문이 실제로 있는지, 게시일이 맞는지 확인합니다
"""

import csv
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

from record_cases import USED, cited_posts, post_id
from send_report import KST, REPORT, ROOT, split_by

FOUND = ROOT / "out" / "found.md"
STORIES = "https://agentstories.org/stories.json"  # 공개 사례 모음. 모든 자동 접근을 허용합니다.
OEMBED = {  # 각 서비스가 게시물을 다른 사이트에 넣을 때 쓰라고 공개한 주소
    "X.com": "https://publish.twitter.com/oembed?omit_script=1&url=",
    "Threads": "https://graph.threads.net/oembed?url=",
}
MAX_AGE = 180   # 최근 6개월
MAX_FOUND = 40


def get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; daily-research/1.0)"})
    with urllib.request.urlopen(request, timeout=30) as res:
        return json.load(res)


def embed(platform: str, url: str) -> dict:
    """게시물의 공개 임베드 정보를 받습니다. X는 글의 앞부분과 날짜가 들어 있습니다."""
    return get_json(OEMBED[platform] + urllib.parse.quote(url, safe=""))


def posted_on(platform: str, url: str) -> date:
    """글 번호에 들어 있는 작성 시각으로 게시일(한국 시간)을 계산합니다."""
    code = post_id(url)
    if platform == "X.com":
        ms = (int(code) >> 22) + 1288834974657
    else:
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
        number = 0
        for letter in code:
            number = number * 64 + letters.index(letter)
        ms = (number >> 23) + 1314220021721
    return datetime.fromtimestamp(ms / 1000, KST).date()


def x_text(info: dict) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", info["html"]))).strip()


def find() -> None:
    today = datetime.now(KST).date()
    with USED.open(encoding="utf-8", newline="") as f:
        used = {post_id(r["url"]) for r in csv.DictReader(f)}
    stories = [
        s for s in get_json(STORIES)["stories"]
        if re.match(r"https://(x\.com|www\.threads\.com|www\.reddit\.com)/", s.get("proof_url") or "")
        and post_id(s["proof_url"]) not in used
        and s.get("date_posted") and today - date.fromisoformat(s["date_posted"][:10]) <= timedelta(days=MAX_AGE)
    ]
    stories.sort(key=lambda s: s.get("date_added") or "", reverse=True)

    lines = []
    for s in stories[:MAX_FOUND]:
        lines += [f"## {s['headline']}", f"- 원문: <{s['proof_url']}>",
                  f"- 게시일: {s['date_posted']}, 도구: {', '.join(s.get('tools') or [])}",
                  f"- 한 일: {s.get('what_agent_did')}", f"- 주장한 결과: {s.get('result_as_claimed')}"]
        if s["proof_url"].startswith("https://x.com/"):
            try:
                lines.append(f"- X에서 받은 원문 앞부분: {x_text(embed('X.com', s['proof_url']))}")
            except (OSError, ValueError, KeyError):
                lines.append("- X 원문 확인 실패: 지워졌거나 비공개일 수 있으므로 쓰지 마세요")
            time.sleep(0.5)
        lines.append("")
    FOUND.parent.mkdir(exist_ok=True)
    FOUND.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"후보 {min(len(stories), MAX_FOUND)}건 저장")


def verify() -> None:
    problems = []
    text = REPORT.read_text(encoding="utf-8")
    cases = split_by(text, "###")
    for post in cited_posts(text):
        if post["platform"] not in OEMBED:
            print(f"확인하지 않음(Reddit은 자동 접근 불가): {post['url']}")
            continue
        posted = posted_on(post["platform"], post["url"])
        shown = f"{posted.year}년 {posted.month}월 {posted.day}일"
        if datetime.now(KST).date() - posted > timedelta(days=MAX_AGE):
            problems.append(f"[{post['case']}] 6개월이 지난 글입니다({shown} 게시). 다른 사례로 바꾸세요: {post['url']}")
        elif not any(f"{d.year}년 {d.month}월 {d.day}일" in cases[post["case"]]
                     for d in (posted + timedelta(days=n) for n in (-1, 0, 1))):  # 시차로 하루 다를 수 있습니다
            problems.append(f"[{post['case']}] (a)의 게시일을 '{shown} 게시'로 고치고 날짜를 추정했다는 말은 지우세요: {post['url']}")
        try:
            embed(post["platform"], post["url"])
            print(f"원문 있음: {post['url']}")
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500 and exc.code != 429:
                problems.append(f"[{post['case']}] 원문을 찾을 수 없습니다(HTTP {exc.code}): {post['url']}")
            else:
                print(f"::warning::원문 확인 서버 오류(HTTP {exc.code}): {post['url']}")
        except OSError as exc:
            print(f"::warning::원문 확인 연결 실패({type(exc).__name__}): {post['url']}")
    if problems:
        sys.exit("원문 확인 실패:\n- " + "\n- ".join(problems))


if __name__ == "__main__":
    {"find": find, "verify": verify}[sys.argv[1]]()
