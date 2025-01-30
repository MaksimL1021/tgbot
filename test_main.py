import time
import os

# Создаем лог-файл
log_path = "main_log.txt"
with open(log_path, "a") as f:
    f.write(f"\nMain script started at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")

# Бесконечный цикл с логированием
while True:
    with open(log_path, "a") as f:
        f.write(f"Main script running at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    time.sleep(10)