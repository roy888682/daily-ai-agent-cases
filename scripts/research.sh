#!/usr/bin/env bash
# Claude Code로 새 사례를 조사하고 점검합니다. 통과하지 못하면 지난 보고서로 되돌리고 실패로 끝납니다.
# 필요한 환경 변수: CLAUDE_CODE_OAUTH_TOKEN
set -uo pipefail
cd "$(dirname "$0")/.."

ask() {
  # dontAsk: 아래에 허용한 도구만 쓰고 나머지는 거부합니다. 명령 실행은 허용하지 않습니다.
  claude -p "$@" \
    --model "${CLAUDE_MODEL:-sonnet}" \
    --max-turns 90 \
    --permission-mode dontAsk \
    --strict-mcp-config \
    --no-chrome \
    --allowedTools "WebSearch,WebFetch,Read(./**),Edit(./reports/latest.md),Edit(./data/candidates.md)" \
    --disallowedTools "Bash,Agent,Read(./.git/**)" < /dev/null
}

check() {
  python scripts/record_cases.py && python scripts/research_tools.py verify && python scripts/send_report.py --dry-run
}

cp reports/latest.md /tmp/previous.md
python scripts/research_tools.py find || echo "::warning::자동 후보를 모으지 못했습니다. 검색만으로 조사합니다."

ask "오늘은 $(TZ=Asia/Seoul date +'%Y년 %-m월 %-d일')이다. $(cat scripts/research_prompt.md)" || echo "::warning::Claude 실행이 오류로 끝났습니다."

for attempt in 1 2 3; do
  if cmp -s reports/latest.md /tmp/previous.md; then
    echo "::warning::새 보고서가 없습니다. 위의 Claude 답변에서 이유를 확인하세요."
    exit 1
  fi
  if problems=$(check 2>&1); then
    echo "$problems"
    python scripts/record_cases.py --save
    exit 0
  fi
  echo "$problems"
  [ "$attempt" = 3 ] && break
  ask --continue "점검에서 아래 문제가 나왔다. reports/latest.md를 고쳐라. 원문을 찾을 수 없는 사례는 확인된 다른 사례로 바꾼다.
$problems" || true
done

echo "::warning::점검을 통과하지 못해 지난 보고서로 되돌립니다."
cp /tmp/previous.md reports/latest.md
exit 1
