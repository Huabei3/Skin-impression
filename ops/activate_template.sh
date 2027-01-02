#!/usr/bin/env bash
# Source this file in an AutoDL clone to attach the data-disk runtime.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    echo "Use: source /root/autodl-tmp/deepskin_module/ops/activate_template.sh" >&2
    exit 2
fi

deepskin_link_checked() {
    local src="$1" dest="$2"
    [[ -e "$src" ]] || { echo "Missing $src" >&2; return 1; }
    if [[ -e "$dest" || -L "$dest" ]]; then
        [[ "$src" -ef "$dest" ]] || { echo "Path conflict: $dest" >&2; return 1; }
    else
        mkdir -p "$(dirname "$dest")" && ln -sT "$src" "$dest" || return 1
    fi
}

deepskin_attach() {
    local base=/root/autodl-tmp m=/root/miniconda3
    local runtime="$base/deepskin_runtime"
    local project="$base/deepskin_module" folder
    if [[ -d "$runtime/deepskin" ]]; then
        deepskin_link_checked "$runtime/deepskin" "$m/envs/deepskin" || return 1
        deepskin_link_checked "$base/gt30_pair_fix1" "$base/gt" || return 1
        export TORCH_HOME="$runtime/cache/torch" HF_HOME="$runtime/cache/huggingface"
    else
        # inst1 has its own Conda installation and a historical gt directory.
        [[ -x "$m/envs/deepskin/bin/python" ]] || return 1
    fi
    if ! command -v tmux >/dev/null; then
        deepskin_link_checked "$runtime/bin/tmux" /usr/local/bin/tmux || return 1
    fi
    source "$m/etc/profile.d/conda.sh" || return 1
    conda activate "$m/envs/deepskin" || return 1
    export GT="$base/gt30_pair_fix1/toMax_gt.xlsx" DATA="$base"
    if [[ ! "$base/gt" -ef "$base/gt30_pair_fix1" ]]; then
        export DATA="$project/_local/data"
        for folder in rendered_face rendered_2max mask peggy; do
            deepskin_link_checked "$base/$folder" "$DATA/$folder" || return 1
        done
        deepskin_link_checked "$base/gt30_pair_fix1" "$DATA/gt" || return 1
    fi
    [[ -f "$GT" && "$GT" -ef "$DATA/gt/toMax_gt.xlsx" ]] || return 1
    export OUT="$project/predict_p/output"
    export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
    cd "$base/deepskin_module" || return 1
    [[ "$(command -v python)" -ef "$m/envs/deepskin/bin/python" ]]
}
deepskin_attach || return 1
unset -f deepskin_link_checked deepskin_attach
