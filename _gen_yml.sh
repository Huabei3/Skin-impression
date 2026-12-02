#!/bin/bash
# Generate YAML configs for new pyiqa models
cd /root/autodl-tmp/iqa_pytorch_train

TEMPLATE="/root/autodl-tmp/iqa_pytorch_train/options/train/deepskin/MANIQA/train_MANIQA_SA.yml"

# Models to generate: TYPE PRETRAINED_PATH
declare -A MODELS
MODELS[NIMA]=""
MODELS[TReS]=""
MODELS[CLIPIQA]=""
MODELS[TOPIQ_NR_Face]=""

for RACE in SA CA AS AF; do
    # Update meta_info path per race
    META="/root/autodl-tmp/iqa_pytorch_train/datasets/deepskin/${RACE}/meta_info.csv"
    
    for MODEL_TYPE in "${!MODELS[@]}"; do
        DIR="options/train/deepskin/${MODEL_TYPE}"
        YML="${DIR}/train_${MODEL_TYPE}_${RACE}.yml"
        mkdir -p "$DIR"
        
        cat > "$YML" << YEOF
name: ${MODEL_TYPE}_${RACE}_deepskin
model_type: GeneralIQAModel
num_gpu: 1
manual_seed: 42

datasets:
  train:
    name: deepskin_${RACE}
    type: GeneralNRDataset
    dataroot_target: /root/autodl-tmp/rendered_2max
    meta_info_file: ${META}
    split_index: split_name
    augment:
      resize: [256, 256]
      random_crop: 224
      hflip: true
    phase: train
    batch_size_per_gpu: 8
    num_worker_per_gpu: 4
  val:
    name: deepskin_${RACE}
    type: GeneralNRDataset
    dataroot_target: /root/autodl-tmp/rendered_2max
    meta_info_file: ${META}
    split_index: split_name
    phase: val

network:
  type: ${MODEL_TYPE}

path:
  root: ./experiments
  pretrain_network: null
  strict_load_g: true
  param_key_g: params

train:
  optim:
    type: AdamW
    lr: !!float 1e-5
    weight_decay: !!float 1e-4
  scheduler:
    type: CosineAnnealingLR
    T_max: 3000
    eta_min: !!float 1e-7
  total_iter: 3000
  warmup_iter: -1
  mos_loss_opt:
    type: L1Loss
    loss_weight: 1.0

val:
  val_freq: 200
  save_checkpoint_freq: 500
  key_metric: srcc
  save_img: false
  metrics:
    srcc:
      type: calculate_srcc
    plcc:
      type: calculate_plcc

logger:
  print_freq: 50
  save_latest_freq: 500
  save_checkpoint_freq: 500
  use_tb_logger: true
YEOF
        echo "Created: $YML"
    done
done

echo "=== All YAMLs generated ==="
ls -la options/train/deepskin/NIMA/
ls -la options/train/deepskin/TReS/
ls -la options/train/deepskin/CLIPIQA/
ls -la options/train/deepskin/TOPIQ_NR_Face/
