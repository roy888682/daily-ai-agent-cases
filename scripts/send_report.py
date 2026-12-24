"""reports/latest.md 를 점검한 뒤 HTML 메일로 보냅니다.

사용법:
  python scripts/send_report.py --dry-run   # 메일 없이 점검하고 out/email.html 만 만듭니다
  python scripts/send_report.py             # MAIL_FROM, MAIL_TO, GMAIL_APP_PASSWORD 로 실제 발송
"""

import argparse
import os
import re
import smtplib
import ssl
import sys
import time
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "reports" / "latest.md"
KST = timezone(timedelta(hours=9))

SECTIONS = ["요약 비교표", "사례별 상세 분석", "시작을 위한 추천 조합"]
COLUMNS = ["사례명", "출처 플랫폼", "활용 분야", "사용 도구", "난이도", "핵심 효과"]
PARTS = ["(a) 원문 출처 및 반응", "(b) 작동 방식", "(c) 실무 적용 및 효과", "(d) 따라 하기"]
PLATFORM_URLS = {
    "Reddit": "https://www.reddit.com/r/",
    "X.com": "https://x.com/",
    "Threads": "https://www.threads.com/@",
}
# Reddit과 Threads는 자동 접근이 제한되어 확인 가능한 사례가 없는 날이 있습니다. 그런 날은 이 문장을 적어야 통과합니다.
NO_REDDIT = "Reddit에서는 오늘 확인할 수 있는 새 사례를 찾지 못했습니다."
NO_THREADS = "Threads에서는 오늘 확인할 수 있는 새 사례를 찾지 못했습니다."

STYLE = """
body{margin:0;padding:0;background:#f4f5f7}
.wrap{max-width:760px;margin:0 auto;padding:28px 24px;background:#fff;color:#222;
font-family:'Apple SD Gothic Neo','Malgun Gothic',sans-serif;font-size:15px;line-height:1.7;word-break:keep-all}
h1{font-size:23px;line-height:1.4;margin:0 0 18px}
h2{font-size:19px;margin:36px 0 12px;padding-bottom:6px;border-bottom:2px solid #1f5fbf}
h3{font-size:17px;margin:32px 0 10px;color:#1f5fbf}
table{border-collapse:collapse;width:100%;font-size:13px;line-height:1.5}
th,td{border:1px solid #d5d9e0;padding:7px 8px;text-align:left;vertical-align:top}
th{background:#eef3fb}
li{margin:4px 0}
a{color:#1f5fbf;word-break:break-all}
"""


def split_by(text: str, level: str) -> dict:
    """'## ' 또는 '### ' 제목별로 본문을 나눕니다."""
    chunks = re.split(rf"^{level} (.+)$", text, flags=re.M)
    return dict(zip(chunks[1::2], chunks[2::2]))


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("**", "")).strip()


def report_date(text: str):
    """'조사 기준: 2026년 12월 22일' 에서 날짜를 읽습니다. 없으면 None."""
    found = re.search(r"\*\*조사 기준:\*\* (\d{4})년 (\d{1,2})월 (\d{1,2})일", text)
    return date(*map(int, found.groups())) if found else None


def make_subject(text: str, today: date) -> str:
    subject = f"[AI 에이전트 실용 사례] {today:%Y-%m-%d}"
    written = report_date(text)
    return subject if written == today else f"{subject} (새 조사 없음, {written:%m-%d} 보고서)"


def check_report(text: str) -> list:
    """요청하신 형식 조건을 확인하고, 어긋난 항목을 돌려줍니다."""
    problems = []
    if len(re.findall(r"^# ", text, flags=re.M)) != 1 or not text.startswith("# "):
        problems.append("H1 제목이 맨 앞에 하나만 있어야 합니다")
    if report_date(text) is None:
        problems.append("'**조사 기준:** YYYY년 M월 D일' 날짜가 없습니다")

    sections = split_by(text, "##")
    if list(sections) != SECTIONS:
        return problems + [f"H2 구성이 다릅니다: {list(sections)}"]

    table = [[c.strip() for c in line.strip("|").split("|")]
             for line in sections[SECTIONS[0]].strip().splitlines()]
    rows = table[2:]
    cases = split_by(sections[SECTIONS[1]], "###")

    if not 3 <= len(cases) <= 7:
        problems.append(f"사례 수가 3~7개가 아닙니다: {len(cases)}개")
    if table[0] != COLUMNS or any(len(r) != 6 for r in rows):
        problems.append("비교표가 지정한 6개 열이 아닙니다")
    if [r[0] for r in rows] != list(cases):
        problems.append("비교표의 행과 상세 분석의 사례가 일치하지 않습니다")
    excuses = {"Reddit": NO_REDDIT, "Threads": NO_THREADS}
    for platform in PLATFORM_URLS:
        if platform not in [r[1] for r in rows] and not (platform in excuses and excuses[platform] in text):
            problems.append(f"{platform} 사례가 없습니다")
    if "github.com" in text.lower():
        problems.append("GitHub 저장소 링크가 들어 있습니다")

    for row in rows:
        name, platform = row[0], row[1]
        body = cases.get(name, "")
        positions = [body.find(f"**{part}**") for part in PARTS]
        if -1 in positions or positions != sorted(positions):
            problems.append(f"[{name}] (a)~(d) 항목이 빠졌거나 순서가 다릅니다")
            continue
        steps = re.findall(r"^\d+\. ", body[positions[3]:], flags=re.M)
        if not 3 <= len(steps) <= 5:
            problems.append(f"[{name}] 따라 하기가 3~5단계가 아닙니다: {len(steps)}단계")
        if len(plain(re.sub(r"<https?://\S+>", "", body))) < 250:
            problems.append(f"[{name}] 본문이 250자보다 짧습니다")
        if PLATFORM_URLS.get(platform, "?") not in body[:positions[1]]:
            problems.append(f"[{name}] {platform} 원문 주소가 없습니다")

    pick = plain(sections[SECTIONS[2]])
    if not 100 <= len(pick) <= 150:
        problems.append(f"추천 조합이 100~150자가 아닙니다: {len(pick)}자")
    if not 1 <= len(set(re.findall(r"사례 \d", pick))) <= 2:
        problems.append("추천 조합의 사례가 1~2개가 아닙니다")
    return problems


def load_extra(name: str) -> tuple:
    """매일 보고서와 별개로 한 번만 보낼 reports/ 안의 파일을 읽고 (본문, 제목)을 돌려줍니다."""
    path = (ROOT / name).resolve()
    if path.parent != REPORT.parent or path.suffix != ".md" or not path.is_file():
        sys.exit(f"::error::reports/ 안의 .md 파일이 아닙니다: {name}")
    text = path.read_text(encoding="utf-8")
    titles = re.findall(r"^# (.+)$", text, flags=re.M)
    if len(titles) != 1 or not text.startswith("# "):
        sys.exit("::error::H1 제목이 맨 앞에 하나만 있어야 합니다")
    return text, f"[AI 에이전트 실용 사례] {titles[0].strip()}"


def render_html(text: str) -> str:
    body = markdown.markdown(text, extensions=["tables", "sane_lists"])
    return (f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>{STYLE}</style></head>'
            f'<body><div class="wrap">{body}</div></body></html>')


def send(subject: str, text: str, html: str) -> None:
    sender = os.environ["MAIL_FROM"].strip()
    recipients = [a.strip() for a in os.environ["MAIL_TO"].split(",") if a.strip()]
    # 앱 비밀번호는 'abcd efgh ijkl mnop'처럼 띄어 표시되므로 공백을 없앱니다.
    password = re.sub(r"\s", "", os.environ["GMAIL_APP_PASSWORD"])

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr(("AI 에이전트 실용 사례", sender))
    msg["To"] = ", ".join(recipients)
    msg["Message-ID"] = make_msgid(domain=sender.split("@")[-1])
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")

    for attempt in range(3):
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60,
                                  context=ssl.create_default_context()) as server:
                server.login(sender, password)
                server.send_message(msg)
            return
        except smtplib.SMTPAuthenticationError:
            sys.exit("::error::Gmail 로그인 실패. 2단계 인증과 GMAIL_APP_PASSWORD(앱 비밀번호)를 확인하세요.")
        except (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, OSError) as exc:
            if attempt == 2:
                sys.exit(f"::error::메일 서버에 연결하지 못했습니다: {type(exc).__name__}")
            time.sleep(20)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", default="", help="매일 보고서 대신 한 번만 보낼 파일 (예: reports/2026-12-22-erp.md)")
    args = parser.parse_args()

    if args.report:
        text, subject = load_extra(args.report)
    else:
        text = REPORT.read_text(encoding="utf-8")
        problems = check_report(text)
        if problems:
            sys.exit("::error::보고서 점검 실패: " + " / ".join(problems))
        subject = make_subject(text, datetime.now(KST).date())
    print("보고서 점검 통과")

    html = render_html(text)
    if args.dry_run:
        out = ROOT / "out" / "email.html"
        out.parent.mkdir(exist_ok=True)
        out.write_text(html, encoding="utf-8")
        print(f"시험 실행: 메일을 보내지 않았습니다. 제목: {subject}")
        return
    send(subject, text, html)
    print("메일 발송 완료")


if __name__ == "__main__":
    main()
