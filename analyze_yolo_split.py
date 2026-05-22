#!/usr/bin/env python3
"""
=============================================================================
  YOLO SPLIT ANALYZER  —  Diagnóstico de overfitting (YOLO flat structure)
=============================================================================
Estructura esperada:
  dataset/
    images/
      train/   (frames .jpg)
      val/
    labels/
      train/   (labels .txt en formato YOLO: class cx cy w h)
      val/

USO:
  python analyze_yolo_split.py \
    --dataset "/home/group_1/Desktop/Data Analytics Group 1/yolo_dataset/train80_balanced_from_raw_train"

  # Para analizar dos datasets a la vez:
  python analyze_yolo_split.py \
    --dataset "/path/to/train60_from_raw_train" \
    --dataset2 "/path/to/train80_balanced_from_raw_train"
=============================================================================
"""

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}

VISDRONE_YOLO_CLASSES = {
    0: "pedestrian", 1: "people", 2: "bicycle", 3: "car", 4: "van",
    5: "truck", 6: "tricycle", 7: "awning-tricycle", 8: "bus", 9: "motor",
}


def extract_video_name(filename):
    """Intenta extraer nombre del video del filename."""
    name = Path(filename).stem
    # Patron: videoname_frameNNN o videoname_NNNNN
    for sep in ["_frame", "_Frame", "_FRAME"]:
        idx = name.find(sep)
        if idx > 0:
            return name[:idx]
    # Fallback: todo antes del último bloque de dígitos
    match = re.match(r"^(.*?)[\-_]?\d+$", name)
    if match and match.group(1):
        return match.group(1)
    return name


def parse_yolo(label_path):
    boxes = []
    with open(label_path) as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 5:
                continue
            try:
                cls = int(parts[0])
                w, h = float(parts[3]), float(parts[4])
            except (ValueError, IndexError):
                continue
            boxes.append({"class": cls, "area_rel": w * h})
    return boxes


def analyze_dataset(base_dir, label="Dataset"):
    img_train = base_dir / "images" / "train"
    img_val = base_dir / "images" / "val"
    lbl_train = base_dir / "labels" / "train"
    lbl_val = base_dir / "labels" / "val"

    for d, name in [(img_train, "images/train"), (img_val, "images/val"),
                     (lbl_train, "labels/train"), (lbl_val, "labels/val")]:
        if not d.is_dir():
            print(f"  ERROR: No existe {d}")
            sys.exit(1)

    t_imgs = sorted([f.name for f in img_train.iterdir() if f.suffix.lower() in IMG_EXTS])
    v_imgs = sorted([f.name for f in img_val.iterdir() if f.suffix.lower() in IMG_EXTS])

    print("=" * 72)
    print(f"  YOLO SPLIT ANALYZER — {label}")
    print(f"  {base_dir}")
    print("=" * 72)
    print(f"\n  Train: {len(t_imgs)} imágenes")
    print(f"  Val:   {len(v_imgs)} imágenes")
    print(f"  Ratio: {len(v_imgs)/max(1,len(t_imgs)+len(v_imgs))*100:.1f}% val")

    # ── 1. VIDEO ANALYSIS ──
    t_vids = defaultdict(list)
    v_vids = defaultdict(list)
    for img in t_imgs:
        t_vids[extract_video_name(img)].append(img)
    for img in v_imgs:
        v_vids[extract_video_name(img)].append(img)

    shared = set(t_vids) & set(v_vids)
    t_only = set(t_vids) - set(v_vids)
    v_only = set(v_vids) - set(t_vids)

    print(f"\n  Videos en train: {len(t_vids)}")
    print(f"  Videos en val:   {len(v_vids)}")

    print("\n" + "─" * 72)
    print("  1. VIDEOS ENTRE SPLITS")
    print("─" * 72)

    if shared:
        print(f"\n  ✅ {len(shared)} videos compartidos:")
        for v in sorted(shared):
            print(f"      {v}: {len(t_vids[v])} train, {len(v_vids[v])} val")
    else:
        print(f"\n  ❌ CRÍTICO: 0 videos compartidos entre train y val.")
        print("     → YOLO memoriza escena/cámara de train, no transfiere a val.")

    if t_only:
        print(f"\n  Videos SOLO en train ({len(t_only)}):")
        for v in sorted(t_only):
            print(f"      {v}: {len(t_vids[v])} frames")
    if v_only:
        print(f"\n  Videos SOLO en val ({len(v_only)}):")
        for v in sorted(v_only):
            print(f"      {v}: {len(v_vids[v])} frames")

    # ── 2. DUPLICATE FRAMES ──
    print("\n" + "─" * 72)
    print("  2. FRAMES DUPLICADOS")
    print("─" * 72)
    t_set = set(t_imgs)
    v_set = set(v_imgs)
    dupes = t_set & v_set
    if dupes:
        print(f"\n  ⚠️  {len(dupes)} frames idénticos en train Y val (data leakage!):")
        for d in sorted(list(dupes)[:10]):
            print(f"      {d}")
        if len(dupes) > 10:
            print(f"      ... y {len(dupes)-10} más")
    else:
        print(f"\n  ✅ Sin frames duplicados entre splits.")

    # ── 3. CLASS DISTRIBUTION ──
    tc, vc = Counter(), Counter()
    t_areas, v_areas = [], []
    t_empty, v_empty, t_miss, v_miss = 0, 0, 0, 0
    t_bpi, v_bpi = [], []

    for img in t_imgs:
        lp = lbl_train / f"{Path(img).stem}.txt"
        if not lp.exists():
            t_miss += 1; t_bpi.append(0); continue
        boxes = parse_yolo(lp)
        if not boxes: t_empty += 1
        t_bpi.append(len(boxes))
        for b in boxes:
            tc[b["class"]] += 1
            t_areas.append(b["area_rel"])

    for img in v_imgs:
        lp = lbl_val / f"{Path(img).stem}.txt"
        if not lp.exists():
            v_miss += 1; v_bpi.append(0); continue
        boxes = parse_yolo(lp)
        if not boxes: v_empty += 1
        v_bpi.append(len(boxes))
        for b in boxes:
            vc[b["class"]] += 1
            v_areas.append(b["area_rel"])

    all_cls = sorted(set(tc) | set(vc))
    tt = sum(tc.values()) or 1
    vt = sum(vc.values()) or 1
    imbal = []

    print("\n" + "─" * 72)
    print("  3. DISTRIBUCIÓN DE CLASES")
    print("─" * 72)
    print(f"\n  {'Clase':<20} {'Train':>8} {'Val':>8} {'Train%':>8} {'Val%':>8} {'Δ':>6}")
    print(f"  {'─'*20} {'─'*8} {'─'*8} {'─'*8} {'─'*8} {'─'*6}")

    for c in all_cls:
        t = tc.get(c, 0); v = vc.get(c, 0)
        tp = t/tt*100; vp = v/vt*100; d = abs(tp-vp)
        nm = VISDRONE_YOLO_CLASSES.get(c, f"class_{c}")
        flag = " ⚠️" if d > 5 else ""
        print(f"  {nm:<20} {t:>8} {v:>8} {tp:>7.1f}% {vp:>7.1f}% {d:>5.1f}%{flag}")
        if d > 5: imbal.append((nm, d))

    if imbal:
        print(f"\n  ⚠️ {len(imbal)} clases con >5% de diferencia")

    # ── 4. LABEL QUALITY ──
    print("\n" + "─" * 72)
    print("  4. CALIDAD DE LABELS")
    print("─" * 72)
    print(f"\n  Train: {t_miss} sin label, {t_empty} vacías ({(t_miss+t_empty)/max(1,len(t_imgs))*100:.1f}%)")
    print(f"  Val:   {v_miss} sin label, {v_empty} vacías ({(v_miss+v_empty)/max(1,len(v_imgs))*100:.1f}%)")
    if t_bpi:
        print(f"  Boxes/frame train: media={sum(t_bpi)/len(t_bpi):.1f}, max={max(t_bpi)}")
    if v_bpi:
        print(f"  Boxes/frame val:   media={sum(v_bpi)/len(v_bpi):.1f}, max={max(v_bpi)}")

    # ── 5. BOX SIZES ──
    print("\n" + "─" * 72)
    print("  5. TAMAÑOS DE BOUNDING BOXES")
    print("─" * 72)
    for areas, lab in [(t_areas, "Train"), (v_areas, "Val")]:
        if not areas: continue
        s = sorted(areas); n = len(s)
        tiny = sum(1 for a in areas if a < 0.001)
        small = sum(1 for a in areas if 0.001 <= a < 0.01)
        med = sum(1 for a in areas if 0.01 <= a < 0.05)
        big = sum(1 for a in areas if a >= 0.05)
        print(f"\n  {lab}: P10={s[int(n*.1)]:.5f} P50={s[n//2]:.5f} P90={s[int(n*.9)]:.5f}")
        print(f"    Tiny(<0.1%): {tiny/n*100:.0f}% | Small: {small/n*100:.0f}% | Med: {med/n*100:.0f}% | Large: {big/n*100:.0f}%")

    # ── 6. PER-VIDEO DETAIL ──
    print("\n" + "─" * 72)
    print("  6. DETALLE POR VIDEO")
    print("─" * 72)
    print(f"\n  {'Video':<35} {'Split':<7} {'Frames':>7}")
    print(f"  {'─'*35} {'─'*7} {'─'*7}")
    for vid in sorted(set(list(t_vids) + list(v_vids))):
        if vid in t_vids:
            print(f"  {vid:<35} {'train':<7} {len(t_vids[vid]):>7}")
        if vid in v_vids:
            print(f"  {vid:<35} {'val':<7} {len(v_vids[vid]):>7}")

    # ── 7. DIAGNOSIS ──
    print("\n" + "=" * 72)
    print("  7. DIAGNÓSTICO")
    print("=" * 72)

    problems = []
    if not shared:
        problems.append(
            "🔴 CRÍTICO: Videos completamente separados → causa principal de overfitting.\n"
            "    → Necesitas rebuild_split.py para mezclar frames de cada video en ambos splits.")
    if dupes:
        problems.append(
            f"🔴 DATA LEAKAGE: {len(dupes)} frames idénticos en train y val.\n"
            "    → Elimínalos de uno de los splits o rehaz el split.")
    if imbal:
        problems.append(
            f"🟡 {len(imbal)} clases desbalanceadas → split stratificado lo arregla.")
    if t_areas and v_areas:
        tm = sorted(t_areas)[len(t_areas)//2]
        vm = sorted(v_areas)[len(v_areas)//2]
        if tm > 0 and abs(tm-vm)/tm > 0.3:
            problems.append("🟡 Tamaños de objetos muy diferentes entre splits.")

    if problems:
        for i, p in enumerate(problems, 1):
            print(f"\n  {i}. {p}")
    else:
        print("\n  ✅ Sin problemas críticos detectados en el split.")

    print()
    return {
        "shared_videos": len(shared),
        "train_only": len(t_only),
        "val_only": len(v_only),
        "duplicates": len(dupes),
        "imbalanced": len(imbal),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", required=True,
                   help="Carpeta del dataset (con images/ y labels/ dentro)")
    p.add_argument("--dataset2",
                   help="Segundo dataset para comparar (opcional)")
    a = p.parse_args()

    r1 = analyze_dataset(Path(a.dataset), "Dataset 1")

    if a.dataset2:
        print("\n\n" + "▓" * 72 + "\n")
        r2 = analyze_dataset(Path(a.dataset2), "Dataset 2")

        print("\n" + "=" * 72)
        print("  COMPARACIÓN ENTRE DATASETS")
        print("=" * 72)
        print(f"\n  {'Métrica':<30} {'Dataset 1':>12} {'Dataset 2':>12}")
        print(f"  {'─'*30} {'─'*12} {'─'*12}")
        for key in r1:
            print(f"  {key:<30} {r1[key]:>12} {r2[key]:>12}")


if __name__ == "__main__":
    main()