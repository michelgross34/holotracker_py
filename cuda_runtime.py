"""Locate installed CUDA DLLs without a dependency on holotracker_ai."""
import os
from pathlib import Path
from contextlib import contextmanager, ExitStack
@contextmanager
def cuda_dll_context():
    with ExitStack() as stack:
        if os.name == 'nt':
            candidates = [os.getenv('HOLOTRACKER_CUDA_BIN'), str(Path(os.getenv('CUDA_PATH', r'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8'))/'bin'), r'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin']
            seen=set()
            for path in candidates:
                if path and Path(path).is_dir() and path not in seen:
                    stack.enter_context(os.add_dll_directory(path));seen.add(path)
        yield
