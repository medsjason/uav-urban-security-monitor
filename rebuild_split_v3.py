#!/usr/bin/env python3
"""
=============================================================================
  REBUILD SPLIT v3 — VisDrone VID → YOLO (per-video resolution)
=============================================================================
CRITICAL FIX: Reads actual image dimensions for EACH video instead of
assuming a single resolution. VisDrone VID has 6+ different resolutions.

USO:
  /home/group_1/Desktop/yolo-jetson-env/bin/python \
    "/home/group_1/Desktop/Data Analytics Group 1/scripts/rebuild_split_v3.py" \
    --dry-run

  # Then without --dry-run to execute
=============================================================================
"""

import argparse
import random
import shutil
import sys
from collections import defaultdict
from pathlib import Path

# ── CONFIG ─────────────────────────────────────────────────────────────────
PROJECT_DIR = Path("/home/group_1/Desktop/Data Analytics Group 1")
DEFAULT_TRAIN = PROJECT_DIR / "raw_data" / "train"
DEFAULT_VAL = PROJECT_DIR / "raw_data" / "val"
DEFAULT_OUTPUT = PROJECT_DIR / "yolo_dataset" / "stratified_v3"

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}

VD_TO_YOLO = {1: 0, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7, 9: 8, 10: 9}
YOLO_NAMES = {
    0: "pedestrian", 1: "people", 2: "bicycle", 3: "car", 4: "van",
    5: "truck", 6: "tricycle", 7: "awning-tricycle", 8: "bus", 9: "motor",
}


def get_image_size(img_path):
    """Get (width, height) from an image file."""
    try:
        from PIL import Image
        with Image.open(img_path) as im:
            return im.size
    except Exception:
        pass
    try:
        import cv2
        img = cv2.imread(str(img_path))
        if img is not None:
            h, w = img.shape[:2]
            return (w, h)
    except Exception:
        pass
    return None


def parse_vid_annotation(ann_path):
    """Parse VisDrone VID: frame_id,obj_id,bx,by,bw,bh,score,cat,trunc,occ"""
    frames = defaultdict(list)
    with open(ann_path) as f:
        for line in f:
            parts = [p.strip() for p in line.strip().split(",")]
            if len(parts) < 10:
                continue
            try:
                frame_id = int(parts[0])
                bx, by, bw, bh = int(parts[2]), int(parts[3]), int(parts[4]), int(parts[5])
                score = int(parts[6])
                category = int(parts[7])
            except (ValueError, IndexError):
                continue
            if category not in VD_TO_YOLO:
                continue
            if score == 0:
                continue
            frames[frame_id].append((category, bx, by, bw, bh))
    return frames


def boxes_to_yolo(boxes, img_w, img_h):
    """Convert VisDrone boxes to YOLO format using actual image dimensions."""
    lines = []
    for cat, bx, by, bw, bh in boxes:
        yolo_cls = VD_TO_YOLO[cat]
        cx = min(1.0, max(0.0, (bx + bw / 2) / img_w))
        cy = min(1.0, max(0.0, (by + bh / 2) / img_h))
        w = min(1.0, max(0.0, bw / img_w))
        h = min(1.0, max(0.0, bh / img_h))
        lines.append(f"{yolo_cls} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
    return "\n".join(lines)


def discover(base_dir):
    """Discover VisDrone VID structure. Returns {vid: {frames, annotation}}"""
    seq = base_dir / "sequences"
    ann = base_dir / "annotations"
    if not seq.is_dir():
        print(f"  ERROR: No existe {seq}")
        sys.exit(1)
    data = {}
    for vdir in sorted(seq.iterdir()):
        if not vdir.is_dir():
            continue
        vid = vdir.name
        frames = sorted([f for f in vdir.iterdir() if f.suffix.lower() in IMG_EXTS])
        if not frames:
            continue
        ann_file = ann / f"{vid}.txt"
        if not ann_file.exists():
            print(f"  WARNING: No annotation for {vid}")
            continue
        data[vid] = {"frames": frames, "annotation": ann_file}
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--train", default=str(DEFAULT_TRAIN))
    p.add_argument("--val", default=str(DEFAULT_VAL))
    p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT))
    p.add_argument("--val-ratio", type=float, default=0.2)
    p.add_argument("--uniform-spacing", action="store_true", default=True)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--min-val", type=int, default=1)
    a = p.parse_args()
    random.seed(a.seed)

    print("=" * 60)
    print("  REBUILD SPLIT v3 — Per-Video Resolution")
    print("=" * 60)

    # Discover
    print("\nDescubriendo estructura...")
    tv = discover(Path(a.train))
    vv = discover(Path(a.val))

    # Merge
    all_videos = {}
    for vid, info in tv.items():
        all_videos[vid] = info
    for vid, info in vv.items():
        if vid not in all_videos:
            all_videos[vid] = info

    total = sum(len(v["frames"]) for v in all_videos.values())
    print(f"Total: {total} frames en {len(all_videos)} videos")

    # ── Detect resolution PER VIDEO ────────────────────────────────────
    print("\nDetectando resolución por video...")
    video_sizes = {}
    size_counts = defaultdict(int)

    for vid, info in sorted(all_videos.items()):
        dims = get_image_size(info["frames"][0])
        if dims is None:
            print(f"  ERROR: No se puede leer {info['frames'][0]}")
            sys.exit(1)
        video_sizes[vid] = dims
        size_counts[dims] += 1
        print(f"  {vid:<35} {dims[0]}x{dims[1]}")

    print(f"\nResoluciones: {dict(size_counts)}")

    # ── Parse annotations ──────────────────────────────────────────────
    print("\nParseando annotations...")
    all_annotations = {}
    total_boxes = 0
    for vid, info in all_videos.items():
        ann = parse_vid_annotation(info["annotation"])
        all_annotations[vid] = ann
        total_boxes += sum(len(b) for b in ann.values())
    print(f"Total boxes: {total_boxes}")

    # ── Split ──────────────────────────────────────────────────────────
    train_out = []
    val_out = []

    print(f"\n  {'Video':<35} {'Res':<12} {'Total':>6} {'Train':>6} {'Val':>6}")
    print(f"  {'─'*35} {'─'*12} {'─'*6} {'─'*6} {'─'*6}")

    for vid in sorted(all_videos):
        frames = all_videos[vid]["frames"]
        w, h = video_sizes[vid]
        n = len(frames)
        n_val = max(a.min_val, int(n * a.val_ratio))
        n_val = min(n_val, n - 1)

        if a.uniform_spacing:
            step = max(1, n // n_val)
            val_idx = set(range(0, n, step)[:n_val])
        else:
            val_idx = set(random.sample(range(n), n_val))

        n_t, n_v = 0, 0
        for i, img_path in enumerate(frames):
            try:
                frame_id = int(img_path.stem)
            except ValueError:
                frame_id = i + 1
            if i in val_idx:
                val_out.append((vid, img_path, frame_id))
                n_v += 1
            else:
                train_out.append((vid, img_path, frame_id))
                n_t += 1

        print(f"  {vid:<35} {w}x{h:<6} {n:>6} {n_t:>6} {n_v:>6}")

    print(f"\n  TOTAL: {len(train_out)} train, {len(val_out)} val "
          f"({len(val_out)/(len(train_out)+len(val_out))*100:.1f}% val)")

    if a.dry_run:
        print(f"\n  [DRY RUN] Quita --dry-run para crear en: {a.output_dir}")
        return

    # ── Create output ──────────────────────────────────────────────────
    out = Path(a.output_dir)
    for sub in ["train/images", "train/labels", "val/images", "val/labels"]:
        (out / sub).mkdir(parents=True, exist_ok=True)

    print("\nCreando dataset...")
    frames_with = 0
    frames_without = 0

    for split, files in [("train", train_out), ("val", val_out)]:
        for vid, img_path, frame_id in files:
            safe_name = f"{vid}_{img_path.name}"
            safe_stem = f"{vid}_{img_path.stem}"
            img_w, img_h = video_sizes[vid]

            shutil.copy2(img_path, out / split / "images" / safe_name)

            boxes = all_annotations[vid].get(frame_id, [])
            yolo_content = boxes_to_yolo(boxes, img_w, img_h)
            (out / split / "labels" / f"{safe_stem}.txt").write_text(yolo_content)

            if boxes:
                frames_with += 1
            else:
                frames_without += 1

    # data.yaml
    nc = len(YOLO_NAMES)
    names_str = "\n".join(f"  {k}: {v}" for k, v in sorted(YOLO_NAMES.items()))
    yaml = f"""# Generated by rebuild_split_v3.py (per-video resolution)
# Seed: {a.seed} | Val ratio: {a.val_ratio}
# Videos: {len(all_videos)} | Train: {len(train_out)} | Val: {len(val_out)}
# Resolutions: {dict(size_counts)}
# Frames with objects: {frames_with}

path: {out.resolve()}
train: train/images
val: val/images

nc: {nc}
names:
{names_str}
"""
    (out / "data.yaml").write_text(yaml)

    print(f"\n✅ Dataset creado en: {out}")
    print(f"   train: {len(train_out)} | val: {len(val_out)}")
    print(f"   Frames con labels: {frames_with}/{frames_with+frames_without}")
    print(f"   data.yaml: {nc} clases")
    print(f"   Resoluciones correctas por video ✅")


if __name__ == "__main__":
    main()