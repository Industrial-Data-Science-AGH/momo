# Symulacja Momo (MuJoCo) + Baseline ACT

Prosty pipeline symulacyjny dla zadania *pick-and-place* (przeniesienie czerwonej kostki do punktu docelowego) w MuJoCo z wykorzystaniem 6-osiowego ramienia z katedry w skali 27/32 (`robotic_arm_scaled`) oraz polityki **ACT** (Action Chunking with Transformers) z `lerobot 0.6.1`.

## Struktura katalogu
- `build_scene.py` — budowa sceny MuJoCo (ramię 27/32, stół, kostka, kamery `overview_cam` i `wrist_cam`, opcjonalne przeguby bazy).
- `record_demos.py` — skryptowane generowanie demonstracji i eksport do formatu `LeRobotDataset v3.0` (`video_backend="pyav"`).
- `eval_act.py` — ewaluacja wytrenowanych checkpointów ACT w MuJoCo (obsługa `temporal_ensemble_coeff` oraz zapisu wideo porównawczego MP4).

## Środowisko i dane
- **Sprzęt:** Arch Linux, AMD Radeon RX 7600 (8 GB VRAM, ROCm/HIP)
- **Zbiór danych:** 50 demonstracji (`12 400` klatek, `25 fps`, ok. `101 MB` na dysku), zapisanych lokalnie w `data/so101_pick_cube_v1` (wykluczone z Gita).
- **Konfiguracja ACT:** 51.6M parametrów, backbone `resnet18`, `chunk_size=50`, `n_action_steps=50`, `batch_size=8`, `use_amp=true` (`bf16`), `20 000` kroków (~1 h 25 min treningu).

## Wyniki ewaluacji (`20` epizodów, `--seed 1000`)

> **Te wyniki są dla ramienia SO-101 (model `robotstudio_so101`), a nie dla naszego ramienia 27/32.**
> Kod w tym katalogu używa już ramienia 27/32. Trening i ewaluację na nim trzeba powtórzyć ([#16](https://github.com/Industrial-Data-Science-AGH/momo/issues/16)).

| Konfiguracja | Success | Lifted | XY err (mean) | XY err (median) | `infer_avg` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `005000` (bez TE) | 4/20 (20.0%) | 18/20 (90%) | 0.078 m | 0.078 m | 4.0 ms |
| `010000` (bez TE) | 12/20 (60.0%) | 18/20 (90%) | 0.052 m | 0.010 m | 4.0 ms |
| `015000` (bez TE) | 13/20 (65.0%) | 20/20 (100%) | 0.042 m | 0.012 m | 4.0 ms |
| `020000` (bez TE) | 13/20 (65.0%) | 19/20 (95%) | 0.044 m | 0.016 m | 4.8 ms |
| **`015000` + TE (`0.01`)** | **20/20 (100.0%)** | **20/20 (100%)** | **0.007 m** | **0.005 m** | 26.1 ms |
| **`020000` + TE (`0.01`)** | **20/20 (100.0%)** | **20/20 (100%)** | **0.005 m** | **0.004 m** | 26.1 ms |

*Uwaga:* Włączenie *temporal ensembling* (`coeff=0.01`) odpytuje sieć w każdym kroku (`n_action_steps=1`), co podnosi czas inferencji z ~4.8 ms do ~26.1 ms (wciąż w budżecie 40 ms dla 25 fps), ale całkowicie eliminuje błędy na granicach chunków i redukuje średni błąd XY z 4.4 cm do 5 mm.

## Jak odtworzyć

### 1. Nagranie 50 demonstracji
```bash
MUJOCO_GL=egl python sim/record_demos.py --num-episodes 50 --root data/so101_pick_cube_v1 --overwrite
```

### 2. Trening ACT (`20 000` kroków)
```bash
lerobot-train \
  --dataset.repo_id=local/so101_pick_cube_v1 \
  --dataset.root=data/so101_pick_cube_v1 \
  --dataset.video_backend=pyav \
  --policy.type=act \
  --policy.device=cuda \
  --policy.use_amp=true \
  --policy.chunk_size=50 \
  --policy.n_action_steps=50 \
  --policy.push_to_hub=false \
  --save_checkpoint_to_hub=false \
  --wandb.enable=false \
  --output_dir=outputs/train/act_so101_v1 \
  --job_name=act_so101_v1 \
  --batch_size=8 \
  --num_workers=2 \
  --steps=20000 \
  --log_freq=100 \
  --save_freq=5000
```

### 3. Ewaluacja (z temporal ensembling)
```bash
MUJOCO_GL=egl python sim/eval_act.py \
  --checkpoint outputs/train/act_so101_v1/checkpoints/020000 \
  --num-episodes 20 \
  --seed 1000 \
  --temporal-ensemble-coeff 0.01 \
  --save-video-dir outputs/eval/act_so101_v1_20k_te \
  --max-videos 4
```
