#!/bin/bash

echo "Zaustavljanje SCADA sistema..."

# Ubij backend (FastAPI/uvicorn)
echo "Zaustavljam backend..."
pkill -f "uvicorn app.main:app" 2>/dev/null
pkill -f "python.*main.py" 2>/dev/null

# Ubij frontend (React)
echo "Zaustavljam frontend..."
pkill -f "react-scripts start" 2>/dev/null
pkill -f "node.*react-scripts" 2>/dev/null

# Ubij procese na portovima 3000 i 8000
lsof -ti:3000 | xargs kill -9 2>/dev/null
lsof -ti:8000 | xargs kill -9 2>/dev/null

echo "Svi servisi su zaustavljeni."
