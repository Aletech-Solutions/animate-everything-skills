#!/bin/bash
# Install + patch UniRig on the GPU box (RTX 5060 Ti, sm_120). Idempotent; run from this machine:
#   scp -r ~/.agents/skills/full-character/box oem@192.168.0.15:fullchar/ && ssh oem@192.168.0.15 'bash ~/fullchar/box/setup_unirig.sh'
# torch 2.7.1+cu128 (upstream's cu12x pins have no sm_120 kernels); no real flash-attn (no sm_120 build).
set -e
source ~/miniconda3/etc/profile.d/conda.sh
cd ~
[ -d UniRig ] || git clone --depth 1 https://github.com/VAST-AI-Research/UniRig
conda env list | grep -q '^unirig ' || conda create -y -q -n unirig python=3.11
conda activate unirig
export PIP_NO_CACHE_DIR=1
python -c "import torch, spconv, torch_scatter, torch_cluster, bpy" 2>/dev/null || {
  pip install -q torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
  grep -v -E '^(flash_attn|wandb)' UniRig/requirements.txt > /tmp/unirig-req.txt
  pip install -q -r /tmp/unirig-req.txt
  pip install -q spconv-cu126
  pip install -q torch_scatter torch_cluster -f https://data.pyg.org/whl/torch-2.7.0+cu128.html
  pip install -q numpy==1.26.4
}

# 1. flash_attn stand-in on torch SDPA (same maths and parameter names; PTv3 + skin MHA)
SP=$(python -c "import site; print(site.getsitepackages()[0])")
cp -r "$(dirname "$0")/flash_attn_shim/flash_attn" "$SP/"
D=$SP/flash_attn-2.0.0.dist-info
mkdir -p "$D"
printf "Metadata-Version: 2.1\nName: flash_attn\nVersion: 2.0.0\nSummary: SDPA shim (no CUDA kernels)\n" > "$D/METADATA"
echo flash_attn > "$D/top_level.txt"; : > "$D/RECORD"; echo shim > "$D/INSTALLER"

cd ~/UniRig
# 2. the skeleton model (transformers) must not ask for flash_attention_2
sed -i "s/_attn_implementation: flash_attention_2$/_attn_implementation: sdpa  # flash_attention_2 has no sm_120 build/" \
  configs/model/unirig_ar_350m_1024_81920_float32.yaml
# 3. torch>=2.6 weights_only loads: the skin checkpoint pickles its config as box.Box
grep -q add_safe_globals run.py || sed -i "0,/^import torch$/s//import torch\nimport box  # local: the skin checkpoint pickles its config as box.Box; allowlist it for weights_only loads\ntorch.serialization.add_safe_globals([box.box.Box])/" run.py
# 4. clean_bpy deletes while iterating bpy.data (skips items); start from an empty scene instead
for f in src/inference/merge.py src/data/extract.py; do
  grep -q "use_empty=True" $f || sed -i "0,/^def clean_bpy():$/s//def clean_bpy():\n    # local: start from an empty scene. Removing while iterating bpy.data skips items, and the\n    # leftover default mesh (Icosphere) was counted in the denormalization bbox.\n    bpy.ops.wm.read_factory_settings(use_empty=True)/" $f
done

python - <<'PY'
import torch, flash_attn, spconv.pytorch, bpy
print("torch", torch.__version__, torch.cuda.get_device_name(0), "bpy", bpy.app.version_string, "flash_attn", flash_attn.__version__)
PY
echo UNIRIG-READY
