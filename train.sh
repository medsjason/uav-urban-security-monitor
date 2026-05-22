#!/bin/bash
# =============================================================================
#  ENTRENAMIENTO YOLO26n — Split Stratificado + Freeze Backbone
#  Para Jetson Orin 64GB
# =============================================================================
#
#  USO:
#    chmod +x train.sh
#    bash train.sh
#
#  El script crea una sesión tmux llamada "yolo_train" para que no se
#  pierda si se va la luz o se cierra la terminal.
#
#  Para reconectarte después:
#    tmux attach -t yolo_train
#
#  Para ver logs en tiempo real desde otra terminal:
#    tail -f /home/group_1/Desktop/Data\ Analytics\ Group\ 1/runs/train_log.txt
# =============================================================================

# ── CONFIGURACIÓN ──────────────────────────────────────────────────────────
PROJECT_DIR="/home/group_1/Desktop/Data Analytics Group 1"
DATA_YAML="${PROJECT_DIR}/yolo_dataset/stratified_v2/data.yaml"
RUNS_DIR="${PROJECT_DIR}/runs"
LOG_FILE="${RUNS_DIR}/train_log.txt"
MODEL="yolo26n.pt"

# Crear directorio de runs si no existe
mkdir -p "${RUNS_DIR}"

# ── TMUX SESSION ───────────────────────────────────────────────────────────
SESSION_NAME="yolo_train"

# Matar sesión previa si existe
tmux kill-session -t ${SESSION_NAME} 2>/dev/null

echo "============================================="
echo "  Lanzando entrenamiento en tmux: ${SESSION_NAME}"
echo "============================================="
echo ""
echo "  Para reconectarte:  tmux attach -t ${SESSION_NAME}"
echo "  Para ver logs:      tail -f \"${LOG_FILE}\""
echo ""

# ── SCRIPT DE ENTRENAMIENTO (se ejecuta dentro de tmux) ───────────────────
TRAIN_SCRIPT=$(cat << 'PYTHON_SCRIPT'
import os
import sys
import time
from datetime import datetime

# Paths
PROJECT_DIR = "/home/group_1/Desktop/Data Analytics Group 1"
DATA_YAML = f"{PROJECT_DIR}/yolo_dataset/stratified_v2/data.yaml"
RUNS_DIR = f"{PROJECT_DIR}/runs"

print("=" * 60)
print(f"  YOLO26n Training — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("=" * 60)

# ── Verificar que el data.yaml existe ──
if not os.path.exists(DATA_YAML):
    print(f"ERROR: No se encuentra {DATA_YAML}")
    sys.exit(1)

print(f"\n  Data:    {DATA_YAML}")
print(f"  Runs:    {RUNS_DIR}")
print(f"  Model:   yolo26n.pt")

# ── Import Ultralytics ──
try:
    from ultralytics import YOLO
    print(f"  Ultralytics importado correctamente")
except ImportError:
    print("ERROR: pip install ultralytics")
    sys.exit(1)

# ── Verificar GPU ──
import torch
if torch.cuda.is_available():
    gpu_name = torch.cuda.get_device_name(0)
    gpu_mem = torch.cuda.get_device_properties(0).total_memory / 1024**3
    print(f"  GPU:     {gpu_name} ({gpu_mem:.0f} GB)")
else:
    print("  ⚠️  No se detecta GPU, entrenando en CPU (será muy lento)")

print()

# ==========================================================================
#  FASE 1: Freeze backbone — Solo entrenar el detection head
#  Esto es conservador: el backbone mantiene lo aprendido en COCO y solo
#  ajustamos las capas de detección a tus clases VisDrone.
# ==========================================================================
print("=" * 60)
print("  FASE 1: Freeze backbone (solo detection head)")
print("=" * 60)

model = YOLO("yolo26n.pt")

results_phase1 = model.train(
    data=DATA_YAML,
    epochs=15,
    imgsz=1280,
    batch=16,              # Auto-batch: Ultralytics calcula el máximo para tu GPU
    freeze=10,             # Congelar las primeras 10 capas (backbone)
    lr0=0.001,             # Learning rate conservador
    lrf=0.01,              # LR final = lr0 * lrf
    warmup_epochs=2,       # Warmup suave
    patience=5,            # Early stopping: para si val no mejora en 5 epochs
    optimizer="AdamW",
    weight_decay=0.001,
    cos_lr=True,           # Cosine LR scheduler
    # Augmentaciones moderadas (no demasiado agresivas con freeze)
    mosaic=1.0,
    mixup=0.1,
    scale=0.5,             # Importante para VisDrone (objetos muy pequeños)
    degrees=5.0,
    flipud=0.1,            # Drones pueden tener orientaciones variadas
    # Proyecto y nombre
    project=RUNS_DIR,
    name="phase1_freeze",
    save=True,
    save_period=5,         # Guardar checkpoint cada 5 epochs
    plots=True,
    verbose=True,
)

phase1_best = f"{RUNS_DIR}/phase1_freeze/weights/best.pt"
print(f"\n  Fase 1 completada. Best model: {phase1_best}")

# ==========================================================================
#  FASE 2: Fine-tune completo — Descongelar todo con LR muy bajo
#  Partimos del mejor checkpoint de fase 1 y ajustamos todo el modelo
#  con un learning rate mucho más bajo para no destruir lo aprendido.
# ==========================================================================
print("\n" + "=" * 60)
print("  FASE 2: Fine-tune completo (LR bajo)")
print("=" * 60)

model2 = YOLO(phase1_best)

results_phase2 = model2.train(
    data=DATA_YAML,
    epochs=10,
    imgsz=1280,
    batch=16,
    freeze=0,              # Todo descongelado
    lr0=0.0001,            # 10x más bajo que fase 1
    lrf=0.01,
    warmup_epochs=1,
    patience=3,            # Early stopping más agresivo
    optimizer="AdamW",
    weight_decay=0.001,
    cos_lr=True,
    # Augmentaciones
    mosaic=1.0,
    mixup=0.15,
    scale=0.5,
    degrees=5.0,
    flipud=0.1,
    # Proyecto
    project=RUNS_DIR,
    name="phase2_finetune",
    save=True,
    save_period=3,
    plots=True,
    verbose=True,
)

phase2_best = f"{RUNS_DIR}/phase2_finetune/weights/best.pt"
print(f"\n  Fase 2 completada. Best model: {phase2_best}")

# ==========================================================================
#  VALIDACIÓN FINAL
# ==========================================================================
print("\n" + "=" * 60)
print("  VALIDACIÓN FINAL")
print("=" * 60)

final_model = YOLO(phase2_best)
metrics = final_model.val(
    data=DATA_YAML,
    imgsz=1280,
    split="val",
    project=RUNS_DIR,
    name="final_validation",
    plots=True,
)

print(f"\n  mAP50:    {metrics.box.map50:.4f}")
print(f"  mAP50-95: {metrics.box.map:.4f}")
print(f"\n  Resultados guardados en: {RUNS_DIR}/final_validation/")
print(f"  Mejor modelo: {phase2_best}")
print(f"\n  {'='*60}")
print(f"  ENTRENAMIENTO COMPLETADO — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"  {'='*60}")
PYTHON_SCRIPT
)

# ── Guardar script Python temporal ─────────────────────────────────────────
TRAIN_PY="${RUNS_DIR}/_train_script.py"
echo "${TRAIN_SCRIPT}" > "${TRAIN_PY}"

# ── Lanzar en tmux ─────────────────────────────────────────────────────────
tmux new-session -d -s ${SESSION_NAME} \
    "cd \"${PROJECT_DIR}\" && python \"${TRAIN_PY}\" 2>&1 | tee \"${LOG_FILE}\"; echo ''; echo 'Entrenamiento terminado. Pulsa Enter para cerrar.'; read"

echo "  ✅ Entrenamiento lanzado en tmux session: ${SESSION_NAME}"
echo ""
echo "  Comandos útiles:"
echo "    tmux attach -t ${SESSION_NAME}        # Ver entrenamiento en vivo"
echo "    tail -f \"${LOG_FILE}\"     # Ver logs"
echo "    tmux kill-session -t ${SESSION_NAME}   # Parar entrenamiento"
echo ""