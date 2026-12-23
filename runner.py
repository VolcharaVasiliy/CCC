#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Раннер: мост между этим репозиторием и твоим ПК.

Цикл (каждые 15 секунд):
  1. git pull --rebase
  2. найти новые задачи в inbox/ (файлы NNN_task.md + NNN_script.*)
  3. показать скрипт целиком, дождаться подтверждения [y/N]
  4. выполнить (таймаут 300 c), собрать stdout/stderr
  5. результат -> outbox/NNN_result.txt
  6. runner.json + git commit + git push

Запуск:   python runner.py   (из корня клона, Python 3.8+)
Остановка: Ctrl+C
"""

import getpass
import json
import subprocess
import sys
import time
from pathlib import Path

try:  # чтобы кириллица не валила консоль на Windows (cp866/cp1251)
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
except Exception:
    pass

REPO = Path(__file__).resolve().parent
INBOX = REPO / "inbox"
OUTBOX = REPO / "outbox"
STATE = REPO / "runner.json"

POLL_SECONDS = 15
RUN_TIMEOUT = 300  # секунд на один скрипт

INTERPRETERS = {
    ".py": [sys.executable],
    ".sh": ["bash"],
    ".ps1": ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"],
}


def git(*args):
    """Запуск git в каталоге репозитория. Никогда не бросает исключений."""
    return subprocess.run(
        ["git", "-C", str(REPO), *args],
        capture_output=True, text=True, errors="replace",
    )


def load_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"processed": [], "heartbeat": None}


def save_state(state):
    state["heartbeat"] = time.strftime("%Y-%m-%d %H:%M:%S")
    STATE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def commit_push(message):
    git("add", "-A")
    r = git("commit", "-m", message)
    if r.returncode != 0:
        print("[!] Коммит не прошёл (возможно, нечего коммитить):",
              (r.stderr or r.stdout).strip()[:200])
        return
    r = git("push")
    if r.returncode != 0:
        print("[!] Push не удался:", r.stderr.strip()[:300])


def confirm(question):
    answer = input(f"{question} [y/N]: ").strip().lower()
    return answer in ("y", "yes", "д", "да")


def write_result(task_id, result):
    OUTBOX.mkdir(exist_ok=True)
    (OUTBOX / f"{task_id}_result.txt").write_text(result, encoding="utf-8")


def run_task(task_id):
    task = INBOX / f"{task_id}_task.md"
    scripts = sorted(
        p for p in INBOX.iterdir()
        if p.name.startswith(task_id + "_") and p.suffix in INTERPRETERS
    ) if INBOX.exists() else []

    print("=" * 60)
    print(f"Задача {task_id}")
    if task.exists():
        print(task.read_text(encoding="utf-8"))
    print("-" * 60)

    if not scripts:
        print("Скрипт не найден в inbox/")
        write_result(task_id, "Скрипт не найден в inbox/")
        return

    script = scripts[0]
    print(f"Скрипт {script.name}:")
    print(script.read_text(encoding="utf-8"))
    print("-" * 60)

    if not confirm("Выполнить?"):
        write_result(task_id, "ОТКЛОНЕНО пользователем")
        print(f"[{task_id}] отклонено")
        return

    try:
        proc = subprocess.run(
            INTERPRETERS[script.suffix] + [str(script)],
            capture_output=True, text=True, errors="replace",
            timeout=RUN_TIMEOUT,
        )
        result = (
            f"exit code: {proc.returncode}\n\n"
            f"--- STDOUT ---\n{proc.stdout}\n"
            f"--- STDERR ---\n{proc.stderr}"
        )
        status = "OK" if proc.returncode == 0 else f"FAIL ({proc.returncode})"
    except subprocess.TimeoutExpired:
        result = f"ПРЕВЫШЕН ТАЙМАУТ {RUN_TIMEOUT} с"
        status = "TIMEOUT"
    except Exception as exc:
        result = f"ОШИБКА ЗАПУСКА: {exc}"
        status = "ERROR"

    write_result(task_id, result)
    print(f"[{task_id}] {status}")


def main():
    if git("remote", "get-url", "origin").returncode != 0:
        sys.exit("[!] Это не git-репозиторий с origin. "
                 "Клонируй репозиторий и запусти скрипт из его корня.")

    print(f"Раннер запущен: пользователь {getpass.getuser()}")
    print(f"Опрос каждые {POLL_SECONDS} с. Остановка: Ctrl+C\n")

    while True:
        git("pull", "--rebase", "--autostash")

        state = load_state()
        inbox_tasks = sorted(INBOX.glob("*_task.md")) if INBOX.exists() else []
        for task_md in inbox_tasks:
            task_id = task_md.name.split("_", 1)[0]
            if task_id in state["processed"]:
                continue

            run_task(task_id)

            state = load_state()
            if task_id not in state["processed"]:
                state["processed"].append(task_id)
            save_state(state)
            commit_push(f"result: {task_id}")
            print()

        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nОстановлено.")
