from concurrent.futures import ThreadPoolExecutor

import requests

from app.config import LABELS, telegram_credentials


class TelegramNotifier:
    def __init__(self, store, allow_video):
        self.store = store
        self.allow_video = allow_video
        self.token, self.chat_id = telegram_credentials()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="telegram")

    def initial_status(self, source):
        if source == "Video" and not self.allow_video:
            return "Tắt cho video"
        return "Chờ gửi" if self.token and self.chat_id else "Chưa cấu hình"

    def submit(self, row):
        if row["telegram"] == "Chờ gửi":
            self.executor.submit(self.send, row)

    def send(self, row):
        label = LABELS.get(row["kind"], row["kind"])
        text = f'{label}\n{row["occurred_at"]}\nNguồn: {row["source"]}'
        endpoint = f"https://api.telegram.org/bot{self.token}/"
        photo = self.store.media_path(row["photo"])

        try:
            if photo:
                with photo.open("rb") as stream:
                    response = requests.post(
                        endpoint + "sendPhoto",
                        data={"chat_id": self.chat_id, "caption": text},
                        files={"photo": stream}, timeout=(4, 8),
                    )
            else:
                response = requests.post(
                    endpoint + "sendMessage",
                    data={"chat_id": self.chat_id, "text": text}, timeout=(4, 8),
                )
            status = "Đã gửi" if response.ok and response.json().get("ok") else "Gửi lỗi"
        except (requests.RequestException, OSError, ValueError):
            status = "Gửi lỗi"

        self.store.set_telegram(row["id"], status)

    def close(self):
        self.executor.shutdown(wait=True)