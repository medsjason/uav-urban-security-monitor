from ultralytics import YOLO

# Phase 1: Freeze backbone
model = YOLO("yolo26n.pt")
model.train(
    data="/home/group_1/Desktop/Data Analytics Group 1/yolo_dataset/stratified_v3/data.yaml",
    epochs=15,
    imgsz=1280,
    batch=16,
    freeze=10,
    lr0=0.001,
    lrf=0.01,
    warmup_epochs=2,
    patience=5,
    optimizer="AdamW",
    weight_decay=0.001,
    cos_lr=True,
    mosaic=1.0,
    mixup=0.1,
    scale=0.5,
    degrees=5.0,
    flipud=0.1,
    project="/home/group_1/Desktop/Data Analytics Group 1/runs",
    name="v3_phase1_freeze",
    save=True,
    plots=True,
    verbose=True,
)

# Phase 2: Full fine-tune
import glob
best = sorted(glob.glob("/home/group_1/Desktop/Data Analytics Group 1/runs/v3_phase1_freeze*/weights/best.pt"))[-1]
print(f"\nPhase 2 starting from: {best}")

model2 = YOLO(best)
model2.train(
    data="/home/group_1/Desktop/Data Analytics Group 1/yolo_dataset/stratified_v3/data.yaml",
    epochs=50,
    imgsz=1280,
    batch=16,
    freeze=0,
    lr0=0.0001,
    lrf=0.01,
    warmup_epochs=2,
    patience=10,
    optimizer="AdamW",
    weight_decay=0.001,
    cos_lr=True,
    mosaic=1.0,
    mixup=0.15,
    scale=0.5,
    degrees=5.0,
    flipud=0.1,
    project="/home/group_1/Desktop/Data Analytics Group 1/runs",
    name="v3_phase2_finetune",
    save=True,
    save_period=5,
    plots=True,
    verbose=True,
)