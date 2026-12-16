# основной файл для запуска приложения
# здесь пока что прототип апи от великого вайбкодера
from prototype_api import UserPostsApp
import tkinter as tk
if __name__ == "__main__":
    root = tk.Tk()

    app = UserPostsApp(root)

    root.mainloop()
