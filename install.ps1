# Installation de Vinted Sniper sous Windows.
# Lancer depuis le dossier du projet :  powershell -ExecutionPolicy Bypass -File .\install.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Fail($msg) { Write-Host "`nERREUR : $msg" -ForegroundColor Red; Read-Host "Appuie sur Entree pour fermer"; exit 1 }
function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Need($cmd, $url) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { Fail "$cmd introuvable. Installe-le depuis $url, ferme et rouvre VS Code, puis relance ce script." }
}

Step "Verification des outils"
Need "python" "https://www.python.org/downloads/ (coche 'Add python.exe to PATH')"
& python --version
if ($LASTEXITCODE -ne 0) { Fail "Python ne fonctionne pas. Installe-le depuis https://www.python.org/downloads/ (coche 'Add python.exe to PATH')." }

Step "Environnement Python (.venv)"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Fail "Creation de l'environnement Python impossible." }
}
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

Step "Installation des dependances Python (1 a 3 minutes)"
& $py -m pip install --upgrade pip --quiet
& $py -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { Fail "Installation des dependances Python echouee (voir le message ci-dessus)." }

Step "Dashboard"
if (Test-Path "frontend\dist\index.html") {
    Write-Host "Dashboard deja construit (fourni dans le depot) : Node.js n'est pas necessaire."
} elseif (Get-Command npm -ErrorAction SilentlyContinue) {
    Push-Location frontend
    & npm install
    if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "npm install a echoue." }
    & npm run build
    if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "npm run build a echoue." }
    Pop-Location
} else {
    Fail "Dashboard absent et Node.js introuvable. Fais 'git pull' puis relance ce script."
}

Step "Configuration (.env)"
function New-Secret([int]$bytes) {
    $b = New-Object byte[] $bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    return ([Convert]::ToBase64String($b) -replace '[+/=]', '')
}
function Ask($label, [switch]$secret) {
    if ($secret) {
        $s = Read-Host $label -AsSecureString
        return [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
    }
    return (Read-Host $label)
}

if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
$envText = [IO.File]::ReadAllText((Join-Path $PSScriptRoot ".env"))
function Get-Val($key) { if ($envText -match "(?m)^$key=(.*)$") { return $Matches[1].Trim() } return "" }
function Set-Val($key, $value) {
    if ($envText -match "(?m)^$key=") { $script:envText = [regex]::Replace($envText, "(?m)^$key=.*$", "$key=$value") }
    else { $script:envText += "`n$key=$value" }
}

if (-not (Get-Val "SECRET_KEY")) { Set-Val "SECRET_KEY" (New-Secret 48) }
if (-not (Get-Val "INGEST_API_KEY")) { Set-Val "INGEST_API_KEY" (New-Secret 32) }

if (-not (Get-Val "DASHBOARD_PASSWORD")) {
    do {
        $pw = Ask "Choisis le mot de passe du dashboard (8 caracteres minimum)"
    } while ($pw.Length -lt 8)
    Set-Val "DASHBOARD_PASSWORD" $pw
}

Write-Host "`nDiscord (appuie sur Entree pour passer une valeur : tu pourras la mettre plus tard dans le fichier .env)" -ForegroundColor Yellow
if (-not (Get-Val "DISCORD_BOT_TOKEN")) { $v = Ask "Token du bot Discord (rien ne s'affiche quand tu colles, c'est normal)" -secret; if ($v) { Set-Val "DISCORD_BOT_TOKEN" $v.Trim() } }
foreach ($k in @(@("DISCORD_USER_ID", "Ton ID utilisateur Discord"), @("DISCORD_GUILD_ID", "ID de ton serveur Discord"), @("DISCORD_CHANNEL_ID", "ID du salon des alertes"))) {
    if (-not (Get-Val $k[0])) {
        $v = Ask $k[1]
        if ($v) {
            if ($v.Trim() -notmatch '^\d{15,22}$') { Write-Host "  Valeur ignoree : un ID Discord est un nombre de 17 a 20 chiffres." -ForegroundColor Red }
            else { Set-Val $k[0] $v.Trim() }
        }
    }
}
[IO.File]::WriteAllText((Join-Path $PSScriptRoot ".env"), $envText, (New-Object System.Text.UTF8Encoding $false))

Step "Verification"
& $py -c "import backend.main; print('Installation OK')"
if ($LASTEXITCODE -ne 0) { Fail "Le backend ne se charge pas (voir le message ci-dessus)." }

Write-Host "`nTermine ! Pour lancer le bot :" -ForegroundColor Green
Write-Host "    powershell -ExecutionPolicy Bypass -File .\start.ps1" -ForegroundColor Green
Write-Host "Puis ouvre http://127.0.0.1:8000 et connecte-toi avec ton mot de passe." -ForegroundColor Green
