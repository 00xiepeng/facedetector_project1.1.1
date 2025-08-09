import os
import sys
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

BASE = os.path.abspath(os.path.join(__file__, '..', '..'))
sys.path.append(BASE)

from utils.blacklist_manager import load_blacklist, add_entry, remove_entry

EMP_DIR      = os.path.join(BASE, 'data', 'employees')
BL_PHOTO_DIR = os.path.join(BASE, 'data', 'blacklist_photos')
os.makedirs(BL_PHOTO_DIR, exist_ok=True)

class BlacklistGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("黑名单管理")
        self.geometry("700x450")

        cols = ("ID","姓名","岗位","违规原因")
        self.tree = ttk.Treeview(self, columns=cols, show='headings')
        for c in cols:
            self.tree.heading(c, text=c); self.tree.column(c, width=150)
        self.tree.pack(fill='both', expand=True, padx=10, pady=10)

        bf = tk.Frame(self); bf.pack(pady=5)
        tk.Button(bf, text="添加",           command=self.open_add).pack(side='left', padx=5)
        tk.Button(bf, text="导入照片",       command=self.import_photos).pack(side='left', padx=5)
        tk.Button(bf, text="解除并移回员工", command=self.unblacklist).pack(side='left', padx=5)
        tk.Button(bf, text="删除条目",       command=self.delete_selected).pack(side='left', padx=5)

        self.load_data()

    def load_data(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        for e in load_blacklist():
            self.tree.insert('', 'end', values=(e["id"],e["name"],e["position"],e["reason"]))

    def open_add(self):
        win = tk.Toplevel(self); win.title("添加黑名单"); win.geometry("300x260")
        tk.Label(win, text="编号").pack();    id_var=tk.StringVar();   tk.Entry(win,textvariable=id_var).pack(fill='x',padx=10)
        tk.Label(win, text="姓名").pack();    name_var=tk.StringVar(); tk.Entry(win,textvariable=name_var).pack(fill='x',padx=10)
        tk.Label(win, text="岗位").pack();    pos_var=tk.StringVar();  tk.Entry(win,textvariable=pos_var).pack(fill='x',padx=10)
        tk.Label(win, text="违规原因").pack(); reason_var=tk.StringVar(); tk.Entry(win,textvariable=reason_var).pack(fill='x',padx=10)
        def on_add():
            emp_id = id_var.get().strip(); name = name_var.get().strip()
            pos = pos_var.get().strip(); reason = reason_var.get().strip()
            if not emp_id or not name or not reason:
                messagebox.showwarning("输入错误", "编号、姓名、违规原因都不能为空。")
                return
            add_entry(emp_id, name, pos, reason)
            messagebox.showinfo("添加成功", f"{name} 已加入黑名单")
            win.destroy(); self.load_data()
        tk.Button(win, text="确认添加", command=on_add).pack(pady=10)

    def import_photos(self):
        sel = self.tree.selection()
        if not sel: messagebox.showwarning("请选择", "请先选中一条记录"); return
        emp_id, name, *_ = self.tree.item(sel[0])['values']
        folder = filedialog.askdirectory(title="选择照片文件夹")
        if not folder: return
        dst = os.path.join(BL_PHOTO_DIR, f"{emp_id}_{name}")
        os.makedirs(dst, exist_ok=True)
        cnt = 0
        for fn in os.listdir(folder):
            if fn.lower().endswith(('.jpg','.jpeg','.png')):
                try: shutil.copy2(os.path.join(folder,fn), os.path.join(dst,fn)); cnt+=1
                except: pass
        messagebox.showinfo("导入完成", f"已导入 {cnt} 张照片到：\n{dst}")

    def unblacklist(self):
        sel = self.tree.selection()
        if not sel: messagebox.showwarning("请选择", "请先选中一条记录"); return
        emp_id, name, *_ = self.tree.item(sel[0])['values']
        remove_entry(emp_id)
        # 移回员工库
        src = os.path.join(BL_PHOTO_DIR, f"{emp_id}_{name}")
        dst = os.path.join(EMP_DIR, f"{emp_id}_{name}")
        if os.path.isdir(src):
            os.makedirs(EMP_DIR, exist_ok=True)
            os.replace(src, dst)
        messagebox.showinfo("已解除", f"{name} 已解除黑名单并移回员工库")
        self.load_data()

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel: messagebox.showwarning("请选择", "请先选中一条记录"); return
        emp_id, name, *_ = self.tree.item(sel[0])['values']
        remove_entry(emp_id)
        # 同步删除照片
        folder = os.path.join(BL_PHOTO_DIR, f"{emp_id}_{name}")
        if os.path.isdir(folder):
            shutil.rmtree(folder)
        messagebox.showinfo("删除成功", f"{name} 黑名单条目及照片已删除")
        self.load_data()

if __name__ == "__main__":
    app = BlacklistGUI()
    app.mainloop()
