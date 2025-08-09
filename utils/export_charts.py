# 文件：utils/export_charts.py

import os
import sys
import json
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.font_manager import FontProperties

# 定位项目根
PROJECT_ROOT = os.path.abspath(os.path.join(__file__, os.pardir, os.pardir))
LOG_PATH     = os.path.join(PROJECT_ROOT, 'logs', 'fatigue.json')

# 尝试载入中文字体
FONT_PATH = os.path.join(PROJECT_ROOT, 'utils', 'msyh.ttc')
if os.path.isfile(FONT_PATH):
    FONT_PROP = FontProperties(fname=FONT_PATH, size=12)
else:
    FONT_PROP = None

def load_logs(p):
    if not os.path.isfile(p):
        print("日志不存在:", p)
        return []
    with open(p, 'r', encoding='utf-8') as f:
        return json.load(f)

def plot_histogram(data, save_dir):
    scores = [d['score'] for d in data]
    plt.figure(figsize=(4,3))
    plt.hist(scores, bins=20, color='green', alpha=0.7)
    if FONT_PROP:
        plt.title("疲劳评分分布", fontproperties=FONT_PROP)
        plt.xlabel("评分", fontproperties=FONT_PROP)
        plt.ylabel("频数", fontproperties=FONT_PROP)
    else:
        plt.title("Score Distribution")
        plt.xlabel("Score")
        plt.ylabel("Count")
    out = os.path.join(save_dir, 'fatigue_histogram.png')
    plt.tight_layout()
    plt.savefig(out)
    plt.close()
    print("已保存:", out)

def plot_time_series(data, save_dir):
    base = data[0]['timestamp']
    t    = [d['timestamp'] - base for d in data]
    cl   = [d['closure']    for d in data]
    br   = [d['blink_rate'] for d in data]
    yr   = [d['yawn_rate']  for d in data]
    of   = [d['off_rate']   for d in data]

    plt.figure(figsize=(4,3))
    plt.plot(t, cl, label='闭合度' if FONT_PROP else 'closure')
    plt.plot(t, br, label='眨眼率' if FONT_PROP else 'blink_rate')
    plt.plot(t, yr, label='哈欠率' if FONT_PROP else 'yawn_rate')
    plt.plot(t, of, label='离开率' if FONT_PROP else 'off_rate')
    if FONT_PROP:
        plt.title("子指标时序", fontproperties=FONT_PROP)
        plt.xlabel("时间 (s)", fontproperties=FONT_PROP)
        plt.legend(prop=FONT_PROP)
    else:
        plt.title("Metrics Over Time")
        plt.xlabel("Time (s)")
        plt.legend()
    out = os.path.join(save_dir, 'fatigue_timeseries.png')
    plt.tight_layout()
    plt.savefig(out)
    plt.close()
    print("已保存:", out)

def main():
    if len(sys.argv) < 2:
        print("Usage: python export_charts.py <save_dir>")
        sys.exit(1)
    save_dir = sys.argv[1]
    os.makedirs(save_dir, exist_ok=True)

    data = load_logs(LOG_PATH)
    if not data:
        print("无可用数据")
        sys.exit(2)

    plot_histogram(data, save_dir)
    plot_time_series(data, save_dir)
    print("导出完成。")

if __name__ == "__main__":
    main()
