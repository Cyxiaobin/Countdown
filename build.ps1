# 一键打包绿色便携版 EXE（输出至 dist\倒计时器\倒计时器.exe）
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# 1. Generate app.ico from Courteous SVG emblem (PNG-embedded ICO, supported on Vista+)
python -c "
import os, struct, sys
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QApplication
from ui.assets import COURTEOUS_SVG_LARGE, render_svg_pixmap

app = QApplication(sys.argv)
sizes = [16, 32, 48, 64, 128, 256]
pngs = []
for sz in sizes:
    pm = render_svg_pixmap(COURTEOUS_SVG_LARGE, sz)
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    pm.save(buf, 'PNG')
    pngs.append((sz, bytes(buf.data())))

# Build ICO container
header = struct.pack('<HHH', 0, 1, len(pngs))
offset = 6 + 16 * len(pngs)
entries = bytearray()
blobs = bytearray()
for sz, blob in pngs:
    w = 0 if sz >= 256 else sz
    h = 0 if sz >= 256 else sz
    entries += struct.pack('<BBBBHHII', w, h, 0, 0, 1, 32, len(blob), offset)
    blobs += blob
    offset += len(blob)

with open('app.ico', 'wb') as f:
    f.write(header + entries + blobs)
print('Generated app.ico')
"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# 2. Build portable EXE with unused PySide6 modules excluded for smaller size
python -m PyInstaller --noconfirm --clean --windowed --onedir `
    --name "倒计时器" `
    --icon "app.ico" `
    --add-data "Wav;Wav" `
    --exclude-module PySide6.QtWebEngineCore `
    --exclude-module PySide6.QtWebEngineWidgets `
    --exclude-module PySide6.QtWebEngineQuick `
    --exclude-module PySide6.QtPdf `
    --exclude-module PySide6.QtPdfWidgets `
    --exclude-module PySide6.QtQml `
    --exclude-module PySide6.QtQuick `
    --exclude-module PySide6.QtQuickWidgets `
    --exclude-module PySide6.Qt3DCore `
    --exclude-module PySide6.Qt3DRender `
    --exclude-module PySide6.QtMultimedia `
    --exclude-module PySide6.QtMultimediaWidgets `
    --exclude-module PySide6.QtCharts `
    --exclude-module PySide6.QtSql `
    --exclude-module PySide6.QtNetwork `
    --exclude-module PySide6.QtOpenGL `
    --exclude-module PySide6.QtOpenGLWidgets `
    --exclude-module PySide6.QtDesigner `
    --exclude-module PySide6.QtTest `
    main.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# 3. Place editable config.ini, Wav/, and optional cloudflared.exe right next to 倒计时器.exe
$outDir = Join-Path $PSScriptRoot "dist\倒计时器"
Copy-Item -Path (Join-Path $PSScriptRoot "config.ini") -Destination $outDir -Force
New-Item -ItemType Directory -Force -Path (Join-Path $outDir "Wav") | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot "Wav\*") -Destination (Join-Path $outDir "Wav\") -Force
$cfBin = Join-Path $PSScriptRoot "cloudflared.exe"
if (Test-Path $cfBin) {
    Copy-Item -Path $cfBin -Destination $outDir -Force
    Write-Output "Bundled cloudflared.exe into $outDir"
}

Write-Output "Build finished: $outDir\倒计时器.exe"
