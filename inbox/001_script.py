# Задача 001: проверка связи (демо, безопасно для публичного репо)
import datetime
import platform
import sys

print("Связь установлена: GLM -> GitHub -> ПК -> GitHub -> GLM")
print("ОС:", platform.system(), platform.release())
print("Python:", sys.version.split()[0])
print("Время на ПК:", datetime.datetime.now().isoformat(timespec="seconds"))
