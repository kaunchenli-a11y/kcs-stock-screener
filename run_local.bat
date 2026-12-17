@echo off
chcp 65001 >nul
set PYTHONUTF8=1
rem 在自己電腦更新資料並推上 GitHub（GitHub 主機被公開資訊觀測站擋住時使用）
cd /d %~dp0
python scripts\build_data.py
if errorlevel 1 goto :eof
git add docs/data
git commit -m "data: local update"
git push
