#!/usr/bin/env python3
"""
=============================================================================
  RUN TEST — Evaluate YOLO model on VisDrone VID test-dev
=============================================================================
USO:
  /home/group_1/Desktop/yolo-jetson-env/bin/python \
    "/home/group_1/Desktop/Data Analytics Group 1/scripts/run_test.py"

  # Or with a specific model:
  /home/group_1/Desktop/yolo-jetson-env/bin/python \
    "/home/group_1/Desktop/Data Analytics Group 1/scripts/run_test.py" \
    --model "/path/to/your/best.pt"
=============================================================================
"""

import argparse
import os
import sys
from datetime import datetime

PROJECT_DIR = "/home/group_1/Desktop/Data Analytics Group 1"
RUNS_DIR = f"{PROJECT_DIR}/runs"
TEST_YAML = f"{PROJECT_DIR}/yolo_dataset/test_set_v2/test_data.yaml"

# Default: best model from phase 2
DEFAULT_MODEL = f"{RUNS_DIR}/phase2_finetune-2/weights/best.pt"

def main():
    p = argparse.ArgumentParser(description="Evaluate on VisDrone VID test-dev")
    p.add_argument("--model", default=DEFAULT_MODEL, help="Path to model .pt")
    p.add_argument("--imgsz", type=int, default=1280, help="Image size for evaluation")
    p.add_argument("--batch", type=int, default=8, help="Batch size")
    p.add_argument("--conf", type=float, default=0.001, help="Confidence threshold")
    p.add_argument("--iou", type=float, default=0.6, help="IoU threshold for NMS")
    a = p.parse_args()

    print("=" * 60)
    print(f"  YOLO TEST EVALUATION — VisDrone VID test-dev")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    if not os.path.exists(a.model):
        print(f"\nERROR: Model not found: {a.model}")
        # Try to find alternatives
        import glob
        candidates = glob.glob(f"{RUNS_DIR}/*/weights/best.pt") + \
                     glob.glob(f"{RUNS_DIR}/*/weights/best.pt")
        if candidates:
            print("\nAvailable models:")
            for c in sorted(candidates):
                print(f"  {c}")
        sys.exit(1)

    if not os.path.exists(TEST_YAML):
        print(f"\nERROR: Test config not found: {TEST_YAML}")
        print("Run prepare_test.py first.")
        sys.exit(1)

    print(f"\n  Model:  {a.model}")
    print(f"  Data:   {TEST_YAML}")
    print(f"  ImgSz:  {a.imgsz}")
    print(f"  Batch:  {a.batch}")
    print(f"  Conf:   {a.conf}")
    print(f"  IoU:    {a.iou}")

    from ultralytics import YOLO
    import torch

    if torch.cuda.is_available():
        gpu = torch.cuda.get_device_name(0)
        mem = torch.cuda.get_device_properties(0).total_memory / 1024**3
        print(f"  GPU:    {gpu} ({mem:.0f} GB)")

    # Load model
    model = YOLO(a.model)

    # Run evaluation
    print("\n" + "=" * 60)
    print("  RUNNING EVALUATION...")
    print("=" * 60)

    metrics = model.val(
        data=TEST_YAML,
        split="test",
        imgsz=a.imgsz,
        batch=a.batch,
        conf=a.conf,
        iou=a.iou,
        project=RUNS_DIR,
        name="test_evaluation",
        plots=True,
        verbose=True,
    )

    # Print results
    print("\n" + "=" * 60)
    print("  TEST RESULTS")
    print("=" * 60)
    print(f"\n  mAP50:        {metrics.box.map50:.4f}")
    print(f"  mAP50-95:     {metrics.box.map:.4f}")
    print(f"  Precision:    {metrics.box.mp:.4f}")
    print(f"  Recall:       {metrics.box.mr:.4f}")

    # Per-class results
    print(f"\n  Per-class mAP50:")
    names = {0: "pedestrian", 1: "people", 2: "bicycle", 3: "car", 4: "van",
             5: "truck", 6: "tricycle", 7: "awning-tricycle", 8: "bus", 9: "motor"}
    for i, ap in enumerate(metrics.box.ap50):
        print(f"    {names.get(i, f'class_{i}'):<20} {ap:.4f}")

    print(f"\n  Model:   {a.model}")
    print(f"  Results: {RUNS_DIR}/test_evaluation/")
    print(f"\n  {'='*60}")
    print(f"  EVALUATION COMPLETE — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  {'='*60}")


if __name__ == "__main__":
    main()
