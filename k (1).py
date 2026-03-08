import base64
import io
import os
import threading
from socket import socket, AF_INET, SOCK_STREAM

from customtkinter import *
from tkinter import filedialog
from PIL import Image

HOST = "127.0.0.1"
PORT = 80


class ChatApp(CTk):

    def __init__(self):
        super().__init__()

        self.geometry("800x650")
        self.title("Chat")
        self.configure(fg_color="#0f0f0f")

        self.sock = socket(AF_INET, SOCK_STREAM)
        self.sock.connect((HOST, PORT))

        self.username = None
        self.images_cache = []

        self.show_auth_screen()

    # ================= AUTH =================

    def show_auth_screen(self):
        self.auth_frame = CTkFrame(self, fg_color="#121212", corner_radius=20)
        self.auth_frame.pack(expand=True)

        CTkLabel(
            self.auth_frame,
            text="Вхід у чат",
            font=("Arial", 28, "bold"),
            text_color="white"
        ).pack(pady=20)

        self.login_entry = CTkEntry(
            self.auth_frame,
            placeholder_text="Логін",
            width=250,
            corner_radius=12
        )
        self.login_entry.pack(pady=10)

        self.pass_entry = CTkEntry(
            self.auth_frame,
            placeholder_text="Пароль",
            show="*",
            width=250,
            corner_radius=12
        )
        self.pass_entry.pack(pady=10)

        CTkButton(
            self.auth_frame,
            text="Увійти",
            command=self.login,
            width=200,
            fg_color="#1f6aa5",
            hover_color="#144870",
            corner_radius=12
        ).pack(pady=10)

        CTkButton(
            self.auth_frame,
            text="Реєстрація",
            command=self.register,
            width=200,
            fg_color="#2a9d8f",
            hover_color="#1f7f73",
            corner_radius=12
        ).pack(pady=5)

        self.status_label = CTkLabel(self.auth_frame, text="")
        self.status_label.pack(pady=10)

    def login(self):
        username = self.login_entry.get()
        password = self.pass_entry.get()

        self.sock.send(f"LOGIN@{username}@{password}\n".encode())
        response = self.sock.recv(1024).decode().strip()

        if response == "LOGIN_OK":
            self.username = username
            self.auth_frame.destroy()
            self.build_chat()
            threading.Thread(target=self.receive_loop, daemon=True).start()
        else:
            self.status_label.configure(text="❌ Невірні дані", text_color="red")

    def register(self):
        username = self.login_entry.get()
        password = self.pass_entry.get()

        self.sock.send(f"REGISTER@{username}@{password}\n".encode())
        response = self.sock.recv(1024).decode().strip()

        if response == "REGISTER_OK":
            self.status_label.configure(text="✅ Зареєстровано!", text_color="green")
        else:
            self.status_label.configure(text="❌ Користувач існує", text_color="red")

    # ================= CHAT =================

    def build_chat(self):
        self.chat_frame = CTkScrollableFrame(
            self,
            fg_color="#161616",
            corner_radius=15
        )
        self.chat_frame.pack(fill="both", expand=True, padx=12, pady=12)

        bottom = CTkFrame(self, fg_color="#121212", corner_radius=12)
        bottom.pack(fill="x", padx=12, pady=10)

        self.entry = CTkEntry(
            bottom,
            placeholder_text="Напишіть повідомлення...",
            corner_radius=12
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=6, pady=6)

        CTkButton(
            bottom,
            text="📷",
            width=50,
            fg_color="#333",
            hover_color="#555",
            command=self.send_image
        ).pack(side="right", padx=6)

        CTkButton(
            bottom,
            text="➤",
            width=50,
            fg_color="#1f6aa5",
            hover_color="#144870",
            command=self.send_message
        ).pack(side="right")

    def add_message(self, text, author=None, image=None):
        is_self = (author == self.username)

        bubble = CTkFrame(
            self.chat_frame,
            fg_color="#1f6aa5" if is_self else "#2b2b2b",
            corner_radius=18
        )

        bubble.pack(
            anchor="e" if is_self else "w",
            pady=6,
            padx=8
        )

        if image:
            self.images_cache.append(image)
            CTkLabel(
                bubble,
                text=text,
                image=image,
                compound="top",
                wraplength=420,
                text_color="white"
            ).pack(padx=10, pady=6)
        else:
            CTkLabel(
                bubble,
                text=text,
                wraplength=420,
                text_color="white",
                justify="left"
            ).pack(padx=10, pady=6)

        # Auto-scroll to bottom
        self.chat_frame._parent_canvas.yview_moveto(1.0)

    # ================= SEND =================

    def send_message(self):
        msg = self.entry.get().strip()
        if not msg:
            return

        self.sock.send(f"TEXT@{msg}\n".encode())
        self.add_message(msg, self.username)
        self.entry.delete(0, END)

    def send_image(self):
        file_name = filedialog.askopenfilename()
        if not file_name:
            return

        with open(file_name, "rb") as f:
            raw = f.read()

        b64_data = base64.b64encode(raw).decode()
        short_name = os.path.basename(file_name)

        self.sock.send(f"IMAGE@{short_name}@{b64_data}\n".encode())

        pil_img = Image.open(file_name)
        img = CTkImage(light_image=pil_img, size=(300, 300))
        self.add_message(short_name, self.username, img)

    # ================= RECEIVE =================

    def receive_loop(self):
        buffer = ""
        while True:
            try:
                chunk = self.sock.recv(4096)
                if not chunk:
                    break

                buffer += chunk.decode()

                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    self.handle_line(line.strip())

            except Exception as e:
                print("Receive error:", e)
                break

    def handle_line(self, line):
        parts = line.split("@", 3)

        if parts[0] == "TEXT":
            self.after(0, self.add_message, parts[2], parts[1])

        elif parts[0] == "SYSTEM":
            self.after(0, self.add_message, f"🔔 {parts[1]}")

        elif parts[0] == "IMAGE":
            author = parts[1]
            filename = parts[2]
            img_data = base64.b64decode(parts[3])
            pil_img = Image.open(io.BytesIO(img_data))
            img = CTkImage(light_image=pil_img, size=(300, 300))

            self.after(0, self.add_message, filename, author, img)


if __name__ == "__main__":
    app = ChatApp()
    app.mainloop()