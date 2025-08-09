import os
import sys
import cv2
import torch
import numpy as np
import threading
from PIL import Image
from facenet_pytorch import MTCNN, InceptionResnetV1

# ── 路径 ──
ROOT         = os.path.abspath(os.path.join(__file__, "..", ".."))
DATA_EMP     = os.path.join(ROOT, "data", "employees")
DATA_BL      = os.path.join(ROOT, "data", "blacklist")            # 黑名单照片根目录（每人一个文件夹）
CACHE_EMP    = os.path.join(ROOT, "models", "centroids_emp")      # 员工特征缓存
CACHE_BL     = os.path.join(ROOT, "models", "centroids_bl")       # 黑名单特征缓存

# ── 模型 ──
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
_mtcnn  = MTCNN(image_size=160, margin=0, keep_all=True, device=DEVICE)
_resnet = InceptionResnetV1(pretrained="vggface2").eval().to(DEVICE)

# ── 阈值（可按需微调） ──
EMP_COS_THR   = 0.62     # 员工库最低相似度（越大越严格）
EMP_DIFF_THR  = 0.28     # 员工 top1-top2 最小间隔
BL_COS_THR    = 0.60     # 黑名单最低相似度（可略微放宽）
BL_DIFF_THR   = 0.25

# ── 建库策略 ──
MAX_IMG_PER_PERSON     = 50     # 每人最多处理多少张
MIN_SAMPLES_PER_PERSON = 12     # 每人最少取多少张有效 embedding 后即可提前收敛
TRIM_RATIO             = 0.30   # 生成中心前的异常值剔除比例
DOWNSCALE_LONGEDGE     = 1200   # 大图最长边先缩到这个像素，提速更稳

# ── 运行时状态 ──
_cent_emp: dict[str, np.ndarray] = {}   # 员工  name -> 512d 单位向量
_cent_bl : dict[str, np.ndarray] = {}   # 黑名单 name -> 512d 单位向量
_building = False
_build_total = 0
_built_done  = 0
_lock = threading.Lock()


# ---------- 工具 ----------
def _imread_unicode(path: str):
    """Windows 中文/特殊路径稳健读图"""
    try:
        buf = np.fromfile(path, dtype=np.uint8)
        if buf.size == 0:
            return None
        return cv2.imdecode(buf, cv2.IMREAD_COLOR)
    except Exception as e:
        print(f"[ERROR] 读图失败: {path} | {e}")
        return None

def _shrink_if_big(img_bgr: np.ndarray) -> np.ndarray:
    try:
        h, w = img_bgr.shape[:2]
        le = max(h, w)
        if le > DOWNSCALE_LONGEDGE:
            s = DOWNSCALE_LONGEDGE / le
            img_bgr = cv2.resize(img_bgr, (int(w*s), int(h*s)), interpolation=cv2.INTER_AREA)
    except Exception as e:
        print(f"[WARN] 缩放失败: {e}")
    return img_bgr

def _align_any(img_bgr: np.ndarray):
    """多策略取到对齐人脸 Tensor"""
    def _largest_box(boxes):
        if boxes is None or len(boxes) == 0: return None
        areas = [(b[2]-b[0])*(b[3]-b[1]) for b in boxes]
        return boxes[int(np.argmax(areas))]

    try:
        img_pil = Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
        faces = _mtcnn(img_pil)
        if isinstance(faces, torch.Tensor) and faces.ndim == 4 and faces.shape[0] > 0:
            # 取第一张即可（mtcnn 默认已按置信度排过）
            return faces[0]
    except Exception:
        pass

    try:
        img_pil = Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
        boxes, _ = _mtcnn.detect(img_pil)
        if boxes is not None and len(boxes) > 0:
            box = _largest_box(boxes)
            aligned = _mtcnn.extract(img_pil, [box], None)
            if isinstance(aligned, torch.Tensor) and aligned.ndim == 4 and aligned.shape[0] > 0:
                return aligned[0]
    except Exception:
        pass

    try:
        small = _shrink_if_big(img_bgr)
        if small is not img_bgr:
            img_pil2 = Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
            faces2 = _mtcnn(img_pil2)
            if isinstance(faces2, torch.Tensor) and faces2.ndim == 4 and faces2.shape[0] > 0:
                return faces2[0]
            boxes2, _ = _mtcnn.detect(img_pil2)
            if boxes2 is not None and len(boxes2) > 0:
                idx = int(np.argmax([(b[2]-b[0])*(b[3]-b[1]) for b in boxes2]))
                aligned2 = _mtcnn.extract(img_pil2, [boxes2[idx]], None)
                if isinstance(aligned2, torch.Tensor) and aligned2.ndim == 4 and aligned2.shape[0] > 0:
                    return aligned2[0]
    except Exception:
        pass

    return None

def _robust_centroid(emb_list: list[np.ndarray]) -> np.ndarray | None:
    """均值→剔除低相似度 30%→再均值，得到稳健中心"""
    if not emb_list:
        return None
    embs = np.stack(emb_list, axis=0)  # (N,512)
    mean = embs.mean(axis=0)
    n = np.linalg.norm(mean)
    if n == 0:
        return None
    mean = mean / n
    sims = embs @ mean
    k = max(3, int(len(sims) * (1 - TRIM_RATIO)))
    keep_idx = np.argsort(-sims)[:k]
    refined = embs[keep_idx].mean(axis=0)
    n2 = np.linalg.norm(refined)
    if n2 == 0:
        return None
    return refined / n2


# ---------- 单人构建 ----------
def _person_centroid_from_dir(person_dir: str) -> np.ndarray | None:
    try:
        files = [f for f in os.listdir(person_dir) if f.lower().endswith((".jpg",".jpeg",".png"))]
    except Exception:
        return None
    if not files:
        return None

    files = files[:MAX_IMG_PER_PERSON]
    embs  = []
    for fn in files:
        fp = os.path.join(person_dir, fn)
        try:
            img = _imread_unicode(fp)
            if img is None:
                continue
            img = _shrink_if_big(img)
            face = _align_any(img)
            if face is None:
                continue
            with torch.no_grad():
                e = _resnet(face.unsqueeze(0).to(DEVICE)).cpu().numpy()[0]
            n = np.linalg.norm(e)
            if n > 0:
                embs.append(e / n)
                if len(embs) >= MIN_SAMPLES_PER_PERSON:
                    break  # 足够多就提前结束，加速
        except Exception:
            continue

    return _robust_centroid(embs)


# ---------- 缓存 IO ----------
def _load_cached(dir_cache: str) -> dict:
    if not os.path.isdir(dir_cache):
        return {}
    out = {}
    for fn in os.listdir(dir_cache):
        if fn.lower().endswith(".npy"):
            name = fn[:-4]
            try:
                vec = np.load(os.path.join(dir_cache, fn)).astype(np.float32)
                if vec.size > 0:
                    out[name] = vec
            except Exception:
                pass
    return out

def _save_centroid(dir_cache: str, name: str, vec: np.ndarray):
    try:
        os.makedirs(dir_cache, exist_ok=True)
        np.save(os.path.join(dir_cache, f"{name}.npy"), vec.astype(np.float32))
    except Exception:
        pass


# ---------- 后台建库 ----------
def _build_worker():
    global _cent_emp, _cent_bl, _building, _built_done, _build_total

    def _scan_people(root_dir: str):
        try:
            return [p for p in os.listdir(root_dir) if os.path.isdir(os.path.join(root_dir, p))]
        except Exception:
            return []

    emp_list = _scan_people(DATA_EMP)
    bl_list  = _scan_people(DATA_BL)

    with _lock:
        _build_total = len(emp_list) + len(bl_list)
        _built_done  = 0

    # 员工先建
    for p in sorted(emp_list):
        try:
            with _lock:
                if p in _cent_emp:
                    _built_done += 1
                    continue
            vec = _person_centroid_from_dir(os.path.join(DATA_EMP, p))
            if vec is not None:
                _save_centroid(CACHE_EMP, p, vec)
                with _lock:
                    _cent_emp[p] = vec
            else:
                print(f"[WARN] 员工 {p} 未生成有效特征，跳过。")
        finally:
            with _lock:
                _built_done += 1

    # 再建黑名单
    for p in sorted(bl_list):
        try:
            with _lock:
                if p in _cent_bl:
                    _built_done += 1
                    continue
            vec = _person_centroid_from_dir(os.path.join(DATA_BL, p))
            if vec is not None:
                _save_centroid(CACHE_BL, p, vec)
                with _lock:
                    _cent_bl[p] = vec
            else:
                print(f"[WARN] 黑名单 {p} 未生成有效特征，跳过。")
        finally:
            with _lock:
                _built_done += 1

    with _lock:
        _building = False
    print("[INFO] 特征中心构建完成：员工{}人，黑名单{}人".format(len(_cent_emp), len(_cent_bl)))


def start_async_build():
    """先加载缓存，再后台补齐缺失"""
    global _building, _cent_emp, _cent_bl, _build_total, _built_done
    try:
        with _lock:
            _cent_emp.update(_load_cached(CACHE_EMP))
            _cent_bl.update(_load_cached(CACHE_BL))
            emp_cnt = len([p for p in os.listdir(DATA_EMP) if os.path.isdir(os.path.join(DATA_EMP, p))]) if os.path.isdir(DATA_EMP) else 0
            bl_cnt  = len([p for p in os.listdir(DATA_BL)  if os.path.isdir(os.path.join(DATA_BL,  p))]) if os.path.isdir(DATA_BL)  else 0
            _build_total = emp_cnt + bl_cnt
            _built_done  = len(_cent_emp) + len(_cent_bl)
        if not _building:
            _building = True
            threading.Thread(target=_build_worker, daemon=True).start()
    except Exception:
        with _lock:
            _building = False


def get_build_progress():
    with _lock:
        return _built_done, _build_total, _building


def centroids_count() -> int:
    with _lock:
        return len(_cent_emp) + len(_cent_bl)


# ---------- 名称规范化 ----------
def _display_name(folder_name: str) -> str:
    # 文件夹可能是 "001_张三"；管理器里存的是 "张三"
    parts = folder_name.split("_", 1)
    return parts[1] if len(parts) > 1 else folder_name


# ---------- 识别 ----------
def _top_match(emb: np.ndarray, centers: dict[str, np.ndarray]):
    if not centers:
        return None, -1.0, -1.0
    names   = list(centers.keys())
    mat     = np.stack([centers[n] for n in names], axis=0)  # (K,512)
    sims    = mat @ emb
    order   = np.argsort(-sims)
    top1    = float(sims[order[0]])
    top2    = float(sims[order[1]]) if sims.size > 1 else 0.0
    name1   = names[order[0]]
    return name1, top1, top2


def recognize_face(frame_bgr: np.ndarray) -> dict:
    with _lock:
        ready_emp = len(_cent_emp) > 0
        ready_bl  = len(_cent_bl)  > 0
    if not (ready_emp or ready_bl):
        return {"status": "no_face", "name": None, "raw_conf": None}

    # 对齐
    face = _align_any(frame_bgr)
    if face is None:
        return {"status": "no_face", "name": None, "raw_conf": None}

    # 特征
    with torch.no_grad():
        emb = _resnet(face.unsqueeze(0).to(DEVICE)).cpu().numpy()[0]
    n = np.linalg.norm(emb)
    if n == 0:
        return {"status": "no_face", "name": None, "raw_conf": None}
    emb = emb / n

    # 分别在 员工 / 黑名单 中匹配
    with _lock:
        name_e, s1_e, s2_e = _top_match(emb, _cent_emp) if ready_emp else (None, -1.0, -1.0)
        name_b, s1_b, s2_b = _top_match(emb, _cent_bl)  if ready_bl  else (None, -1.0, -1.0)

    # 判断是否命中黑名单（优先）
    hit_black = (name_b is not None) and (s1_b >= BL_COS_THR) and ((s1_b - s2_b) >= BL_DIFF_THR)

    # 判断是否命中员工
    hit_emp   = (name_e is not None) and (s1_e >= EMP_COS_THR) and ((s1_e - s2_e) >= EMP_DIFF_THR)

    if hit_black and (not hit_emp or s1_b >= s1_e):
        return {"status": "blacklist", "name": _display_name(name_b), "raw_conf": s1_b}
    if hit_emp:
        return {"status": "employee", "name": _display_name(name_e), "raw_conf": s1_e}

    return {"status": "stranger", "name": None, "raw_conf": max(s1_e, s1_b)}
# === 在文件末尾追加 ===
def reset_and_start_build(full_reset: bool = True):
    """
    full_reset=True: 清空缓存向量与 .npy 文件，随后后台重建
    full_reset=False: 保留已有缓存，只补齐新增/变更的人员
    """
    global _cent_emp, _cent_bl, _building, _built_done, _build_total
    try:
        with _lock:
            if full_reset:
                # 清空缓存文件
                for d in [CACHE_EMP, CACHE_BL]:
                    if os.path.isdir(d):
                        for fn in os.listdir(d):
                            if fn.lower().endswith(".npy"):
                                try:
                                    os.remove(os.path.join(d, fn))
                                except:
                                    pass
                # 清空内存向量
                _cent_emp.clear()
                _cent_bl.clear()
                _built_done = 0
                _build_total = 0
            _building = False
    except:
        pass
    # 重新启动后台构建
    start_async_build()
