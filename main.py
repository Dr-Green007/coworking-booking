# основной файл для запуска
import threading
import time
import uvicorn
import webview
from read_from_xlsx import importing

HOST = "127.0.0.1"
PORT = 8000
APP_URL = f"http://{HOST}:{PORT}/login"


def start_server():
    server = uvicorn.Server(
        uvicorn.Config(
            "server:app",
            host=HOST,
            port=PORT,
            log_level="warning",
        )
    )

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    deadline = time.monotonic() + 15
    while (
        server_thread.is_alive()
        and not server.started
        and time.monotonic() < deadline
    ):
        time.sleep(0.1)

    if not server.started:
        raise RuntimeError(
            f"Не удалось запустить сервер на {HOST}:{PORT}. "
            "Проверьте, не занят ли порт."
        )

    return server


if __name__ == "__main__":
    server = start_server()
    importing()
    try:
        webview.create_window(
            "Бронирование Коворкинга",
            APP_URL,
            width=1100,
            height=750,
            resizable=True,
        )
        webview.start()
    finally:
        server.should_exit = True