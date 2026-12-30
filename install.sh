#!/bin/bash
# Installatie van de pubquiz op Raspberry Pi OS (met bureaublad).
# Gebruik:  bash install.sh
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"

echo "== 1/4 Pakketten installeren"
sudo apt-get update
sudo apt-get install -y python3-pygame python3-gpiozero python3-requests python3-bs4
sudo apt-get install -y python3-lgpio || true      # nodig voor gpiozero op nieuwere Pi OS

echo "== 2/4 Quizvragen ophalen van deonlinepubquiz.nl"
python3 "$DIR/fetch_vragen.py" || echo "!! Ophalen mislukt: er wordt vragen_voorbeeld.json gebruikt."

echo "== 3/4 Schermbeveiliging uitzetten"
sudo raspi-config nonint do_blanking 1 || true

echo "== 4/4 Automatisch starten bij het opstarten"
mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/pubquiz.desktop" <<EOT
[Desktop Entry]
Type=Application
Name=Pubquiz
Path=$DIR
Exec=python3 $DIR/pubquiz.py
EOT

echo
echo "Klaar. Test nu:   python3 $DIR/pubquiz.py"
echo "Daarna herstarten (sudo reboot): de quiz start dan vanzelf."
