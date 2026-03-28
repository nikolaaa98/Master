#!/bin/bash

set -e

# --- Putanje ---
BACKEND_DIR="./backend"
FRONTEND_DIR="./frontend"
VENV_DIR="$BACKEND_DIR/venv"
REQ_FILE="$BACKEND_DIR/requirements.txt"

echo "Podaci se učitavaju iz backend/app/data.json..."

# --- Kreiranje venv i instalacija zavisnosti ---
if [ -d "$VENV_DIR" ]; then
    echo "Postojeći venv će biti obrisan..."
    rm -rf "$VENV_DIR"
fi

echo "Pravim novi virtualni environment..."
python3 -m venv "$VENV_DIR"

echo "Aktiviram venv i instaliram zavisnosti..."
source "$VENV_DIR/bin/activate"
pip install --upgrade pip
pip install -r "$REQ_FILE"

# --- Pokretanje backend-a ---
echo "Pokrećem backend..."
export PYTHONPATH=.
(cd "$BACKEND_DIR" && ./venv/bin/python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000) &
BACK_PID=$!

# --- Malo čekanja pre frontend-a ---
sleep 2
echo "Pokrećem frontend..."
(cd "$FRONTEND_DIR" && npm start) &
FRONT_PID=$!

# --- Info za korisnika ---
sleep 2
echo "----------------------------------------"
echo "Frontend: http://localhost:3000"
echo "Backend:  http://localhost:8000"
echo "----------------------------------------"
echo "Za prekid oba procesa pritisni CTRL+C"

wait $BACK_PID $FRONT_PID