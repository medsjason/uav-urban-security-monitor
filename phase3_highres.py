#!/usr/bin/env python3
"""
=============================================================================
  FASE 3 — Fine-tune alta resolución (1920px)
=============================================================================
Parte del best.pt de fase 2 y entrena a 1920px para mejorar detección
de objetos pequeños (50% de VisDrone es tiny <0.1% área).

USO:
  /home/group_1/Desktop/yolo-jetson-env/bin/python \
    "/home/group_1/Desktop/Data Analytics Group 1/scripts/phase3_highres.py"

RESULTADOS:
  /home/group_1/Desktop/Data Analytics Group 1/runs/phase3_highres/
    weights/best.pt
    weights/last.pt
    results.csv
    *.jpg (plots)
=============================================================================
"""

import sys
import os
from datetime import datetime

# ── Configuración ──────────────────────────────────────────────────────────
PROJECT_DIR = "/home/group_1/Desktop/Data Analytics Group 1"
DATA_YAML   = f"{PROJECT_DIR}/yolo_dataset/stratified_v2/data.yaml"
RUNS_DIR    = f"{PROJECT_DIR}/runs"
PHASE2_BEST = f"{RUNS_DIR}/phase2_finetune-2/weights/best.pt"

# ── Verificaciones ─────────────────────────────────────────────────────────
print("=" * 60)
print(f"  FASE 3 — High Resolution Fine-tune")
print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("=" * 60)

for path, name in [(DATA_YAML, "data.yaml"), (PHASE2_BEST, "phase2 best.pt")]:
    if not os.path.exists(path):
        print(f"ERROR: No se encuentra {name}: {path}")
        sys.exit(1)
    print(f"  ✅ {name}: {path}")

# ── Import ─────────────────────────────────────────────────────────────────
from ultralytics import YOLO
import torch

if torch.cuda.is_available():
    gpu_name = torch.cuda.get_device_name(0)
    gpu_mem = torch.cuda.get_device_properties(0).total_memory / 1024**3
    print(f"  GPU: {gpu_name} ({gpu_mem:.0f} GB)")
else:
    print("  ⚠️  No GPU detectada")

# ── Fase 3: Alta resolución ───────────────────────────────────────────────
print("\n" + "=" * 60)
print("  ENTRENANDO: 1920px, LR bajo, partiendo de phase2 best")
print("=" * 60)

model = YOLO(PHASE2_BEST)

results = model.train(
    data=DATA_YAML,
    epochs=15,
    imgsz=1920,
    batch=4,              # Conservador para 1920px; bajar a 2 si peta
    freeze=0,
    lr0=0.00005,          # Muy bajo, solo pulir
    lrf=0.01,
    warmup_epochs=1,
    patience=7,           # Early stopping
    optimizer="AdamW",
    weight_decay=0.001,
    cos_lr=True,
    # Augmentaciones suaves a alta resolución
    mosaic=1.0,
    mixup=0.1,
    scale=0.3,
    degrees=3.0,
    flipud=0.1,
    # Guardado
    project=RUNS_DIR,
    name="phase3_highres",
    save=True,
    save_period=3,        # Checkpoint cada 3 epochs
    plots=True,
    verbose=True,
)

# ── Validación final ──────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("  VALIDACIÓN FINAL")
print("=" * 60)

best_path = f"{RUNS_DIR}/phase3_highres/weights/best.pt"
if not os.path.exists(best_path):
    # Ultralytics puede añadir sufijo si ya existe la carpeta
    import glob
    candidates = glob.glob(f"{RUNS_DIR}/phase3_highres*/weights/best.pt")
    if candidates:
        best_path = sorted(candidates)[-1]  # El más reciente

best_model = YOLO(best_path)
metrics = best_model.val(
    data=DATA_YAML,
    imgsz=1920,
    split="val",
    project=RUNS_DIR,
    name="phase3_final_val",
    plots=True,
)

print(f"\n  {'='*40}")
print(f"  RESULTADOS FINALES")
print(f"  {'='*40}")
print(f"  mAP50:      {metrics.box.map50:.4f}")
print(f"  mAP50-95:   {metrics.box.map:.4f}")
print(f"  Precision:  {metrics.box.mp:.4f}")
print(f"  Recall:     {metrics.box.mr:.4f}")
print(f"  Best model: {best_path}")
print(f"  {'='*40}")
print(f"  Terminado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"  {'='*40}")