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
exit_action = menu.addAction("Exit")

def exit_app():
    write_log("Exit requested")
    tray_icon.hide()
    app.quit()

exit_action.triggered.connect(exit_app)
tray_icon.setContextMenu(menu)
tray_icon.show()

# Запускаем тестовые скрипты
python_exe = sys.executable
scripts = ["test_main.py", "test_import.py", "test_updater.py"]

for script in scripts:
    try:
        subprocess.Popen([python_exe, script])
        write_log(f"Started {script}")
    except Exception as e:
        write_log(f"Error starting {script}: {str(e)}")

write_log("All scripts started")
app.exec_()