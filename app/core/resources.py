from pathlib import Path

import psutil


def resources(directory: Path) -> dict:
    memory = psutil.virtual_memory()
    return {
        "logical_cpus": psutil.cpu_count(),
        "cpu_percent": psutil.cpu_percent(),
        "ram_total_bytes": memory.total,
        "ram_available_bytes": memory.available,
        "disk_free_bytes": psutil.disk_usage(str(directory)).free,
    }
