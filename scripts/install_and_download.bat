@echo off
echo ===================================================
echo   NeuroBrain Environment Setup and Model Preloader
echo ===================================================

echo.
echo [1/3] Installing Python packages into virtual environment...
call venv\Scripts\pip install transformers accelerate sentencepiece timm paddleocr paddlepaddle-gpu numpy==1.26.4 protobuf==3.20.2

echo.
echo [2/3] Pre-downloading AI models (Florence-2-base and PaddleOCR)...
call venv\Scripts\python scripts/download_models.py

echo.
echo [3/3] Setup complete! Playing notification sound...
powershell -Command "[console]::beep(800,200); [console]::beep(1000,300)"

echo.
echo ===================================================
echo   NeuroBrain Setup Complete! 
echo   All models are cached locally. No runtime downloads will occur.
echo ===================================================
pause
