# Environment inspection

| Item | Detected value |
|---|---|
| OS | Windows 11, NT 10.0.26300.0 |
| CPU | 13th Gen Intel Core i5-1334U, 12 logical CPUs |
| RAM | 16,849,256,448 bytes total, 3,714,732,032 bytes available during inspection |
| GPU | Intel Iris Xe Graphics detected in the display registry |
| Disk C | 220,576,223,232 bytes free during initial inspection |
| Python | 3.14 registered at `C:\Python314\python.exe`; 3.12.10 at `%LOCALAPPDATA%\Programs\Python\Python312\python.exe`; WindowsApps alias also present |
| Git | 2.56.1.windows.2, system installation and bundled copy detected; identity configured |
| FFmpeg and FFprobe | 9.1-full_build-www.gyan.dev, both in `%LOCALAPPDATA%\Microsoft\WinGet\Links` |
| Ollama | Absent from PATH and standard per-user install location, no process detected. Port 11434 refused a direct loopback request. Model inventory unavailable. |
| Other tools | uv 0.13.14, WinGet, VS Code, Node.js and .NET CLI on PATH |

CIM queries were denied in the sandbox. The registry, Windows memory API,
Python environment, disk query and actual binary invocations supplied the values above.
