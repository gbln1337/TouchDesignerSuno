@echo off
title Pinggy Tunnel (Win11)
echo Pinggy туннель запущен. НЕ ЗАКРЫВАЙТЕ ЭТО ОКНО!
echo PID: %$!
echo.
echo Подключение к 172.234.161.68...
ssh -p 443 -R0:127.0.0.1:3000 172.234.161.68
if errorlevel 1 (
    echo.
    echo ОШИБКА: Pinggy не подключился!
    pause
)
