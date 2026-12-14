import os
import sys
import time

import pytest
from openpyxl import load_workbook

import app


@pytest.mark.skipif(sys.platform == "linux" and not os.getenv("DISPLAY"), reason="requires X display")
def test_gui_report(tmp_path, monkeypatch):
    if not os.getenv("CI"):
        pytest.importorskip("tkinter", exc_type=ImportError)
    import gui
    root = gui.tk.Tk()
    root.withdraw()
    screen = gui.ReportWindow(root)
    output = tmp_path / "gui.xlsx"
    monkeypatch.setattr(gui.filedialog, "asksaveasfilename", lambda **kw: str(output))
    errors = []
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *args: errors.append(args))
    screen.start()
    assert screen.job is None
    screen.add([str(app.DATA_FILE), str(app.DATA_FILE), str(tmp_path)])
    screen.listbox.selection_set(1)
    screen.remove()
    assert screen.inputs == [app.DATA_FILE]
    screen.start()
    deadline = time.monotonic() + 15
    while screen.job and time.monotonic() < deadline:
        root.update()
        time.sleep(0.02)
    assert screen.job is None
    assert not errors
    assert load_workbook(output).active["B2"].value == 62100
    assert screen.buttons[-1].instate(["!disabled"])
    screen.close()
