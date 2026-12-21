# DevLauncher

[日本語](README.md)

[![Download for Windows (.exe)](https://img.shields.io/badge/Windows_x64-Download_.exe-0969DA?style=for-the-badge)](https://github.com/isisi007/DevLauncher/releases/latest/download/DevLauncher.exe)

[SHA-256 checksums](https://github.com/isisi007/DevLauncher/releases/latest/download/SHA256SUMS.txt)

Double-click DevLauncher.exe to start. No Python installation is required. Save it in a writable folder. Keep the adjacent data folder when updating. The executable is unsigned.

A Windows 11 desktop launcher with a Japanese interface. Search projects by name, path, description or tag. Pin favorites, track progress and check the current Git branch.

![DevLauncher with fictional projects](demo.png)

## Run on Windows x64

[Download the portable ZIP](https://github.com/isisi007/DevLauncher/releases/latest). Extract it to a writable folder and open DevLauncher.exe. No Python installation is required. The executable is unsigned. Compare the ZIP hash with SHA256SUMS.txt using Get-FileHash in PowerShell.

To run from source, install Python 3.11 with Tkinter and run `py -3 devlauncher.py`. Git and the VS Code CLI are optional.

## First project

1. Choose **＋ プロジェクトを追加** and select a project folder. Double-click a project to open Explorer.
2. Select **＋ コマンドを追加** to save a CMD command. Check the folder and command before running it. Commands run with your permissions.
3. Choose **DB バックアップ** to save a database copy. Project files are separate.

History is shared across projects and survives project removal. Never enter credentials. The unencrypted database lives in `data/devlauncher.db` beside the executable or script. Close all instances before replacing the database with a trusted backup. Keep the data folder when upgrading.

## Development

Run `py -3 -m unittest -v test_devlauncher` in a desktop session. To build the portable executable with Python 3.11 and PyInstaller 6.22.3, run `python -m PyInstaller --onefile --windowed --name DevLauncher devlauncher.py`.
