# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置 — 智能排课系统"""

import os
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None

# 项目根目录（spec文件所在目录）
PROJECT_ROOT = Path(SPECPATH).resolve() if 'SPECPATH' in dir() else Path(os.path.dirname(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __file__))).resolve()
SRC_DIR = PROJECT_ROOT / 'src'
STATIC_DIR = SRC_DIR / 'scheduling_system' / 'static'

a = Analysis(
    [str(PROJECT_ROOT / 'src' / 'scheduling_system' / 'launcher.py')],
    pathex=[str(SRC_DIR)],
    binaries=[],
    datas=[
        (str(STATIC_DIR), 'scheduling_system/static'),
    ],
    hiddenimports=[
        'uvicorn.logging',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan.on',
        'sqlalchemy.sql.default_comparator',
        'scheduling_system.models.schemas',
        'scheduling_system.engine.constraints',
        'scheduling_system.engine.genetic',
        'scheduling_system.engine.scheduler',
        'scheduling_system.api.teachers',
        'scheduling_system.api.courses',
        'scheduling_system.api.classrooms',
        'scheduling_system.api.classes',
        'scheduling_system.api.teaching_plans',
        'scheduling_system.api.timeslots',
        'scheduling_system.api.scheduling',
        'scheduling_system.api.export',
        'scheduling_system.api.smart_import',
    ] + collect_submodules('openpyxl'),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'httpx'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='智能排课系统',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='智能排课系统',
)
