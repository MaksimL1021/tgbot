@echo off
cd "C:\Users\a.dashkevich.AK\PycharmProjects\tgbot"
call "venv\Scripts\activate.bat"
start /min pythonw monitor.pyw
exit