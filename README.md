# AI 에이전트 실용 사례 메일러

X, Reddit, Threads와 언론 기사, 개인 블로그에서 찾은 AI 에이전트 활용 사례 보고서([reports/latest.md](reports/latest.md))를 매일 새로 조사해 오후 1시(한국 시간)에 메일로 보냅니다. 조사와 발송 모두 GitHub Actions에서 실행되므로 PC나 브라우저를 켜 둘 필요가 없습니다.

## 처음 한 번만 하는 설정

1. 보내는 Gmail 계정에서 2단계 인증을 켜고 [앱 비밀번호](https://myaccount.google.com/apppasswords)를 만듭니다.
2. 이 저장소의 **Settings → Secrets and variables → Actions → New repository secret**에서 아래 4개를 등록합니다.

| Secret 이름 | 값 |
| --- | --- |
| `MAIL_FROM` | 보내는 Gmail 주소 |
| `MAIL_TO` | 받는 주소 (여러 명이면 쉼표로 구분) |
| `GMAIL_APP_PASSWORD` | 앱 비밀번호 16자리 |
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey)의 API 키 (무료 등급) |

3. **Actions → Daily AI agent cases mail → Run workflow**에서 `dry_run` 체크를 끄고 실행하면 바로 한 통이 옵니다.

메일 Secrets를 등록하기 전에는 메일을 보내지 않고, Gemini 키를 등록하기 전에는 새 조사를 하지 않습니다. 두 경우 모두 경고만 남깁니다.

## 발송 시각

GitHub의 예약 실행은 몇 시간씩 늦어질 수 있습니다. 그래서 매시간 한 번씩 깨어나 확인하고, 오후 1시 이후 처음 도착한 실행이 그날 메일을 보냅니다. 보통 오후 1시에서 2시 사이를 기대하지만, GitHub이 실행을 건너뛰면 더 늦을 수 있습니다. `data/last-run.txt`에 날짜를 기록해 하루 한 번만 보냅니다. 직접 실행한 발송은 이 기록에 남지 않습니다.

다른 주제의 보고서를 한 번만 보내려면 `reports/`에 파일을 올리고, **Run workflow**의 `report` 칸에 경로(예: `reports/2026-12-22-erp.md`)를 적습니다. 매일 메일에는 영향을 주지 않습니다.

시각을 바꾸려면 [daily-mail.yml](.github/workflows/daily-mail.yml)의 `13:00`을 고칩니다.

## 비용

비공개 저장소의 무료 한도는 계정 전체에서 월 2,000분입니다. 매시간 확인에 한 달 약 750분, 조사에 하루 약 5~15분(한 달 150~450분)을 씁니다. 조사는 Gemini API 무료 등급만 쓰므로 요금이 없습니다. 무료 등급에 보낸 내용은 Google의 제품 개선에 쓰일 수 있습니다.

## 새 사례 조사

매일 오전 5시(한국 시간) 이후 처음 도착한 실행이 새 사례를 조사해 `reports/latest.md`를 바꿉니다. 실패하면 다음 실행에서 한 번 더 하고, 그래도 안 되면 마지막 보고서를 보내고 메일 제목에 "새 조사 없음"을 표시합니다. 바로 해 보려면 **Run workflow**에서 `research`를 켜고 실행합니다.

`data/run-now.txt`에 아래처럼 적어 올려도 바로 실행됩니다.

| 적을 말 | 하는 일 |
| --- | --- |
| `조사` | 새로 조사해 오늘 보고서를 바꿉니다 |
| `조사 시험` | 조사 결과를 `reports/test.md`에만 남깁니다. 매일 보고서와 사용 기록은 그대로입니다 |
| `발송` | 지금 보고서를 바로 메일로 보냅니다. 그날의 자동 발송은 건너뜁니다 |

- `scripts/research.py`: 공개 사례 모음(agentstories.org)에서 소셜 글과 기사를 번갈아 고르고, 원문이 실제로 있는지 확인한 뒤 Gemini에게 설명을 맡깁니다. 자기 제품이나 고객을 홍보하는 회사 글은 `SKIP_SITES`에 적어 뺍니다. 설명 방법을 바꾸려면 이 파일의 `PICK`과 `WRITE`를 고칩니다.
- 주소, 작성자, 게시일은 AI가 아니라 프로그램이 적습니다. 근거에 없는 숫자가 나온 사례는 다시 쓰거나 버립니다.
- 로그인하지 않으므로 조회 수와 좋아요 수는 확인하지 못합니다. Google 검색은 Gemini 키의 무료 등급에서 막혀 있으면 건너뛰므로 Threads 사례는 거의 나오지 않습니다.
- `data/research-log.txt`: 날짜별 조사 결과와 실패 이유입니다.
- `data/used-cases.csv`: 이미 소개한 게시물 목록입니다. 같은 글을 다시 소개하지 않도록 검사합니다.
- 형식(사례 3~7개, 6개 열 비교표, 사례별 4개 항목, 추천 100~150자)이 어긋나면 메일을 보내지 않고 실행이 실패합니다.
- Reddit과 Threads는 자동 접근이 제한되어 있습니다. 확인할 수 있는 사례가 없는 날에는 보고서에 그 사실을 적습니다.
- 지난 보고서는 `reports/latest.md`의 **History**에서 볼 수 있습니다.

```powershell
pip install -r requirements.txt
python scripts/send_report.py --dry-run   # 형식 점검과 메일 미리보기
python scripts/record_cases.py            # 날짜와 중복 점검
```
