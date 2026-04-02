@echo off
echo [작업 시작] 변경 사항을 GitHub에 업로드합니다...

:: 해당 폴더로 이동
cd /d "%~dp0"

:: 변경된 모든 파일 스테이징
git add .

:: 커밋 메시지 입력 (현재 날짜와 시간 포함)
set commit_msg=Update: %date% %time%
git commit -m "%commit_msg%"

:: 서버로 전송
git push origin main

echo [완료] 업로드가 성공적으로 끝났습니다.
pause
