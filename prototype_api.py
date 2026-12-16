# прототип апи. здесь просто прототип работает через фастапи, потом изменим на наши реализации
# (александров, чё ты тут написал?!)
import tkinter as tk
from tkinter import ttk, messagebox
import requests
import threading

BASE_URL = "https://jsonplaceholder.typicode.com"


class UserPostsApp:

    def __init__(self, root):
        self.root = root
        self.root.title("User Posts and Comments")
        self.root.geometry("1000x700")

        self.create_widgets()

    def create_widgets(self):


        top_frame = ttk.Frame(self.root, padding=10)
        top_frame.pack(fill="x")

        ttk.Label(
            top_frame,
            text="ID пользователя:"
        ).pack(side="left", padx=5)

        self.user_id = tk.StringVar(value="1")

        self.user_combo = ttk.Combobox(
            top_frame,
            textvariable=self.user_id,
            values=[str(i) for i in range(1, 11)],
            width=10,
            state="normal"
        )
        self.user_combo.pack(side="left", padx=5)

        self.load_button = ttk.Button(
            top_frame,
            text="Загрузить данные",
            command=self.load_data
        )
        self.load_button.pack(side="left", padx=10)


        self.status = ttk.Label(
            self.root,
            text="Выберите пользователя"
        )
        self.status.pack(pady=5)

        # Область отображения
        tree_frame = ttk.Frame(self.root, padding=10)
        tree_frame.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(
            tree_frame,
            columns=("type", "email"),
            show="tree headings"
        )

        self.tree.heading("#0", text="Посты и комментарии")
        self.tree.heading("type", text="Тип")
        self.tree.heading("email", text="Email")

        self.tree.column("#0", width=650)
        self.tree.column("type", width=130)
        self.tree.column("email", width=200)

        scrollbar = ttk.Scrollbar(
            tree_frame,
            orient="vertical",
            command=self.tree.yview
        )

        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def load_data(self):

        try:
            user_id = int(self.user_id.get())

            if not 1 <= user_id <= 10:
                raise ValueError

        except ValueError:
            messagebox.showerror(
                "Ошибка",
                "Введите ID пользователя от 1 до 10"
            )
            return

        self.load_button.config(state="disabled")
        self.status.config(text="Загрузка данных...")

        self.tree.delete(*self.tree.get_children())


        thread = threading.Thread(
            target=self.fetch_data,
            args=(user_id,),
            daemon=True
        )
        thread.start()

    def fetch_data(self, user_id):

        try:

            response = requests.get(
                f"{BASE_URL}/posts",
                params={"userId": user_id},
                timeout=15
            )
            response.raise_for_status()

            posts = response.json()

            result = []


            for post in posts:
                response = requests.get(
                    f"{BASE_URL}/posts/{post['id']}/comments",
                    timeout=15
                )
                response.raise_for_status()

                comments = response.json()

                result.append({
                    "post": post,
                    "comments": comments
                })


            self.root.after(
                0,
                lambda: self.display_data(user_id, result)
            )

        except requests.RequestException as error:

            self.root.after(
                0,
                lambda: self.show_error(str(error))
            )

    def display_data(self, user_id, data):

        self.tree.delete(*self.tree.get_children())

        for item in data:

            post = item["post"]
            comments = item["comments"]


            post_node = self.tree.insert(
                "",
                "end",
                text=f"Пост #{post['id']}: {post['title']}",
                values=("POST", "")
            )


            self.tree.insert(
                post_node,
                "end",
                text=f"Текст: {post['body']}",
                values=("Содержание", "")
            )


            comments_node = self.tree.insert(
                post_node,
                "end",
                text=f"Комментарии ({len(comments)})",
                values=("COMMENTS", "")
            )

            for comment in comments:
                comment_node = self.tree.insert(
                    comments_node,
                    "end",
                    text=f"{comment['name']}",
                    values=("COMMENT", comment["email"])
                )

                self.tree.insert(
                    comment_node,
                    "end",
                    text=f"Текст: {comment['body']}",
                    values=("Содержание", "")
                )


            self.tree.item(post_node, open=True)

        self.status.config(
            text=f"Пользователь ID: {user_id} | "
                 f"Постов: {len(data)}"
        )

        self.load_button.config(state="normal")

    def show_error(self, error):

        self.load_button.config(state="normal")
        self.status.config(text="Ошибка загрузки")

        messagebox.showerror(
            "Ошибка API",
            error
        )