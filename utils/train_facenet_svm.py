# 文件：utils/train_facenet_incremental.py

import os
import json
import joblib
import numpy as np
from facenet_pytorch import MTCNN, InceptionResnetV1
from sklearn.linear_model import SGDClassifier

def train_model_incremental(
    data_dir=None,
    model_path=None,
    label_path=None,
    progress_callback=None
):
    """
    初次训练 / 增量更新员工人脸分类器。
    - data_dir: 员工照片根目录（子文件夹名为 class label）
    - model_path: 保存/加载的模型文件（pkl）
    - label_path: 保存/加载的类别列表文件（json）
    - progress_callback(cur, total): 每处理一张图片回调一次
    """
    # 默认路径
    ROOT       = os.path.abspath(os.path.join(__file__, '..', '..'))
    data_dir   = data_dir   or os.path.join(ROOT, 'data', 'employees')
    model_path = model_path or os.path.join(ROOT, 'models', 'facenet_clf.pkl')
    label_path = label_path or os.path.join(ROOT, 'models', 'labels.json')
    os.makedirs(os.path.dirname(model_path), exist_ok=True)

    # 1) 读现有 label 列表
    if os.path.exists(label_path):
        with open(label_path, 'r', encoding='utf-8') as f:
            classes = json.load(f)
    else:
        classes = []

    # 2) 扫描 data_dir 下所有子文件夹
    all_dirs = sorted([
        name for name in os.listdir(data_dir)
        if os.path.isdir(os.path.join(data_dir, name))
    ])
    # 新增类
    new_classes = [c for c in all_dirs if c not in classes]
    # 如果模型不存在，则做全量训练
    need_full = not os.path.exists(model_path)

    # 3) Facenet 初始化
    mtcnn  = MTCNN(image_size=160, margin=0)
    resnet = InceptionResnetV1(pretrained='vggface2').eval()

    # 4) 如果全量或首次训练
    if need_full:
        # 重置 classes，重新从零开始
        classes = all_dirs
        # 收集所有图片路径
        imgs = []
        for cls in classes:
            folder = os.path.join(data_dir, cls)
            for fn in os.listdir(folder):
                if fn.lower().endswith(('.jpg','png','jpeg')):
                    imgs.append((cls, os.path.join(folder, fn)))
        total = len(imgs)
        X, y = [], []
        for idx, (cls, path) in enumerate(imgs, start=1):
            img = mtcnn(path)
            if img is None:
                continue
            emb = resnet(img.unsqueeze(0)).detach().numpy()[0]
            X.append(emb)
            y.append(classes.index(cls))
            if progress_callback:
                progress_callback(idx, total)
        X = np.vstack(X)
        y = np.array(y)

        # 初始化 SGDClassifier
        clf = SGDClassifier(
            loss='log', max_iter=1000, tol=1e-3, warm_start=True
        )
        # 第一次 partial_fit 需传入所有 classes
        clf.partial_fit(X, y, classes=np.arange(len(classes)))

    else:
        # 5) 增量更新：只提取 new_classes
        clf = joblib.load(model_path)
        if not new_classes:
            # 无新增，直接返回
            return
        classes += new_classes
        imgs = []
        for cls in new_classes:
            folder = os.path.join(data_dir, cls)
            for fn in os.listdir(folder):
                if fn.lower().endswith(('.jpg','png','jpeg')):
                    imgs.append((cls, os.path.join(folder, fn)))
        total = len(imgs)
        X_new, y_new = [], []
        for idx, (cls, path) in enumerate(imgs, start=1):
            img = mtcnn(path)
            if img is None:
                continue
            emb = resnet(img.unsqueeze(0)).detach().numpy()[0]
            X_new.append(emb)
            y_new.append(classes.index(cls))
            if progress_callback:
                progress_callback(idx, total)
        if X_new:
            X_new = np.vstack(X_new)
            y_new = np.array(y_new)
            # 对新增样本做 partial_fit
            clf.partial_fit(X_new, y_new)

    # 6) 保存模型与 labels
    joblib.dump(clf, model_path)
    with open(label_path, 'w', encoding='utf-8') as f:
        json.dump(classes, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    # 命令行测试
    def cb(c,t):
        print(f"\r进度：{int(c/t*100)}% ({c}/{t})", end='', flush=True)
    train_model_incremental(progress_callback=cb)
    print("\n完成。")
