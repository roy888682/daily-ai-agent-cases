# AI 에이전트 실용 사례 메일러

Reddit, X, Threads에서 찾은 AI 에이전트 활용 사례 보고서([reports/latest.md](reports/latest.md))를 매일 오후 1시(한국 시간)에 메일로 보냅니다. GitHub Actions에서 실행되므로 PC를 켜 둘 필요가 없습니다.

## 처음 한 번만 하는 설정

1. 보내는 Gmail 계정에서 2단계 인증을 켜고 [앱 비밀번호](https://myaccount.google.com/apppasswords)를 만듭니다.
2. 이 저장소의 **Settings → Secrets and variables → Actions → New repository secret**에서 아래 3개를 등록합니다.

| Secret 이름 | 값 |
| --- | --- |
| `MAIL_FROM` | 보내는 Gmail 주소 |
| `MAIL_TO` | 받는 주소 (여러 명이면 쉼표로 구분) |
| `GMAIL_APP_PASSWORD` | 앱 비밀번호 16자리 |

3. **Actions → Daily AI agent cases mail → Run workflow**에서 `dry_run` 체크를 끄고 실행하면 바로 한 통이 옵니다.

Secrets를 등록하기 전에는 메일을 보내지 않고 경고만 남깁니다.

## 발송 시각

GitHub의 예약 실행은 몇 시간씩 늦어질 수 있습니다. 그래서 매시간 한 번씩 깨어나 확인하고, 오후 1시 이후 처음 도착한 실행이 그날 메일을 보냅니다. 보통 오후 1시에서 2시 사이를 기대하지만, GitHub이 실행을 건너뛰면 더 늦을 수 있습니다. `data/last-run.txt`에 날짜를 기록해 하루 한 번만 보냅니다. 직접 실행한 발송은 이 기록에 남지 않습니다.

시각을 바꾸려면 [daily-mail.yml](.github/workflows/daily-mail.yml)의 `13:00`을 고칩니다.

## 비용

비공개 저장소의 무료 한도는 계정 전체에서 월 2,000분입니다. 이 저장소는 한 달에 약 750~1,000분을 씁니다.

## 보고서 바꾸기

`reports/latest.md`를 고치면 다음 메일부터 반영됩니다. 이 저장소가 새 사례를 스스로 조사하지는 않습니다. 형식(사례 5~7개, 6개 열 비교표, 사례별 4개 항목, 추천 100~150자)이 어긋나면 메일을 보내지 않고 실행이 실패합니다.

```powershell
pip install -r requirements.txt
python scripts/send_report.py --dry-run
```
