import os
import csv
from datetime import datetime

class AttendanceLogger:
    """
    简易考勤记录器：每天一个 CSV 文件，记录每次打卡的姓名和时间。
    """
    def __init__(self, record_dir):
        self.record_dir = record_dir
        os.makedirs(self.record_dir, exist_ok=True)

    def log_entry(self, name):
        # 按日期分文件
        date_str = datetime.now().strftime("%Y-%m-%d")
        file_path = os.path.join(self.record_dir, f"{date_str}.csv")
        is_new = not os.path.exists(file_path)

        with open(file_path, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if is_new:
                # 写表头
                writer.writerow(["姓名", "时间"])
            time_str = datetime.now().strftime("%H:%M:%S")
            writer.writerow([name, time_str])
        # 返回记录的文件路径（可选）
        return file_path
