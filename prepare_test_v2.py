#!/usr/bin/env python3
"""
=============================================================================
  PREPARE TEST SET v2 — Per-video resolution
=============================================================================
"""

import os
import sys
import shutil
import zipfile
from collections import defaultdict
from pathlib import Path

PROJECT_DIR = Path("/home/group_1/Desktop/Data Analytics Group 1")
ZIP_PATH = PROJECT_DIR / "raw_data" / "VisDrone2019-VID-test-dev.zip"
EXTRACT_DIR = PROJECT_DIR / "raw_data" / "VisDrone2019-VID-test-dev"
OUTPUT_DIR = PROJECT_DIR / "yolo_dataset" / "test_set_v2"

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
VD_TO_YOLO = {1: 0, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7, 9: 8, 10: 9}
YOLO_NAMES = {
    0: "pedestrian", 1: "people", 2: "bicycle", 3: "car", 4: "van",
    5: "truck", 6: "tricycle", 7: "awning-tricycle", 8: "bus", 9: "motor",
}


def get_image_size(img_path):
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
            return (img.shape[1], img.shape[0])
    except Exception:
        pass
    return None


def parse_vid_annotation(ann_path):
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
            if category not in VD_TO_YOLO or score == 0:
                continue
            frames[frame_id].append((category, bx, by, bw, bh))
    return frames


def boxes_to_yolo(boxes, img_w, img_h):
    lines = []
    for cat, bx, by, bw, bh in boxes:
        yolo_cls = VD_TO_YOLO[cat]
        cx = min(1.0, max(0.0, (bx + bw / 2) / img_w))
        cy = min(1.0, max(0.0, (by + bh / 2) / img_h))
        w = min(1.0, max(0.0, bw / img_w))
        h = min(1.0, max(0.0, bh / img_h))
        lines.append(f"{yolo_cls} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
    return "\n".join(lines)


def main():
    print("=" * 60)
    print("  PREPARE TEST SET v2 — Per-Video Resolution")
    print("=" * 60)

    # Unzip
    if EXTRACT_DIR.exists() and (EXTRACT_DIR / "sequences").is_dir():
        print(f"\n  Already extracted: {EXTRACT_DIR}")
    else:
        print(f"\n  Unzipping...")
        with zipfile.ZipFile(ZIP_PATH, 'r') as zf:
            zf.extractall(ZIP_PATH.parent)

    seq_dir = EXTRACT_DIR / "sequences"
    ann_dir = EXTRACT_DIR / "annotations"

    # Discover videos
    videos = {}
    for vdir in sorted(seq_dir.iterdir()):
        if not vdir.is_dir():
            continue
        vid = vdir.name
        frames = sorted([f for f in vdir.iterdir() if f.suffix.lower() in IMG_EXTS])
        ann_file = ann_dir / f"{vid}.txt"
        if frames and ann_file.exists():
            videos[vid] = {"frames": frames, "annotation": ann_file}

    # Detect per-video resolution
    print(f"\n  Videos: {len(videos)}")
    video_sizes = {}
    for vid, info in sorted(videos.items()):
        dims = get_image_size(info["frames"][0])
        video_sizes[vid] = dims
        print(f"    {vid:<35} {dims[0]}x{dims[1]}")

    # Parse annotations
    print("\n  Parsing annotations...")
    all_ann = {}
    total_boxes = 0
    for vid, info in videos.items():
        ann = parse_vid_annotation(info["annotation"])
        all_ann[vid] = ann
        total_boxes += sum(len(b) for b in ann.values())
    print(f"  Total boxes: {total_boxes}")

    # Create output
    test_img = OUTPUT_DIR / "test" / "images"
    test_lbl = OUTPUT_DIR / "test" / "labels"
    test_img.mkdir(parents=True, exist_ok=True)
    test_lbl.mkdir(parents=True, exist_ok=True)

    print(f"\n  {'Video':<35} {'Res':<12} {'Frames':>7} {'Boxes':>7}")
    print(f"  {'─'*35} {'─'*12} {'─'*7} {'─'*7}")

    frames_with = 0
    for vid in sorted(videos):
        frames = videos[vid]["frames"]
        ann = all_ann[vid]
        img_w, img_h = video_sizes[vid]
        vid_boxes = 0

        for img_path in frames:
            safe_name = f"{vid}_{img_path.name}"
            safe_stem = f"{vid}_{img_path.stem}"
            dst = test_img / safe_name
            if not dst.exists():
                shutil.copy2(img_path, dst)

            try:
                frame_id = int(img_path.stem)
            except ValueError:
                frame_id = 0

            boxes = ann.get(frame_id, [])
            yolo_content = boxes_to_yolo(boxes, img_w, img_h)
            (test_lbl / f"{safe_stem}.txt").write_text(yolo_content)

            if boxes:
                frames_with += 1
                vid_boxes += len(boxes)

        print(f"  {vid:<35} {img_w}x{img_h:<6} {len(frames):>7} {vid_boxes:>7}")

    total_frames = sum(len(v["frames"]) for v in videos.values())

    # data.yaml
    nc = len(YOLO_NAMES)
    names_str = "\n".join(f"  {k}: {v}" for k, v in sorted(YOLO_NAMES.items()))
    yaml = f"""# VisDrone VID Test Set v2 — Per-video resolution
# Videos: {len(videos)} | Frames: {total_frames} | Boxes: {total_boxes}

path: {OUTPUT_DIR.resolve()}
train: test/images
val: test/images
test: test/images

nc: {nc}
names:
{names_str}
"""
    (OUTPUT_DIR / "test_data.yaml").write_text(yaml)

    print(f"\n{'='*60}")
    print(f"  TEST SET READY")
    print(f"  Frames: {total_frames} | With objects: {frames_with} | Boxes: {total_boxes}")
    print(f"  Output: {OUTPUT_DIR}")
    print(f"  Config: {OUTPUT_DIR / 'test_data.yaml'}")
    print(f"\n  TO TEST:")
    print(f"  /home/group_1/Desktop/yolo-jetson-env/bin/python \\")
    print(f"    \"/home/group_1/Desktop/Data Analytics Group 1/scripts/run_test.py\" \\")
    print(f"    --model \"path/to/best.pt\" --imgsz 1280")


if __name__ == "__main__":
    main()