import random
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
import io
try:
    from tkinterdnd2 import TkinterDnD
    DND_AVAILABLE = True
except ImportError:
    DND_AVAILABLE = False


MAX_RETRIES = 20


#Mode switcher
def algo_bitflip(data, flips):
    buf = bytearray(data)
    for _ in range(flips):
        i = random.randrange(len(buf))
        b = random.randrange(8)
        buf[i] ^= (1 << b)
    return bytes(buf)
def algo_invert_chunks(data, chunk_len, count, allow_overlap):
    buf = bytearray(data)
    size = len(buf)
    used = []
    for _ in range(count):
        if chunk_len >= size:
            break
        for _ in range(50):
            start = random.randrange(0, size - chunk_len)
            end = start + chunk_len

            if not allow_overlap and any(not (end <= s or start >= e) for s, e in used):
                continue

            used.append((start, end))
            for i in range(start, end):
                buf[i] = 255 - buf[i]
            break

    return bytes(buf)


def algo_reverse_chunks(data, chunk_len, count, allow_overlap):
    buf = bytearray(data)
    size = len(buf)
    used = []

    for _ in range(count):
        if chunk_len >= size:
            break

        for _ in range(50):
            start = random.randrange(0, size - chunk_len)
            end = start + chunk_len

            if not allow_overlap and any(not (end <= s or start >= e) for s, e in used):
                continue

            used.append((start, end))
            buf[start:end] = reversed(buf[start:end])
            break

    return bytes(buf)


def algo_duplicate_chunks(data, chunk_len, count, allow_overlap):
    buf = bytearray(data)
    size = len(buf)
    used = []

    for _ in range(count):
        if chunk_len >= size:
            break

        for _ in range(50):
            src = random.randrange(0, size - chunk_len)
            dst = random.randrange(0, len(buf) + 1)
            src_end = src + chunk_len
            dst_end = dst + chunk_len

            if not allow_overlap:
                if not (dst_end <= src or dst >= src_end):
                    continue

            chunk = buf[src:src_end]
            buf[dst:dst] = chunk
            used.append((src, src_end))
            size = len(buf)
            break

    return bytes(buf)
#UI
class BitFlipGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("QuickGlitch")
        self.root.geometry("1150x680")

        self.original_bytes = None
        self.current_bytes = None
        self.last_valid_bytes = None

        self.build_ui()

    def build_ui(self):
        controls = tk.Frame(self.root)
        controls.pack(pady=5)

        tk.Button(controls, text="Select Image", command=self.load_image).grid(row=0, column=0, padx=5)

        tk.Label(controls, text="Algorithm:").grid(row=0, column=1)
        self.algo_var = tk.StringVar(value="Bit Flip")
        tk.OptionMenu(
            controls,
            self.algo_var,
            "Bit Flip",
            "Invert Chunk",
            "Reverse Chunk",
            "Duplicate Chunk"
        ).grid(row=0, column=2, padx=5)

        tk.Label(controls, text="Bit flips:").grid(row=0, column=3)
        self.flip_var = tk.IntVar(value=1)
        tk.Spinbox(controls, from_=1, to=100000, textvariable=self.flip_var, width=8).grid(row=0, column=4)

        tk.Label(controls, text="Chunk length (bytes):").grid(row=1, column=1)
        self.chunk_len_var = tk.IntVar(value=32)
        tk.Spinbox(controls, from_=1, to=100000, textvariable=self.chunk_len_var, width=8).grid(row=1, column=2)

        tk.Label(controls, text="Chunk count:").grid(row=1, column=3)
        self.chunk_count_var = tk.IntVar(value=1)
        tk.Spinbox(controls, from_=1, to=10000, textvariable=self.chunk_count_var, width=8).grid(row=1, column=4)

        self.overlap_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            controls,
            text="Allow overlap",
            variable=self.overlap_var
        ).grid(row=1, column=5, padx=10)

        self.reset_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            controls,
            text="Reset before apply",
            variable=self.reset_var
        ).grid(row=0, column=5, padx=10)

        tk.Button(controls, text="Apply", command=self.apply_algo).grid(row=0, column=6, padx=5)

        self.revert_btn = tk.Button(controls, text="Revert", command=self.revert, state=tk.DISABLED)
        self.revert_btn.grid(row=0, column=7, padx=5)

        self.export_btn = tk.Button(controls, text="Export", command=self.export_image, state=tk.DISABLED)
        self.export_btn.grid(row=0, column=8, padx=5)

        self.status = tk.Label(self.root, text="Load an image to begin", fg="blue")
        self.status.pack(pady=5)

        preview = tk.Frame(self.root)
        preview.pack(expand=True, fill=tk.BOTH)

        tk.Label(preview, text="Original").grid(row=0, column=0)
        tk.Label(preview, text="Modified").grid(row=0, column=1)

        self.orig_label = tk.Label(preview)
        self.orig_label.grid(row=1, column=0, padx=10)

        self.mod_label = tk.Label(preview)
        self.mod_label.grid(row=1, column=1, padx=10)

    # ---------- Core ----------

    def load_image(self):
        path = filedialog.askopenfilename(
            filetypes=[("Images", "*.jpg *.jpeg")]
        )
        if not path:
            return

        with open(path, "rb") as f:
            self.original_bytes = f.read()

        self.current_bytes = self.original_bytes
        self.last_valid_bytes = self.original_bytes

        self.export_btn.config(state=tk.NORMAL)
        self.revert_btn.config(state=tk.DISABLED)

        self.show_images(self.original_bytes, self.original_bytes)
        self.status.config(text="Image loaded", fg="green")

    def apply_algo(self):
        if not self.original_bytes:
            return

        base = self.original_bytes if self.reset_var.get() else self.current_bytes
        algo = self.algo_var.get()

        for attempt in range(1, MAX_RETRIES + 1):
            if algo == "Bit Flip":
                candidate = algo_bitflip(base, self.flip_var.get())
            elif algo == "Invert Chunk":
                candidate = algo_invert_chunks(
                    base, self.chunk_len_var.get(),
                    self.chunk_count_var.get(), self.overlap_var.get()
                )
            elif algo == "Reverse Chunk":
                candidate = algo_reverse_chunks(
                    base, self.chunk_len_var.get(),
                    self.chunk_count_var.get(), self.overlap_var.get()
                )
            else:
                candidate = algo_duplicate_chunks(
                    base, self.chunk_len_var.get(),
                    self.chunk_count_var.get(), self.overlap_var.get()
                )

            if self.try_show(candidate):
                self.last_valid_bytes = self.current_bytes
                self.current_bytes = candidate
                self.revert_btn.config(state=tk.NORMAL)
                self.status.config(
                    text=f"{algo} applied (attempt {attempt})",
                    fg="green"
                )
                return

            del candidate

        self.status.config(
            text="Failed to produce image.Try again or decrease settings",
            fg="red"
        )

    def revert(self):
        if self.last_valid_bytes:
            self.current_bytes = self.last_valid_bytes
            self.show_images(self.original_bytes, self.current_bytes)
            self.status.config(text="Reverted", fg="blue")

    # ---------- Export ----------

    def export_image(self):
        choice = messagebox.askyesnocancel(
            "Export",
            "YES = Save as is\nNO = Save as BMP"
        )
        if choice is None:
            return

        if choice:
            path = filedialog.asksaveasfilename(defaultextension=".jpg")
            if path:
                with open(path, "wb") as f:
                    f.write(self.current_bytes)
        else:
            try:
                with Image.open(io.BytesIO(self.current_bytes)) as img:
                    path = filedialog.asksaveasfilename(defaultextension=".bmp")
                    if path:
                        img.save(path, format="BMP")
            except Exception:
                messagebox.showerror("Export failed", "Image too corrupted to convert")
#Preview
    def try_show(self, data):
        try:
            with Image.open(io.BytesIO(data)) as img:
                img.verify()
            self.show_images(self.original_bytes, data)
            return True
        except Exception:
            return False

    def show_images(self, orig_bytes, mod_bytes):
        with Image.open(io.BytesIO(orig_bytes)) as o, \
             Image.open(io.BytesIO(mod_bytes)) as m:

            o.thumbnail((500, 500))
            m.thumbnail((500, 500))

            self.oimg = ImageTk.PhotoImage(o)
            self.mimg = ImageTk.PhotoImage(m)

            self.orig_label.config(image=self.oimg)
            self.mod_label.config(image=self.mimg)

if __name__ == "__main__":
    root = TkinterDnD.Tk() if DND_AVAILABLE else tk.Tk()
    BitFlipGUI(root)
    root.mainloop()
