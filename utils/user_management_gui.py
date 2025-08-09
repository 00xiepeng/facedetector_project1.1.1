import os
import sys
import shutil
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

BASE = os.path.abspath(os.path.join(__file__, '..', '..'))
sys.path.append(BASE)
PYTHON = sys.executable

from utils.blacklist_manager    import load_blacklist, add_entry, remove_entry
from utils.import_employees_gui import ImportEmployeesGUI

EMP_DIR      = os.path.join(BASE, 'data', 'employees')
BL_JSON_DIR  = os.path.join(BASE, 'data', 'blacklist')
BL_PHOTO_DIR = os.path.join(BASE, 'data', 'blacklist_photos')
os.makedirs(EMP_DIR, exist_ok=True)
os.makedirs(BL_JSON_DIR, exist_ok=True)
os.makedirs(BL_PHOTO_DIR, exist_ok=True)

class UserManagementGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("用户管理")
        self.geometry("800x400")

        nb = ttk.Notebook(self)
        nb.pack(fill='both', expand=True, padx=10, pady=10)

        # Tab1: 导入员工照片
        f1 = ttk.Frame(nb); nb.add(f1, text='导入员工照片')
        ttk.Button(f1, text="打开导入窗口", command=self.open_import).pack(pady=20)

        # Tab2: 员工库管理
        f2 = ttk.Frame(nb); nb.add(f2, text='员工库管理')
        self.emp_list = tk.Listbox(f2)
        self.emp_list.pack(fill='both', expand=True, padx=10, pady=10)
        bf2 = ttk.Frame(f2); bf2.pack(pady=5)
        ttk.Button(bf2, text="刷新列表", command=self.load_employees).pack(side='left', padx=5)
        ttk.Button(bf2, text="加入黑名单", command=self.emp_to_blacklist).pack(side='left', padx=5)
        self.load_employees()

        # Tab3: 黑名单管理
        f3 = ttk.Frame(nb); nb.add(f3, text='黑名单管理')
        cols = ("ID","姓名","岗位","违规原因")
        self.bl_tree = ttk.Treeview(f3, columns=cols, show='headings')
        for c in cols:
            self.bl_tree.heading(c, text=c); self.bl_tree.column(c, width=150)
        self.bl_tree.pack(fill='both', expand=True, padx=10, pady=10)
        bf3 = ttk.Frame(f3); bf3.pack(pady=5)
        ttk.Button(bf3, text="刷新列表", command=self.load_blacklist).pack(side='left', padx=5)
        ttk.Button(bf3, text="解除黑名单", command=self.blacklist_to_emp).pack(side='left', padx=5)
        ttk.Button(bf3, text="删除条目",   command=self.delete_blacklist).pack(side='left', padx=5)
        self.load_blacklist()

    def load_employees(self):
        self.emp_list.delete(0, 'end')
        for d in sorted(os.listdir(EMP_DIR)):
            if os.path.isdir(os.path.join(EMP_DIR, d)):
                self.emp_list.insert('end', d)

    def emp_to_blacklist(self):
        sel = self.emp_list.curselection()
        if not sel:
            messagebox.showwarning("提示", "请先在员工列表中选择一名员工")
            return
        folder = self.emp_list.get(sel[0])
        emp_id, emp_name = folder.split('_',1) if '_' in folder else (folder, folder)
        reason = simpledialog.askstring("违规原因", f"请输入将“{emp_name}”加入黑名单的原因：", parent=self)
        if not reason:
            return
        # 写 JSON
        add_entry(emp_id, emp_name, '', reason)
        # 移动照片文件夹
        src = os.path.join(EMP_DIR, folder)
        dst = os.path.join(BL_PHOTO_DIR, folder)
        if os.path.isdir(src):
            os.replace(src, dst)
        messagebox.showinfo("完成", f"{emp_name} 已加入黑名单")
        self.load_employees()
        self.load_blacklist()

    def load_blacklist(self):
        for row in self.bl_tree.get_children():
            self.bl_tree.delete(row)
        for e in load_blacklist():
            self.bl_tree.insert('', 'end', values=(e["id"],e["name"],e["position"],e["reason"]))

    def blacklist_to_emp(self):
        sel = self.bl_tree.selection()
        if not sel:
            messagebox.showwarning("提示", "请先在黑名单列表中选择一条记录")
            return
        id_, name, _, _ = self.bl_tree.item(sel[0])['values']
        # 删除 JSON
        remove_entry(id_)
        # 移回员工文件夹
        folder = f"{id_}_{name}"
        src = os.path.join(BL_PHOTO_DIR, folder)
        dst = os.path.join(EMP_DIR, folder)
        if os.path.isdir(src):
            os.replace(src, dst)
        messagebox.showinfo("完成", f"{name} 已解除黑名单并移回员工库")
        self.load_employees()
        self.load_blacklist()

    def delete_blacklist(self):
        sel = self.bl_tree.selection()
        if not sel:
            messagebox.showwarning("提示", "请先在黑名单列表中选择一条记录")
            return
        id_, name, _, _ = self.bl_tree.item(sel[0])['values']
        remove_entry(id_)
        # 同时删除照片文件夹
        folder = os.path.join(BL_PHOTO_DIR, f"{id_}_{name}")
        if os.path.isdir(folder):
            shutil.rmtree(folder)
        messagebox.showinfo("完成", f"{name} 已从黑名单中删除")
        self.load_blacklist()

    def open_import(self):
        script = os.path.join(BASE, 'utils', 'import_employees_gui.py')
        subprocess.Popen([PYTHON, script])

if __name__ == "__main__":
    app = UserManagementGUI()
    app.mainloop()
