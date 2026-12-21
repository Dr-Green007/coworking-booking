# настройки десктопного приложения. ПОМЕТКА! Оно не запускает! Просто настройки! Основной запуск - main.py
import requests
import keyring


API_URL = "http://127.0.0.1:8000"
SERVICE_NAME = "CoworkingBooking"
ACCOUNT_NAME = "auth_token"


class DesktopAPI:

    def save_token(self, token):
        keyring.set_password(
            SERVICE_NAME,
            ACCOUNT_NAME,
            token
        )

    def get_token(self):
        return keyring.get_password(
            SERVICE_NAME,
            ACCOUNT_NAME
        )

    def delete_token(self):
        keyring.delete_password(
            SERVICE_NAME,
            ACCOUNT_NAME
        )

    def register(self, login, email, password, full_name):
        try:
            response = requests.post(
                f"{API_URL}/register",
                json={
                    "login": login,
                    "email": email,
                    "password": password,
                    "full_name": full_name
                },
                timeout=10
            )

            response.raise_for_status()
            result = response.json()

            self.save_token(result["access_token"])

            return {
                "ok": True,
                "message": result["message"],
                "login": result["login"]
            }

        except requests.RequestException as error:
            message = "Ошибка соединения с сервером"

            if error.response is not None:
                try:
                    message = error.response.json().get(
                        "detail", message
                    )
                except ValueError:
                    pass

            return {"ok": False, "message": message}

    def login(self, login, password):
        try:
            response = requests.post(
                f"{API_URL}/login",
                json={
                    "login": login,
                    "password": password
                },
                timeout=10
            )

            response.raise_for_status()
            result = response.json()

            self.save_token(result["access_token"])

            return {
                "ok": True,
                "message": result["message"],
                "login": result["login"]
            }

        except requests.RequestException as error:
            message = "Ошибка соединения с сервером"

            if error.response is not None:
                try:
                    message = error.response.json().get(
                        "detail", message
                    )
                except ValueError:
                    pass

            return {"ok": False, "message": message}

    def check_session(self):
        token = self.get_token()

        if not token:
            return {"ok": False}

        try:
            response = requests.get(
                f"{API_URL}/me",
                headers={
                    "Authorization": f"Bearer {token}"
                },
                timeout=10
            )

            response.raise_for_status()

            return {
                "ok": True,
                "user": response.json()
            }

        except requests.RequestException:
            self.delete_token()
            return {"ok": False}

    def logout(self):
        token = self.get_token()

        if token:
            try:
                requests.post(
                    f"{API_URL}/logout",
                    headers={
                        "Authorization": f"Bearer {token}"
                    },
                    timeout=10
                )
            finally:
                self.delete_token()

        return {"ok": True, "message": "Вы вышли из аккаунта"}