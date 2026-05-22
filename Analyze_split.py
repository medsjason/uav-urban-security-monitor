#!/usr/bin/env python3
"""
=============================================================================
  DATASET SPLIT ANALYZER  —  Diagnóstico de overfitting (VisDrone structure)
=============================================================================
Estructura esperada:
  raw_data/
    train/
      sequences/
        video01/  (frames .jpg)
        video02/
      annotations/
        video01/  (labels .txt)
        video02/
    val/
      sequences/...
      annotations/...

USO:
  python analyze_split.py \
    --train "/home/group_1/Desktop/Data Analytics Group 1/raw_data/train" \
    --val   "/home/group_1/Desktop/Data Analytics Group 1/raw_data/val"
=============================================================================
"""

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

VISDRONE_CLASSES = {
    0: "ignored", 1: "pedestrian", 2: "people", 3: "bicycle",
    4: "car", 5: "van", 6: "truck", 7: "tricycle",
    8: "awning-tricycle", 9: "bus", 10: "motor", 11: "others",
}
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


def parse_visdrone(label_path, img_w=1920, img_h=1080):
    boxes = []
    with open(label_path) as f:
        for line in f:
            parts = [p.strip() for p in line.strip().split(",")]
            if len(parts) < 8:
                continue
            try:
                bw, bh = int(parts[2]), int(parts[3])
                cat = int(parts[5]) if parts[5] else 0
                trunc = int(parts[6]) if parts[6] else 0
                occ = int(parts[7]) if parts[7] else 0
            except (ValueError, IndexError):
                continue
            if cat == 0:
                continue
            boxes.append({
                "class": cat,
                "area_rel": (bw / img_w) * (bh / img_h),
                "occlusion": occ,
            })
    return boxes


def discover(base_dir):
    """Retorna { video_name: [(img_path, lbl_path|None), ...] }"""
    seq = base_dir / "sequences"
    ann = base_dir / "annotations"
    if not seq.is_dir() or not ann.is_dir():
        print(f"  ERROR: Se esperan subcarpetas sequences/ y annotations/ en {base_dir}")
        sys.exit(1)
    data = {}
    for vdir in sorted(seq.iterdir()):
        if not vdir.is_dir():
            continue
        vid = vdir.name
        adir = ann / vid
        frames = []
        for img in sorted(vdir.iterdir()):
            if img.suffix.lower() not in IMG_EXTS:
                continue
            lbl = adir / f"{img.stem}.txt"
            frames.append((img, lbl if lbl.exists() else None))
        if frames:
            data[vid] = frames
    return data


def analyze(train_dir, val_dir, img_w, img_h):
    print("Descubriendo estructura...")
    tv = discover(train_dir)
    vv = discover(val_dir)
    nt = sum(len(v) for v in tv.values())
    nv = sum(len(v) for v in vv.values())

    print("=" * 72)
    print("  DATASET SPLIT ANALYZER — Diagnóstico de overfitting")
    print("=" * 72)
    print(f"\n  Train: {nt} frames en {len(tv)} videos")
    print(f"  Val:   {nv} frames en {len(vv)} videos")
    print(f"  Ratio: {nv/max(1,nt+nv)*100:.1f}% val")

    # 1. VIDEO OVERLAP
    shared = set(tv) & set(vv)
    t_only = set(tv) - set(vv)
    v_only = set(vv) - set(tv)

    print("\n" + "─" * 72)
    print("  1. VIDEOS ENTRE SPLITS")
    print("─" * 72)
    if shared:
        print(f"\n  ✅ {len(shared)} videos en ambos splits:")
        for v in sorted(shared):
            print(f"      {v}: {len(tv[v])} train, {len(vv[v])} val")
    else:
        print(f"\n  ❌ CRÍTICO: 0 videos compartidos entre train y val.")
        print(f"     Train: {len(t_only)} videos exclusivos | Val: {len(v_only)} videos exclusivos")
        print("     → YOLO aprende patrones de escena/cámara de train que NO existen en val.")
        print("       Esta es MUY probablemente la causa de tu overfitting.")

    if t_only:
        print(f"\n  Videos solo en TRAIN ({len(t_only)}):")
        for v in sorted(t_only):
            print(f"      {v}: {len(tv[v])} frames")
    if v_only:
        print(f"\n  Videos solo en VAL ({len(v_only)}):")
        for v in sorted(v_only):
            print(f"      {v}: {len(vv[v])} frames")

    # 2. CLASS DISTRIBUTION
    tc, vc = Counter(), Counter()
    t_areas, v_areas = [], []
    t_empty, v_empty, t_miss, v_miss = 0, 0, 0, 0
    t_bpi, v_bpi = [], []
    t_occ, v_occ = Counter(), Counter()

    for frames in tv.values():
        for _, lp in frames:
            if lp is None:
                t_miss += 1; t_bpi.append(0); continue
            boxes = parse_visdrone(lp, img_w, img_h)
            if not boxes: t_empty += 1
            t_bpi.append(len(boxes))
            for b in boxes:
                tc[b["class"]] += 1
                t_areas.append(b["area_rel"])
                t_occ[b["occlusion"]] += 1

    for frames in vv.values():
        for _, lp in frames:
            if lp is None:
                v_miss += 1; v_bpi.append(0); continue
            boxes = parse_visdrone(lp, img_w, img_h)
            if not boxes: v_empty += 1
            v_bpi.append(len(boxes))
            for b in boxes:
                vc[b["class"]] += 1
                v_areas.append(b["area_rel"])
                v_occ[b["occlusion"]] += 1

    all_cls = sorted(set(tc) | set(vc))
    tt = sum(tc.values()) or 1
    vt = sum(vc.values()) or 1
    imbal = []

    print("\n" + "─" * 72)
    print("  2. DISTRIBUCIÓN DE CLASES")
    print("─" * 72)
    print(f"\n  {'Clase':<20} {'Train':>8} {'Val':>8} {'Train%':>8} {'Val%':>8} {'Δ':>6}")
    print(f"  {'─'*20} {'─'*8} {'─'*8} {'─'*8} {'─'*8} {'─'*6}")

    for c in all_cls:
        t = tc.get(c, 0); v = vc.get(c, 0)
        tp = t/tt*100; vp = v/vt*100; d = abs(tp-vp)
        nm = VISDRONE_CLASSES.get(c, f"class_{c}")
        f = " ⚠️" if d > 5 else ""
        print(f"  {nm:<20} {t:>8} {v:>8} {tp:>7.1f}% {vp:>7.1f}% {d:>5.1f}%{f}")
        if d > 5: imbal.append((nm, d))

    if imbal:
        print(f"\n  ⚠️ {len(imbal)} clases con >5% de diferencia entre splits")

    # 3. LABEL QUALITY
    print("\n" + "─" * 72)
    print("  3. CALIDAD DE LABELS")
    print("─" * 72)
    print(f"\n  Train: {t_miss} sin label, {t_empty} vacías ({(t_miss+t_empty)/max(1,nt)*100:.1f}%)")
    print(f"  Val:   {v_miss} sin label, {v_empty} vacías ({(v_miss+v_empty)/max(1,nv)*100:.1f}%)")
    if t_bpi:
        print(f"  Boxes/frame train: media={sum(t_bpi)/len(t_bpi):.1f}, max={max(t_bpi)}")
    if v_bpi:
        print(f"  Boxes/frame val:   media={sum(v_bpi)/len(v_bpi):.1f}, max={max(v_bpi)}")

    occ_names = {0: "sin oclusión", 1: "parcial", 2: "fuerte"}
    if t_occ:
        print(f"\n  Oclusión train: ", end="")
        print(" | ".join(f"{occ_names.get(k,k)}: {t_occ[k]/sum(t_occ.values())*100:.0f}%" for k in sorted(t_occ)))
        print(f"  Oclusión val:   ", end="")
        print(" | ".join(f"{occ_names.get(k,k)}: {v_occ[k]/sum(v_occ.values())*100:.0f}%" for k in sorted(v_occ)))

    # 4. BOX SIZES
    print("\n" + "─" * 72)
    print("  4. TAMAÑOS DE BOUNDING BOXES (área relativa)")
    print("─" * 72)
    for areas, label in [(t_areas, "Train"), (v_areas, "Val")]:
        if not areas: continue
        s = sorted(areas); n = len(s)
        tiny = sum(1 for a in areas if a < 0.001)
        small = sum(1 for a in areas if 0.001 <= a < 0.01)
        med = sum(1 for a in areas if 0.01 <= a < 0.05)
        big = sum(1 for a in areas if a >= 0.05)
        print(f"\n  {label}: P10={s[int(n*.1)]:.5f} P50={s[n//2]:.5f} P90={s[int(n*.9)]:.5f}")
        print(f"    Tiny(<0.1%): {tiny/n*100:.0f}% | Small: {small/n*100:.0f}% | Med: {med/n*100:.0f}% | Large: {big/n*100:.0f}%")

    # 5. PER-VIDEO DETAIL
    print("\n" + "─" * 72)
    print("  5. DETALLE POR VIDEO")
    print("─" * 72)
    print(f"\n  {'Video':<30} {'Split':<7} {'Frames':>7} {'Boxes':>7} {'Box/fr':>7}")
    print(f"  {'─'*30} {'─'*7} {'─'*7} {'─'*7} {'─'*7}")
    for vid in sorted(set(list(tv) + list(vv))):
        for src, split in [(tv, "train"), (vv, "val")]:
            if vid not in src: continue
            n = len(src[vid])
            nb = sum(len(parse_visdrone(lp, img_w, img_h)) for _, lp in src[vid] if lp)
            print(f"  {vid:<30} {split:<7} {n:>7} {nb:>7} {nb/max(1,n):>7.1f}")

    # 6. DIAGNOSIS
    print("\n" + "=" * 72)
    print("  6. DIAGNÓSTICO Y RECOMENDACIONES")
    print("=" * 72)
    issues = []
    if not shared:
        issues.append(
            "🔴 CRÍTICO: Videos completamente separados entre train/val.\n"
            "    → Ejecuta rebuild_split.py para redistribuir frames de cada video.")
    if imbal:
        issues.append(f"🟡 {len(imbal)} clases desbalanceadas → se arregla con split stratificado.")
    if t_areas and v_areas:
        tm = sorted(t_areas)[len(t_areas)//2]
        vm = sorted(v_areas)[len(v_areas)//2]
        if tm > 0 and abs(tm-vm)/tm > 0.3:
            issues.append("🟡 Tamaños de objetos muy diferentes entre splits → augment scale=0.5")

    for i, issue in enumerate(issues, 1):
        print(f"\n  {i}. {issue}")
    if not issues:
        print("\n  ✅ Sin problemas críticos detectados.")

    print(f"""
{'='*72}
  COMANDO PARA RECONSTRUIR EL SPLIT:
{'='*72}

  python rebuild_split.py \\
    --train "{train_dir}" \\
    --val   "{val_dir}" \\
    --output-dir "{train_dir.parent / 'new_dataset'}" \\
    --val-ratio 0.2 --uniform-spacing --dry-run
    """)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--train", required=True)
    p.add_argument("--val", required=True)
    p.add_argument("--img-width", type=int, default=1920)
    p.add_argument("--img-height", type=int, default=1080)
    a = p.parse_args()
    analyze(Path(a.train), Path(a.val), a.img_width, a.img_height)

if __name__ == "__main__":
    main()