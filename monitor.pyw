import sys
import os
from PyQt5.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PyQt5.QtGui import QIcon
import subprocess
import time

def write_log(message):
    with open("monitor_log.txt", "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}: {message}\n")

write_log("Monitor script started")

app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)

# Создаем иконку в трее
tray_icon = QSystemTrayIcon()
icon_path = "icon.ico"
if os.path.exists(icon_path):
    write_log(f"Icon found at {icon_path}")
    tray_icon.setIcon(QIcon(icon_path))
else:
    write_log(f"Icon not found at {icon_path}")

# Создаем меню
menu = QMenu()
status_action = menu.addAction("Статус: Активно")
status_action.setEnabled(False)
menu.addSeparator()
exit_action = menu.addAction("Выход")

def exit_app():
    write_log("Exit requested")
    # Находим и завершаем все Python процессы с нашими скриптами
    for proc in subprocess.Popen(['tasklist'], stdout=subprocess.PIPE).stdout:
        if b'python' in proc.lower():
            try:
                pid = int(proc.split()[1])
                subprocess.run(['taskkill', '/F', '/PID', str(pid)])
            except:
                pass
    tray_icon.hide()
    app.quit()

exit_action.triggered.connect(exit_app)
tray_icon.setContextMenu(menu)
tray_icon.show()

# Показываем уведомление о запуске
tray_icon.showMessage(
    "Скрипты запущены",
    "Программа работает в фоновом режиме",
    QSystemTrayIcon.Information,
    3000
)

# Запускаем ваши реальные скрипты
pythonw_exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
scripts = [
    "main.py",
    "import_tasks.py",
    "db_to_excel_updater.py"
    #"users.py"
]

for script in scripts:
    try:
        subprocess.Popen(
            [pythonw_exe, script],
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        write_log(f"Started {script}")
    except Exception as e:
        write_log(f"Error starting {script}: {str(e)}")
        tray_icon.showMessage(
            "Ошибка",
            f"Не удалось запустить {script}",
            QSystemTrayIcon.Critical,
            3000
        )

write_log("All scripts started")
app.exec_()