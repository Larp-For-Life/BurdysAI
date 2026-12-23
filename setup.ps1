# Sets up BURDYS in this folder. Run it again after moving the folder.
Set-Location $PSScriptRoot
function Exit-Setup($why) {
    Write-Host "`n$why" -ForegroundColor Red
    Read-Host "Press Enter to close"
    exit 1
}
$ollama = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
if (-not (Test-Path $ollama)) { Exit-Setup "Install Ollama from https://ollama.com first, then run this again." }
py -3.11 -m venv --clear .venv
if ($LASTEXITCODE) { Exit-Setup "Python 3.11 is needed. Install it from https://www.python.org/downloads/ and run this again." }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE) { Exit-Setup "The Python packages could not be installed. Is there an internet connection?" }
.\.venv\Scripts\python.exe get_models.py
if ($LASTEXITCODE) { Exit-Setup "The speech models could not be downloaded. Run this again to continue." }
$model = (Get-Content config.json -Raw -Encoding UTF8 | ConvertFrom-Json).model
Write-Host "Downloading the AI model $model. This can take a while."
& $ollama pull $model
if ($LASTEXITCODE) { Exit-Setup "The AI model could not be downloaded. Is Ollama running? Run this again to continue." }
Write-Host "`nDone. Double-click start.bat to run BURDYS." -ForegroundColor Green
Read-Host "Press Enter to close"
