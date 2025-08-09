# 文件：D:\xiepeng\facedetector_project1.1\utils\blacklist_manager.py

import os
import json

BLACKLIST_DIR = os.path.abspath(os.path.join(__file__, '..', '..', 'data', 'blacklist'))
BLACKLIST_PATH = os.path.join(BLACKLIST_DIR, 'blacklist.json')
os.makedirs(BLACKLIST_DIR, exist_ok=True)

def load_blacklist():
    if not os.path.isfile(BLACKLIST_PATH):
        return []
    with open(BLACKLIST_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_blacklist(entries):
    os.makedirs(os.path.dirname(BLACKLIST_PATH), exist_ok=True)
    with open(BLACKLIST_PATH, 'w', encoding='utf-8') as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)

def add_entry(emp_id, name, position, reason):
    entries = load_blacklist()
    # 如果已有相同 ID 的旧条目，先移除
    entries = [e for e in entries if str(e["id"]) != str(emp_id)]
    entries.append({
        "id": str(emp_id),
        "name": name,
        "position": position,
        "reason": reason
    })
    save_blacklist(entries)

def remove_entry(emp_id):
    entries = [e for e in load_blacklist() if str(e["id"]) != str(emp_id)]
    save_blacklist(entries)

def find_entry_by_name(name):
    """
    支持以下三种匹配：
    1) 识别到的 name 直接等于 ID
    2) 识别到的 name 直接等于 姓名
    3) 识别到的 name 等于 "ID_姓名"（facenet 返回的格式）
    """
    for e in load_blacklist():
        id_str   = str(e["id"])
        emp_name = e["name"]
        combined = f"{id_str}_{emp_name}"
        if name == id_str or name == emp_name or name == combined:
            return e
    return None
