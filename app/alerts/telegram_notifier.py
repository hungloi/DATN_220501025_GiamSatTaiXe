from concurrent.futures import ThreadPoolExecutor
from threading import Lock

import requests

from app.config import LABELS, telegram_credentials


class TelegramNotifier:
    def __init__(self, store, allow_video):
        self.store = store
        self._lock = Lock()
        self.allow_video = allow_video
        self.token, self.chat_id = telegram_credentials()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="telegram")

    def configure(self, token, chat_id, allow_video):
        with self._lock:
            self.token = (token or "").strip() or None
            self.chat_id = (chat_id or "").strip() or None
            self.allow_video = bool(allow_video)

    def _snapshot(self):
        with self._lock:
            return self.token, self.chat_id, self.allow_video

    def initial_status(self, source):
        token, chat_id, allow_video = self._snapshot()
        if source == "Video" and not allow_video:
            return "Tắt cho video"
        return "Chờ gửi" if token and chat_id else "Chưa cấu hình"

    def submit(self, row):
        if row["telegram"] == "Chờ gửi":
            self.executor.submit(self.send, row)

    def send(self, row):
        token, chat_id, _ = self._snapshot()
        if not token or not chat_id:
            self.store.set_telegram(row["id"], "Chưa cấu hình")
            return
        label = LABELS.get(row["kind"], row["kind"])
        text = f'{label}\n{row["occurred_at"]}\nNguồn: {row["source"]}'
        endpoint = f"https://api.telegram.org/bot{token}/"
        photo = self.store.media_path(row["photo"])

        try:
            if photo:
                with photo.open("rb") as stream:
                    response = requests.post(
                        endpoint + "sendPhoto",
                        data={"chat_id": chat_id, "caption": text},
                        files={"photo": stream}, timeout=(4, 8),
                    )
            else:
                response = requests.post(
                    endpoint + "sendMessage",
                    data={"chat_id": chat_id, "text": text}, timeout=(4, 8),
                )
            status = "Đã gửi" if response.ok and response.json().get("ok") else "Gửi lỗi"
        except (requests.RequestException, OSError, ValueError):
            status = "Gửi lỗi"

        self.store.set_telegram(row["id"], status)

    def close(self):
        self.executor.shutdown(wait=True)