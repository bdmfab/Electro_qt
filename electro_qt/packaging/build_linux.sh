#!/usr/bin/env bash
# Build the Linux program: run from the project folder.  Needs python3 (3.10+) with venv.
set -e
cd "$(dirname "$0")/.."          # always work from the project folder, wherever this is started
python3 -m venv build_venv
. build_venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean packaging/electro_qt.spec
cp packaging/install_linux.sh dist/Electro_qt/install_linux.sh
chmod +x dist/Electro_qt/install_linux.sh
VER=$(python -c "import electro; print(electro.__version__)")
tar -C dist -czf "dist/Electro_qt-$VER-linux.tar.gz" Electro_qt
echo
echo "Program folder: dist/Electro_qt   (run dist/Electro_qt/Electro_qt)"
echo "Hand-out file:  dist/Electro_qt-$VER-linux.tar.gz   (unpack, then run ./install_linux.sh inside it for the menu entry and icon)"
echo "Needs on the target machine:  sudo apt install libxcb-cursor0"
