# TASK: Fix Export JSON Format (Hardware Info)

## Obiettivo
Popolare l'oggetto `hardware_info` nell'esportazione JSON usando la libreria standard di Python, senza aggiungere dipendenze esterne.

### 1. `app/services/exporter.py`
Aggiungi le seguenti importazioni in cima al file, subito sotto `import json`:
```python
import os
import platform
import subprocess
import re
```

Aggiungi questa funzione helper subito prima di `def export_run_json`:
```python
def _get_hardware_info() -> dict:
    info = {
        "os": platform.system(),
        "kernel": platform.release(),
        "cpu_model": platform.processor() or "Unknown",
        "cpu_cores": os.cpu_count() or "Unknown",
        "ram_total": "Unknown",
        "gpu_model": "Unknown",
        "gpu_driver": "Unknown",
        "gpu_vram": "Unknown",
        "cuda_version": "Unknown"
    }

    if platform.system() == "Linux":
        try:
            with open("/etc/os-release") as f:
                lines = dict(l.strip().split("=", 1) for l in f if "=" in l)
                if "PRETTY_NAME" in lines:
                    info["os"] = lines["PRETTY_NAME"].strip('"')
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        info["ram_total"] = f"{kb // 1024 // 1024}Gi"
                        break
            with open("/proc/cpuinfo") as f:
                for line in f:
                    if line.startswith("model name"):
                        info["cpu_model"] = line.split(":", 1)[1].strip()
                        break
        except Exception:
            pass

    # Try to fetch NVIDIA GPU data
    try:
        smi = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
            text=True, timeout=2
        ).strip().split(', ')
        info["gpu_model"], info["gpu_driver"], info["gpu_vram"] = smi[0], smi[1], smi[2]
        
        smi_full = subprocess.check_output(["nvidia-smi"], text=True, timeout=2)
        match = re.search(r"CUDA Version:\s*([\d\.]+)", smi_full)
        if match:
            info["cuda_version"] = match.group(1)
    except Exception:
        pass

    return info
```

Sostituisci la definizione della variabile `metadata` all'interno di `export_run_json` con:
```python
    metadata = {
        "timestamp": run_dict.get("started_at") or run_dict.get("created_at"),
        "rag_model": run_dict.get("rag_model", ""),
        "embedding_model": run_dict.get("embedding_model", ""),
        "retriever_config": {"top_k": run_dict.get("top_k", 8)},
        "evaluator_model": None,
        "hardware_info": _get_hardware_info(),
    }
```

