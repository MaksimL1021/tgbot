@echo off
cd "C:\Users\a.dashkevich\PycharmProjects\tgbot"
call "venv\Scripts\activate.bat"
start /min pythonw monitor.pyw
exit