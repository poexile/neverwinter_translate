@echo off
echo [작업 시작] 저장소 데이터를 갱신합니다...

:: 해당 폴더로 이동 (배치 파일이 리포지토리 폴더 안에 있을 경우)
cd /d "%~dp0"

:: 원격 저장소의 최신 변경 사항 가져오기
git pull origin main

echo [완료] 다운로드 및 갱신이 끝났습니다.
pause
