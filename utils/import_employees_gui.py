import os
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox

# 项目根目录和员工照片存放目录
BASE = os.path.abspath(os.path.join(__file__, '..', '..'))
EMP_DIR = os.path.join(BASE, 'data', 'employees')

class ImportEmployeesGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("导入员工照片")
        self.geometry("500x250")
        self.resizable(False, False)

        # 变量
        self.src_var  = tk.StringVar()
        self.id_var   = tk.StringVar()
        self.name_var = tk.StringVar()

        # 布局
        tk.Label(self, text="源照片文件夹:").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        tk.Entry(self, textvariable=self.src_var).grid(row=0, column=1, padx=5, pady=5, sticky="we")
        tk.Button(self, text="选择", command=self.select_folder).grid(row=0, column=2, padx=5, pady=5)

        tk.Label(self, text="员工编号:").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        tk.Entry(self, textvariable=self.id_var).grid(row=1, column=1, columnspan=2, padx=5, pady=5, sticky="we")

        tk.Label(self, text="员工姓名:").grid(row=2, column=0, sticky="e", padx=5, pady=5)
        tk.Entry(self, textvariable=self.name_var).grid(row=2, column=1, columnspan=2, padx=5, pady=5, sticky="we")

        btn = tk.Button(self, text="一键导入", bg="#4CAF50", fg="white", command=self.import_photos)
        btn.grid(row=3, column=0, columnspan=3, pady=20)

        # 列配置
        self.grid_columnconfigure(1, weight=1)

    def select_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.src_var.set(folder)

    def import_photos(self):
        src    = self.src_var.get().strip()
        emp_id = self.id_var.get().strip()
        name   = self.name_var.get().strip()
        if not os.path.isdir(src) or not emp_id or not name:
            messagebox.showwarning("输入错误", "请先选择有效的源文件夹，并填写编号和姓名。")
            return

        dst_root = os.path.join(EMP_DIR, f"{emp_id}_{name}")
        os.makedirs(dst_root, exist_ok=True)
        count = 0
        for fname in os.listdir(src):
            if fname.lower().endswith(('.jpg', '.jpeg', '.png')):
                src_f = os.path.join(src, fname)
                ext   = os.path.splitext(fname)[1]
                dst_f = os.path.join(dst_root, f"{emp_id}_{name}_{count:03d}{ext}")
                try:
                    shutil.copy2(src_f, dst_f)
                    count += 1
                except Exception:
                    continue

        if count > 0:
            messagebox.showinfo("导入成功", f"已成功导入 {count} 张照片到：\n{dst_root}")
        else:
            messagebox.showerror("导入失败", "在源文件夹中未找到符合格式的图片文件。")

if __name__ == "__main__":
    ImportEmployeesGUI().mainloop()
