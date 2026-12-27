"""Tkinter desktop shell.

The only rule here: **never touch Tk from a worker thread**.  Workers push
``(kind, ...)`` tuples onto a queue; the main thread drains it in ``after`` ticks.
The previous version inserted text directly from a background thread, which
works until it doesn't (random crashes, garbled text, especially on macOS).
"""

from __future__ import annotations

import queue
import threading

import customtkinter as ctk

from ..engine import DialogEngine
from ..search import SearchHit, format_hits

POLL_MS = 80


class PhilosopherApp:
    def __init__(self, engine: DialogEngine, searcher=None) -> None:
        self.engine = engine
        self.searcher = searcher
        self._queue: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._pending_hits: list[SearchHit] = []
        self._busy = False
        self._started: set[str] = set()
        self._build()

    # -- layout ------------------------------------------------------------
    def _build(self) -> None:
        ctk.set_appearance_mode("dark")
        self.window = ctk.CTk()
        self.window.title("Philosopher Once Said...")
        self.window.geometry("1000x700")
        self.window.minsize(820, 560)

        left = ctk.CTkFrame(self.window, width=220)
        left.pack(side="left", fill="y", padx=(12, 6), pady=12)
        ctk.CTkLabel(left, text="对话哲学家", font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(12, 6))

        self._selected: dict[str, ctk.BooleanVar] = {}
        for name, agent in self.engine.agents.items():
            var = ctk.BooleanVar(value=False)
            self._selected[name] = var
            ctk.CTkCheckBox(left, text=f"{agent.display_name}", variable=var).pack(anchor="w", padx=14, pady=4)

        ctk.CTkLabel(left, text="网络检索", font=ctk.CTkFont(size=13, weight="bold")).pack(pady=(18, 4))
        self.search_entry = ctk.CTkEntry(left, placeholder_text="关键词")
        self.search_entry.pack(fill="x", padx=12, pady=4)
        self.search_button = ctk.CTkButton(left, text="检索", command=self._search_clicked)
        self.search_button.pack(fill="x", padx=12, pady=(0, 4))

        self.status = ctk.CTkLabel(left, text="未载入检索资料", wraplength=190, justify="left", text_color="gray70")
        self.status.pack(fill="x", padx=12, pady=(0, 12))

        ctk.CTkButton(left, text="清空对话", fg_color="transparent", border_width=1, command=self._clear).pack(
            fill="x", padx=12, pady=(0, 12)
        )

        right = ctk.CTkFrame(self.window)
        right.pack(side="right", fill="both", expand=True, padx=(6, 12), pady=12)

        self.chat = ctk.CTkTextbox(right, wrap="word")
        self.chat.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        self.chat.configure(state="disabled")

        input_row = ctk.CTkFrame(right)
        input_row.pack(fill="x", padx=12, pady=(0, 12))

        self.input = ctk.CTkTextbox(input_row, height=72, wrap="word")
        self.input.pack(side="left", fill="both", expand=True, padx=(0, 8))

        buttons = ctk.CTkFrame(input_row, fg_color="transparent")
        buttons.pack(side="right", fill="y")
        self.send_button = ctk.CTkButton(buttons, text="发送", width=88, command=self._send_clicked)
        self.send_button.pack(pady=(0, 6))
        self.stop_button = ctk.CTkButton(buttons, text="停止", width=88, fg_color="transparent", border_width=1,
                                         command=self._stop.set)
        self.stop_button.pack()

        self.input.bind("<Control-Return>", lambda _event: self._send_clicked())
        self._append(f"模型：{self.engine.model}\n选择哲学家后开始对话；Ctrl+Enter 发送。\n\n")

    # -- helpers -----------------------------------------------------------
    def _append(self, text: str) -> None:
        self.chat.configure(state="normal")
        self.chat.insert("end", text)
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def _drain(self) -> None:
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                break

            kind = item[0]
            if kind == "chunk":
                _, name, text = item
                if name not in self._started:
                    self._started.add(name)
                    self._append(f"{self.engine.display_name(name)}：")
                self._append(text)
            elif kind == "done":
                self._append("\n\n")
            elif kind == "error":
                _, name, message = item
                self._append(f"\n[{name} 出错] {message}\n\n")
            elif kind == "search":
                self._append("\n" + item[1] + "\n\n")
            elif kind == "info":
                self._append(str(item[1]) + "\n")
            elif kind == "status":
                self.status.configure(text=str(item[1]))
            elif kind == "idle":
                self._busy = False
                self.send_button.configure(state="normal")
                self.input.focus_set()

        self.window.after(POLL_MS, self._drain)

    # -- actions -----------------------------------------------------------
    def _send_clicked(self) -> None:
        text = self.input.get("1.0", "end-1c").strip()
        names = [name for name, var in self._selected.items() if var.get()]

        if self._busy:
            return
        if not text:
            self._append("先写点什么再发送。\n")
            return
        if not names:
            self._append("至少选择一位哲学家。\n")
            return

        self._append(f"你：{text}\n")
        self.input.delete("1.0", "end")
        self._busy = True
        self._stop.clear()
        self._started.clear()
        self.send_button.configure(state="disabled")

        retrieved = list(self._pending_hits)
        threading.Thread(target=self._worker, args=(names, text, retrieved), daemon=True).start()

    def _worker(self, names: list[str], text: str, retrieved: list[SearchHit]) -> None:
        try:
            for name in names:
                if self._stop.is_set():
                    self._queue.put(("info", "\n[已停止]"))
                    break
                pieces: list[str] = []
                try:
                    for chunk in self.engine.stream(name, text, retrieved=retrieved or None):
                        if self._stop.is_set():
                            break
                        pieces.append(chunk)
                        self._queue.put(("chunk", name, chunk))
                except Exception as exc:  # noqa: BLE001 - surfaced to the user
                    self._queue.put(("error", name, str(exc)))
                    continue
                answer = "".join(pieces)
                if answer:
                    self.engine.commit(name, text, answer)
                self._queue.put(("done", name, answer))
        finally:
            self._queue.put(("idle",))

    def _search_clicked(self) -> None:
        if self.searcher is None:
            self._append("\n未启用检索：在 .env 里设置 SEARCH_PROVIDER=playwright 或 tavily。\n")
            return
        query = self.search_entry.get().strip()
        if not query:
            return
        self._append(f"\n[检索] {query}\n")
        self.status.configure(text="检索中…")
        threading.Thread(target=self._search_worker, args=(query,), daemon=True).start()

    def _search_worker(self, query: str) -> None:
        try:
            hits = self.searcher.search(query)
        except Exception as exc:  # noqa: BLE001
            self._queue.put(("info", f"检索失败：{exc}"))
            self._queue.put(("status", "检索失败"))
            return

        self._pending_hits = list(hits)
        self._queue.put(("status", f"已载入 {len(hits)} 条资料"))
        self._queue.put(("info", f"已载入 {len(hits)} 条资料，会随下一次提问一起发送（不写入历史）。"))
        if hits:
            self._queue.put(("search", format_hits(hits)))

    def _clear(self) -> None:
        self.engine.reset()
        self._pending_hits = []
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self.status.configure(text="未载入检索资料")

    def run(self) -> None:
        self.window.after(POLL_MS, self._drain)
        self.window.mainloop()


def main(engine: DialogEngine, searcher=None) -> None:
    PhilosopherApp(engine, searcher).run()
