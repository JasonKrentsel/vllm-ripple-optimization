FROM runpod/pytorch@sha256:0e4233027c75e504110202dfd5c5ccc0b315826d9c5cb808738982dffcfda2ec

USER root
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ENV UV_PYTHON_DOWNLOADS=never PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1

# No GPU is needed during the build. Restore the tested runtime bytes and wheels.
RUN /usr/bin/python3.12 -c 'import sys; assert sys.version_info[:3] == (3,12,3), sys.version' \
    && curl -LsSf https://astral.sh/uv/0.13.4/install.sh -o /tmp/install-uv.sh \
    && UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh /tmp/install-uv.sh \
    && echo 'de77a01a86452cc465a734257b5a2073d41115d1b8bbfe84ac636af53851b499  /usr/local/bin/uv' | sha256sum -c -

COPY ripple-inference/results/candidate-vllm-final-width15-028/inputs-manifest.json /opt/ripple/epoch/inputs-manifest.json
COPY ripple-inference/results/candidate-vllm-final-width15-028/inputs-snapshot.tar /opt/ripple/epoch/inputs-snapshot.tar
COPY ripple-inference/reproducibility/materialize-inputs-v001/materialize_run_inputs.py /opt/ripple/materialize.py
COPY ripple-inference/deployment/rtx5000-72gb-v001/original-provenance.json /opt/ripple/portable/original-provenance.json
COPY ripple-inference/deployment/rtx5000-72gb-v001/vendor/verify_environment_v001.py /opt/ripple/portable/vendor/verify_environment_v001.py
COPY ripple-inference/deployment/rtx5000-72gb-v001/vendor/restore_models.py /opt/ripple/portable/vendor/restore_models.py
COPY ripple-inference/scripts/rebuild_environment.py /opt/ripple/rebuild_environment.py
RUN /usr/bin/python3.12 /opt/ripple/materialize.py \
      --manifest /opt/ripple/epoch/inputs-manifest.json --destination /workspace/ripple-opt \
    && /usr/bin/python3.12 /opt/ripple/rebuild_environment.py \
      --lock /workspace/ripple-opt/environment/vllm-cu132-2deea9af9/requirements.lock \
      --environment /workspace/ripple-opt/venvs/vllm-offline-check-001 --python /usr/bin/python3.12 \
    && /workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python -I -B \
      /opt/ripple/portable/vendor/verify_environment_v001.py \
      --provenance /opt/ripple/portable/original-provenance.json \
      --provenance-sha256 0006483c744fb648bb2a43cca11d9c943d160733516ff9fe4463673b1b7df071 \
      --expected-prefix /workspace/ripple-opt/venvs/vllm-offline-check-001 \
      --expected-count 199 --output /opt/ripple/build-environment-check.json

COPY ripple-inference/deployment/docker-v001/entrypoint.py /opt/ripple/docker/entrypoint.py

# Reuse the measured runtime's cache paths across restarts.
ENV PATH=/workspace/ripple-opt/venvs/vllm-offline-check-001/bin:/usr/local/cuda/bin:/usr/local/bin:/usr/bin:/bin \
    XDG_CACHE_HOME=/workspace/ripple-opt/cold-serving-check-001/xdg \
    VLLM_CACHE_ROOT=/workspace/ripple-opt/cold-serving-check-001/vllm \
    VLLM_ASSETS_CACHE=/workspace/ripple-opt/cold-serving-check-001/vllm-assets \
    TORCHINDUCTOR_CACHE_DIR=/workspace/ripple-opt/cold-serving-check-001/inductor-initial \
    TRITON_CACHE_DIR=/workspace/ripple-opt/cold-serving-check-001/triton/cache \
    TRITON_HOME=/workspace/ripple-opt/cold-serving-check-001/triton-home \
    TRITON_DUMP_DIR=/workspace/ripple-opt/cold-serving-check-001/triton/dump \
    TRITON_OVERRIDE_DIR=/workspace/ripple-opt/cold-serving-check-001/triton/override \
    TORCH_EXTENSIONS_DIR=/workspace/ripple-opt/cold-serving-check-001/torch-extensions \
    FLASHINFER_WORKSPACE_BASE=/workspace/ripple-opt/cold-serving-check-001/flashinfer-base \
    FLASHINFER_CUBIN_DIR=/workspace/ripple-opt/cold-serving-check-001/flashinfer-cubins \
    FLASHINFER_AUTOTUNE_CACHE_DIR=/workspace/ripple-opt/cold-serving-check-001/flashinfer-autotune \
    VLLM_FLASHINFER_AUTOTUNE_CACHE_DIR=/workspace/ripple-opt/cold-serving-check-001/vllm-flashinfer-autotune \
    CUTE_DSL_CACHE_DIR=/workspace/ripple-opt/cold-serving-check-001/cute-dsl \
    CUDA_CACHE_PATH=/workspace/ripple-opt/cold-serving-check-001/cuda-driver \
    HF_HOME=/workspace/ripple-opt/cold-serving-check-001/huggingface \
    FLASHINFER_NO_DOWNLOAD=1 \
    HF_HUB_DISABLE_TELEMETRY=1 \
    VLLM_NO_USAGE_STATS=1 \
    TORCHINDUCTOR_FX_GRAPH_REMOTE_CACHE=0 \
    TORCHINDUCTOR_AUTOTUNE_REMOTE_CACHE=0 \
    TORCHINDUCTOR_BUNDLED_AUTOTUNE_REMOTE_CACHE=0

WORKDIR /workspace/ripple-opt
ENTRYPOINT ["/usr/bin/python3.12", "-u", "/opt/ripple/docker/entrypoint.py"]
