import time
import os

# Создаем лог-файл
log_path = "updater_log.txt"
with open(log_path, "a") as f:
    f.write(f"\nUpdater script started at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")

# Бесконечный цикл с логированием
while True:
    with open(log_path, "a") as f:
        f.write(f"Updater script running at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    time.sleep(10)