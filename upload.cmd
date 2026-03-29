@echo off
echo [작업 시작] 깃허브 업로드를 진행합니다...

:: 1. 변경된 모든 파일 추가
git add .

:: 2. 커밋 메시지 입력 (날짜와 시간 자동 포함)
set commit_msg=Update: %date% %time%
git commit -m "%commit_msg%"

:: 3. 푸시 (기본 브랜치명이 main인 경우)
git push origin main

echo.
echo [완료] 업로드가 끝났습니다!
pause