#!/usr/bin/env python3
"""
=============================================================================
  REBUILD SPLIT v2 — VisDrone VID format → YOLO, stratified by video
=============================================================================
VisDrone VID structure:
  raw_data/train/
    sequences/
      uav0000013_00000_v/
        0000001.jpg, 0000002.jpg, ...
    annotations/
      uav0000013_00000_v.txt    ← ONE file per video, all frames inside

Annotation format (10 columns):
  frame_id, object_id, bbox_left, bbox_top, bbox_width, bbox_height,
  score, category, truncation, occlusion

This script:
  1. Reads all videos from train/ and val/
  2. Splits frames from EACH video into train/val (stratified)
  3. Converts annotations to YOLO format (one .txt per frame)
  4. Outputs ready-to-train YOLO dataset

USO:
  python rebuild_split_v2.py \
    --train "/home/group_1/Desktop/Data Analytics Group 1/raw_data/train" \
    --val   "/home/group_1/Desktop/Data Analytics Group 1/raw_data/val" \
    --output-dir "/home/group_1/Desktop/Data Analytics Group 1/yolo_dataset/stratified_v2" \
    --val-ratio 0.2 --uniform-spacing --dry-run
=============================================================================
"""

import argparse
import random
import shutil
import sys
from collections import defaultdict
from pathlib import Path

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}

# VisDrone category → YOLO class (skip 0=ignored, 11=others)
VD_TO_YOLO = {
    1: 0,   # pedestrian
    2: 1,   # people
    3: 2,   # bicycle
    4: 3,   # car
    5: 4,   # van
    6: 5,   # truck
    7: 6,   # tricycle
    8: 7,   # awning-tricycle
    9: 8,   # bus
    10: 9,  # motor
}

YOLO_NAMES = {
    0: "pedestrian", 1: "people", 2: "bicycle", 3: "car", 4: "van",
    5: "truck", 6: "tricycle", 7: "awning-tricycle", 8: "bus", 9: "motor",
}


def parse_vid_annotation(ann_path):
    """
    Parse a VisDrone VID annotation file.
    Returns: { frame_id: [ (category, bbox_left, bbox_top, bbox_w, bbox_h), ... ] }
    """
    frames = defaultdict(list)
    with open(ann_path) as f:
        for line in f:
            parts = [p.strip() for p in line.strip().split(",")]
            if len(parts) < 10:
                continue
            try:
                frame_id = int(parts[0])
                # obj_id = int(parts[1])  # not needed for detection
                bx = int(parts[2])
                by = int(parts[3])
                bw = int(parts[4])
                bh = int(parts[5])
                score = int(parts[6])
                category = int(parts[7])
                # truncation = int(parts[8])
                # occlusion = int(parts[9])
            except (ValueError, IndexError):
                continue

            if category not in VD_TO_YOLO:
                continue  # skip ignored (0) and others (11)
            if score == 0:
                continue  # score=0 means "not considered" in VisDrone

            frames[frame_id].append((category, bx, by, bw, bh))
    return frames


def boxes_to_yolo(boxes, img_w, img_h):
    """Convert list of (category, bx, by, bw, bh) to YOLO format string."""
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
    """
    Discover VisDrone VID structure.
    Returns: { video_name: { "frames": [img_paths sorted], "annotation": ann_path } }
    """
    seq_dir = base_dir / "sequences"
    ann_dir = base_dir / "annotations"

    if not seq_dir.is_dir():
        print(f"  ERROR: No existe {seq_dir}")
        sys.exit(1)

    data = {}
    for vdir in sorted(seq_dir.iterdir()):
        if not vdir.is_dir():
            continue
        vid = vdir.name
        frames = sorted([f for f in vdir.iterdir() if f.suffix.lower() in IMG_EXTS])
        if not frames:
            continue

        # Find annotation file
        ann_file = ann_dir / f"{vid}.txt"
        if not ann_file.exists():
            print(f"  WARNING: No annotation for {vid}, skipping")
            continue

        data[vid] = {"frames": frames, "annotation": ann_file}

    return data


def get_image_dimensions(img_path):
    """Get image dimensions without heavy dependencies."""
    # Try PIL
    try:
        from PIL import Image
        with Image.open(img_path) as im:
            return im.size  # (width, height)
    except ImportError:
        pass
    # Try OpenCV
    try:
        import cv2
        img = cv2.imread(str(img_path))
        if img is not None:
            h, w = img.shape[:2]
            return (w, h)
    except ImportError:
        pass
    return None


def main():
    p = argparse.ArgumentParser(
        description="Rebuild split: VisDrone VID → YOLO, stratified by video")
    p.add_argument("--train", required=True)
    p.add_argument("--val", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--val-ratio", type=float, default=0.2)
    p.add_argument("--uniform-spacing", action="store_true")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--img-width", type=int, default=0,
                   help="Image width (auto-detected if 0)")
    p.add_argument("--img-height", type=int, default=0,
                   help="Image height (auto-detected if 0)")
    p.add_argument("--min-val", type=int, default=1)
    a = p.parse_args()
    random.seed(a.seed)

    # Discover
    print("Descubriendo estructura...")
    tv = discover(Path(a.train))
    vv = discover(Path(a.val))

    # Merge
    all_videos = {}
    for vid, info in tv.items():
        all_videos[vid] = info
    for vid, info in vv.items():
        if vid not in all_videos:
            all_videos[vid] = info
        else:
            # Same video in both — merge frames (unlikely but handle it)
            existing_names = {f.name for f in all_videos[vid]["frames"]}
            for f in info["frames"]:
                if f.name not in existing_names:
                    all_videos[vid]["frames"].append(f)
            all_videos[vid]["frames"].sort(key=lambda x: x.name)

    total_frames = sum(len(v["frames"]) for v in all_videos.values())
    print(f"\nTotal: {total_frames} frames en {len(all_videos)} videos")
    print(f"Val ratio: {a.val_ratio}")
    print(f"Método: {'espaciado uniforme' if a.uniform_spacing else 'aleatorio'}")

    # Auto-detect image dimensions from first image
    img_w, img_h = a.img_width, a.img_height
    if img_w == 0 or img_h == 0:
        first_vid = next(iter(all_videos.values()))
        first_img = first_vid["frames"][0]
        dims = get_image_dimensions(first_img)
        if dims:
            img_w, img_h = dims
            print(f"Dimensiones auto-detectadas: {img_w}x{img_h}")
        else:
            img_w, img_h = 1920, 1080
            print(f"No se pudieron detectar dimensiones, usando {img_w}x{img_h}")

    # Parse all annotations
    print("\nParseando annotations...")
    all_annotations = {}  # { vid: { frame_id: [boxes] } }
    total_boxes = 0
    for vid, info in all_videos.items():
        ann = parse_vid_annotation(info["annotation"])
        all_annotations[vid] = ann
        n_boxes = sum(len(boxes) for boxes in ann.values())
        total_boxes += n_boxes

    print(f"Total boxes parseados: {total_boxes}")
    if total_boxes == 0:
        print("ERROR: No se encontraron boxes. Revisa el formato de annotations.")
        sys.exit(1)

    # Split
    train_out = []  # [(vid, img_path, frame_id)]
    val_out = []

    print(f"\n  {'Video':<30} {'Total':>6} {'Train':>6} {'Val':>6} {'Val%':>5} {'Boxes':>7}")
    print(f"  {'─'*30} {'─'*6} {'─'*6} {'─'*6} {'─'*5} {'─'*7}")

    for vid in sorted(all_videos):
        frames = all_videos[vid]["frames"]
        ann = all_annotations[vid]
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
            # Extract frame number from filename (e.g., "0000001.jpg" → 1)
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

        n_boxes = sum(len(b) for b in ann.values())
        print(f"  {vid:<30} {n:>6} {n_t:>6} {n_v:>6} {n_v/n*100:>4.0f}% {n_boxes:>7}")

    print(f"\n  TOTAL: {len(train_out)} train, {len(val_out)} val "
          f"({len(val_out)/(len(train_out)+len(val_out))*100:.1f}% val)")

    # Count how many frames will have labels
    frames_with_labels = 0
    frames_without = 0
    for vid, img_path, frame_id in train_out + val_out:
        if frame_id in all_annotations[vid] and all_annotations[vid][frame_id]:
            frames_with_labels += 1
        else:
            frames_without += 1
    print(f"  Frames con objetos: {frames_with_labels}")
    print(f"  Frames sin objetos (background): {frames_without}")

    if a.dry_run:
        print(f"\n  [DRY RUN] No se han copiado archivos.")
        print(f"  Quita --dry-run para crear el dataset en: {a.output_dir}")
        return

    # Create output
    out = Path(a.output_dir)
    for sub in ["train/images", "train/labels", "val/images", "val/labels"]:
        (out / sub).mkdir(parents=True, exist_ok=True)

    print("\nCreando dataset...")
    for split, files in [("train", train_out), ("val", val_out)]:
        for vid, img_path, frame_id in files:
            safe_name = f"{vid}_{img_path.name}"
            safe_stem = f"{vid}_{img_path.stem}"

            # Copy image
            shutil.copy2(img_path, out / split / "images" / safe_name)

            # Convert and write YOLO label
            boxes = all_annotations[vid].get(frame_id, [])
            yolo_content = boxes_to_yolo(boxes, img_w, img_h)
            (out / split / "labels" / f"{safe_stem}.txt").write_text(yolo_content)

    # data.yaml
    nc = len(YOLO_NAMES)
    names_str = "\n".join(f"  {k}: {v}" for k, v in sorted(YOLO_NAMES.items()))
    yaml = f"""# Generated by rebuild_split_v2.py
# VisDrone VID → YOLO | Seed: {a.seed} | Val ratio: {a.val_ratio}
# Videos: {len(all_videos)} | Train: {len(train_out)} | Val: {len(val_out)}
# Image size: {img_w}x{img_h} | Frames with objects: {frames_with_labels}

path: {out.resolve()}
train: train/images
val: val/images

nc: {nc}
names:
{names_str}
"""
    (out / "data.yaml").write_text(yaml)

    print(f"\n✅ Dataset creado en: {out}")
    print(f"   train: {len(train_out)} imágenes")
    print(f"   val:   {len(val_out)} imágenes")
    print(f"   Frames con labels: {frames_with_labels}/{len(train_out)+len(val_out)}")
    print(f"   data.yaml: {nc} clases")


if __name__ == "__main__":
    main()