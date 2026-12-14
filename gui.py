"""Desktop front end for the same report pipeline as the CLI."""

from concurrent.futures import ThreadPoolExecutor
import logging
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from app import generate_report


class ReportWindow:
    def __init__(self, root):
        self.root = root
        root.title("Excel Report Automator")
        root.minsize(590, 365)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.inputs = []
        panel = ttk.Frame(root, padding=22)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="売上レポートを作成", font=("", 16, "bold")).pack(anchor="w")
        ttk.Label(panel, text="CSV・XLSX またはフォルダを追加してください。").pack(anchor="w", pady=8)
        self.listbox = tk.Listbox(panel, height=7, selectmode="extended")
        self.listbox.pack(fill="both", expand=True)
        bar = ttk.Frame(panel)
        bar.pack(fill="x", pady=10)
        self.buttons = []
        for label, action in [("ファイルを追加", self.files), ("フォルダを追加", self.folder),
                              ("選択を削除", self.remove), ("保存先を選んで生成", self.start)]:
            button = ttk.Button(bar, text=label, command=action)
            button.pack(side="left" if action != self.start else "right", padx=3)
            self.buttons.append(button)
        self.status = tk.StringVar(value="入力待ち")
        ttk.Label(panel, textvariable=self.status, wraplength=530).pack(anchor="w")

    def add(self, paths):
        for path in paths:
            if path and Path(path) not in self.inputs:
                self.inputs.append(Path(path))
                self.listbox.insert("end", path)
        self.status.set(f"選択中のファイル・フォルダ  {len(self.inputs)} 件")

    def files(self):
        self.add(filedialog.askopenfilenames(filetypes=[("売上データ", "*.csv *.xlsx")]))

    def folder(self):
        self.add([filedialog.askdirectory()])

    def remove(self):
        for index in reversed(self.listbox.curselection()):
            self.inputs.pop(index)
            self.listbox.delete(index)
        self.add([])

    def start(self):
        if self.job:
            return
        if not self.inputs:
            self.status.set("先にファイルまたはフォルダを追加してください。")
            return
        path = filedialog.asksaveasfilename(initialfile="report.xlsx", defaultextension=".xlsx",
                                            filetypes=[("Excel", "*.xlsx")], confirmoverwrite=True)
        if not path:
            return
        for button in self.buttons:
            button.state(["disabled"])
        self.status.set("集計中…")
        self.job = self.pool.submit(generate_report, self.inputs.copy(), Path(path))
        self.poll()

    def poll(self):
        if not self.job.done():
            self.root.after(100, self.poll)
            return
        try:
            self.status.set(f"保存しました  {self.job.result()}")
        except Exception as exc:
            logging.exception("帳票生成に失敗")
            self.status.set("入力と保存先を確認してください。")
            messagebox.showerror("帳票を作成できませんでした", str(exc))
        finally:
            self.job = None
            for button in self.buttons:
                button.state(["!disabled"])

    def close(self):
        if self.job:
            self.status.set("生成が終わるまでお待ちください。")
            return
        self.pool.shutdown()
        self.root.destroy()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    window = tk.Tk()
    ReportWindow(window)
    window.mainloop()
