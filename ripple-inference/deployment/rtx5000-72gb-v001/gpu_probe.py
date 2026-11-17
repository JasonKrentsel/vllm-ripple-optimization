"""Short-lived probe; CUDA is imported only in this separate process."""
import json
import sys


def nvml_snapshot():
    import pynvml
    pynvml.nvmlInit()
    try:
        count = pynvml.nvmlDeviceGetCount()
        if count != 1:
            raise RuntimeError('This deployment requires one physical GPU')
        device = pynvml.nvmlDeviceGetHandleByIndex(0)
        memory = pynvml.nvmlDeviceGetMemoryInfo(device)
        return {'nvml_device_count': count, 'nvml_total_bytes': memory.total,
                'nvml_free_bytes': memory.free, 'nvml_used_bytes': memory.used,
                'compute_pids': [p.pid for p in pynvml.nvmlDeviceGetComputeRunningProcesses(device)],
                'gpu_uuid': pynvml.nvmlDeviceGetUUID(device),
                'gpu_name': pynvml.nvmlDeviceGetName(device),
                'driver': pynvml.nvmlSystemGetDriverVersion()}
    finally:
        pynvml.nvmlShutdown()


def main():
    before = nvml_snapshot()
    result = {'before_cuda': before}
    if sys.argv[1:] == ['cuda']:
        import torch
        count = torch.cuda.device_count()
        if count != 1:
            raise RuntimeError('This deployment requires one visible CUDA GPU')
        free, total = torch.cuda.mem_get_info(0)
        result.update(cuda_device_count=count, cuda_free_bytes=free, cuda_total_bytes=total,
                      sm=list(torch.cuda.get_device_capability(0)),
                      torch_version=torch.__version__, torch_cuda=torch.version.cuda)
    elif sys.argv[1:] != ['nvml']:
        raise ValueError('Use cuda or nvml')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
