@echo off
chcp 65001 >nul

cd /d D:\work\FMM_System

REM 启动 Dash 服务（新窗口）
start "FMM System" cmd /k python app.py

REM 等待服务启动
timeout /t 3 /nobreak >nul

REM 打开浏览器
start "" http://127.0.0.1:8888
