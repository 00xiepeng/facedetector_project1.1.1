# 文件：utils/train_facenet_incremental.py

import os
import json
import joblib
import numpy as np
from PIL import Image
from facenet_pytorch import MTCNN, InceptionResnetV1
from sklearn.linear_model import SGDClassifier

def train_model_incremental(
    data_dir=None,
    model_path=None,
    label_path=None,
    progress_callback=None
):
    """
    初次训练 / 增量更新：
    - data_dir: 员工照片根目录
    - model_path: 模型保存文件
    - label_path: 类别列表文件
    - progress_callback(cur, total): 进度回调
    """
    ROOT       = os.path.abspath(os.path.join(__file__, '..', '..'))
    data_dir   = data_dir   or os.path.join(ROOT, 'data', 'employees')
    model_path = model_path or os.path.join(ROOT, 'models', 'facenet_clf.pkl')
    label_path = label_path or os.path.join(ROOT, 'models', 'labels.json')
    os.makedirs(os.path.dirname(model_path), exist_ok=True)

    # 读取已有 classes
    if os.path.isfile(label_path):
        with open(label_path, 'r', encoding='utf-8') as f:
            classes = json.load(f)
    else:
        classes = []

    # 扫描子文件夹
    all_dirs = sorted(d for d in os.listdir(data_dir)
                      if os.path.isdir(os.path.join(data_dir, d)))
    new_classes = [d for d in all_dirs if d not in classes]
    need_full   = not os.path.isfile(model_path)

    # 初始化 Facenet
    mtcnn  = MTCNN(image_size=160, margin=0)
    resnet = InceptionResnetV1(pretrained='vggface2').eval()

    if need_full:
        # —— 全量训练 ——
        classes = all_dirs
        imgs = []
        for cls in classes:
            folder = os.path.join(data_dir, cls)
            for fn in os.listdir(folder):
                if fn.lower().endswith(('.jpg','jpeg','png')):
                    imgs.append((cls, os.path.join(folder, fn)))

        total = len(imgs)
        X, y = [], []
        for idx, (cls, path) in enumerate(imgs, start=1):
            pil_img = Image.open(path).convert('RGB')
            face = mtcnn(pil_img)
            if face is None:
                continue
            emb = resnet(face.unsqueeze(0)).detach().numpy()[0]
            X.append(emb)
            y.append(classes.index(cls))

            if progress_callback:
                progress_callback(idx, total)

        X = np.vstack(X)
        y = np.array(y)

        # 使用新的 loss 名称 "log_loss"
        clf = SGDClassifier(
            loss='log_loss',
            max_iter=1000,
            tol=1e-3,
            warm_start=True
        )
        clf.partial_fit(X, y, classes=np.arange(len(classes)))

    else:
        # —— 增量更新 ——
        clf = joblib.load(model_path)
        if not new_classes:
            return

        classes += new_classes
        imgs = []
        for cls in new_classes:
            folder = os.path.join(data_dir, cls)
            for fn in os.listdir(folder):
                if fn.lower().endswith(('.jpg','jpeg','png')):
                    imgs.append((cls, os.path.join(folder, fn)))

        total = len(imgs)
        X_new, y_new = [], []
        for idx, (cls, path) in enumerate(imgs, start=1):
            pil_img = Image.open(path).convert('RGB')
            face = mtcnn(pil_img)
            if face is None:
                continue
            emb = resnet(face.unsqueeze(0)).detach().numpy()[0]
            X_new.append(emb)
            y_new.append(classes.index(cls))

            if progress_callback:
                progress_callback(idx, total)

        if X_new:
            X_new = np.vstack(X_new)
            y_new = np.array(y_new)
            clf.partial_fit(X_new, y_new)

    # 保存模型与标签
    joblib.dump(clf, model_path)
    with open(label_path, 'w', encoding='utf-8') as f:
        json.dump(classes, f, ensure_ascii=False, indent=2)
