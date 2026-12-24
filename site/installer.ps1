# Hibou : version d'essai sur un PC Windows avec une carte NVIDIA. Tout est en ligne, dans une machine Linux a part (WSL).
#   Installer    : irm https://marty-mcfiy.github.io/Hibou/installer.ps1 | iex
#   Desinstaller : irm https://marty-mcfiy.github.io/Hibou/desinstaller.ps1 | iex
# Sans accents : PowerShell 5.1 lit mal l'UTF-8 recu par irm. Tout est dans un bloc : un telechargement coupe n'execute rien.
# Droits d'administrateur demandes seulement pour WSL, le fichier hosts et le certificat ; le reste appartient a la personne.
& {
param([string]$Action)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'   # la barre de PowerShell 5.1 divise le debit par dix
$env:WSL_UTF8 = '1'
if (-not $Action) { $Action = $env:HIBOU_ACTION }
$env:HIBOU_ACTION = $null
if (-not $Action) { $Action = 'installer' }

$Site = 'https://marty-mcfiy.github.io/Hibou'
$Nom = 'Hibou'                                     # nom de la distribution WSL, a elle seule
$Dossier = Join-Path $env:LOCALAPPDATA 'Hibou'     # disque de la distribution, ce script, notes d'installation
$Script = Join-Path $Dossier 'hibou.ps1'
$Menu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Hibou'
$Fiche = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Hibou'
$Domaine = 'hibou.lan'
$RunOnce = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce'

# Couleurs de la charte (charte/tokens.json, Nuit), rien si la sortie est redirigee
$e = [char]27; $ambre = "$e[38;2;242;181;68m"; $succes = "$e[38;2;92;200;184m"; $danger = "$e[38;2;240;135;107m"; $pierre = "$e[38;2;138;147;166m"; $fin = "$e[0m"
if ([Console]::IsOutputRedirected -or $env:NO_COLOR) { $ambre = $succes = $danger = $pierre = $fin = '' }
function Etape($t) { Write-Host ''; Write-Host "${ambre}>$fin $t" }
function Fait($t) { Write-Host "  ${succes}Fait$fin  $t" }
function Note($t) { Write-Host "  $pierre$t$fin" }
function Arreter($t, $suite) { Write-Host ''; Write-Host "  ${danger}Erreur$fin  $t"; if ($suite) { Note $suite }; if ($Action -ne 'installer') { Start-Sleep 10 }; throw [OperationCanceledException]'hibou' }

# Bloc a nous dans hosts, pose ou retire ; le reste garde ses octets (Latin-1 lit et ecrit tout sans perte).
function Bloc-Hosts([string]$texte, [string[]]$noms) {
  $t = [regex]::Replace($texte, '(?ms)^# >>> Hibou >>>.*?^# <<< Hibou <<<[ \t]*(\r?\n|\z)', '')
  if (-not $noms) { return $t }
  if ($t -and -not $t.EndsWith("`n")) { $t += "`r`n" }
  return $t + "# >>> Hibou >>>`r`n" + (($noms | ForEach-Object { "127.0.0.1 $_`r`n" }) -join '') + "# <<< Hibou <<<`r`n"
}
# SHA256SUMS d'Ubuntu : empreinte et nom de l'image WSL la plus recente.
function Derniere-Image([string]$sommes) {
  $l = @($sommes -split "`n" | Where-Object { $_ -match '^[0-9a-f]{64} [ *]ubuntu-[0-9.]+-wsl-amd64\.wsl\s*$' } | Sort-Object { [version]([regex]::Match($_, 'ubuntu-([0-9.]+)-').Groups[1].Value) })
  if (-not $l) { Arreter 'Image Ubuntu introuvable.' 'Reessaie plus tard ; si ca recommence, signale-le.' }
  return $l[-1].Trim() -split ' [ *]', 2
}
# Execute un bloc en administrateur (une fenetre d'accord de Windows). Le bloc voyage dans la commande : aucun fichier a modifier entre-temps.
function En-Admin([string]$code) {
  $b = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes("`$ErrorActionPreference='Stop'; try { $code; exit 0 } catch { Write-Host `$_ -ForegroundColor Red; Start-Sleep 8; exit 1 }"))
  try { $p = Start-Process powershell.exe -Verb RunAs -Wait -PassThru -ArgumentList "-NoProfile -EncodedCommand $b" } catch { return $false }
  return ($p.ExitCode -eq 0)
}
# PowerShell 5.1 : rediriger les erreurs d'un programme avec Stop leve une exception ; ici, seul le code de retour compte.
function Wsl-Muet { $ErrorActionPreference = 'Continue'; & wsl.exe @args 2>$null }
function Distributions { $l = Wsl-Muet --list --quiet; if ($LASTEXITCODE -ne 0) { return @() }; return @($l | ForEach-Object { "$_".Trim() } | Where-Object { $_ }) }
function Linux { & wsl.exe -d $Nom -u root --cd / --exec @args }
function Hosts-Et-Certificat([string[]]$noms, [string]$certificat, [string]$empreinte) {
  # La fonction voyage avec la commande : un fichier hosts de plusieurs Mo (listes de blocage) ne tiendrait pas dedans.
  $liste = ($noms | ForEach-Object { "'$_'" }) -join ','
  $code = "function Bloc-Hosts {${function:Bloc-Hosts}}; `$h = Join-Path `$env:SystemRoot 'System32\drivers\etc\hosts'; `$l1 = [Text.Encoding]::GetEncoding(28591); " +
    "[IO.File]::WriteAllText(`$h, (Bloc-Hosts ([IO.File]::ReadAllText(`$h, `$l1)) @($liste)), `$l1)"
  if ($certificat) { $code += "; `$c = New-Object Security.Cryptography.X509Certificates.X509Certificate2 (,[Convert]::FromBase64String('$certificat')); `$s = New-Object Security.Cryptography.X509Certificates.X509Store 'Root','LocalMachine'; `$s.Open('ReadWrite'); `$s.Add(`$c); `$s.Close()" }
  if ($empreinte) { $code += "; Remove-Item 'Cert:\LocalMachine\Root\$empreinte' -ErrorAction SilentlyContinue" }
  return (En-Admin $code)
}

function Controler {
  Etape 'Controle du PC'
  $os = [Environment]::OSVersion.Version
  if (-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { Arreter 'Hibou demande un processeur Intel ou AMD 64 bits.' }
  if ($os.Build -lt 19045) { Arreter "Windows trop ancien (version $($os.Build))." 'Il faut Windows 11, ou Windows 10 22H2.' }
  $smi = Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue
  if (-not $smi) { Arreter 'Aucune carte NVIDIA utilisable.' 'Installe le pilote : https://www.nvidia.com/fr-fr/drivers/ puis relance.' }
  $l = @(& nvidia-smi.exe --query-gpu=name,memory.total,memory.free --format=csv,noheader,nounits)
  $carte = @(); if ($LASTEXITCODE -eq 0 -and $l) { $carte = ($l | Sort-Object { [int](($_ -split ', ')[2]) } -Descending | Select-Object -First 1) -split ', ' }
  if ($carte.Count -lt 3) { Arreter 'La carte NVIDIA ne repond pas.' 'Mets le pilote a jour, redemarre, puis relance.' }
  if ([int]$carte[2] -lt 3500) { Arreter "$($carte[0]) : $($carte[2]) Mio libres, il en faut 3500." 'Ferme les jeux et les logiciels qui utilisent la carte, puis relance.' }
  $pc = Get-CimInstance Win32_ComputerSystem
  $ram = [math]::Round($pc.TotalPhysicalMemory / 1GB)
  if ($ram -lt 15) { Arreter "$ram Go de memoire : il en faut 16." }
  if (-not $pc.HypervisorPresent -and -not (Get-CimInstance Win32_Processor | Select-Object -First 1).VirtualizationFirmwareEnabled) {
    Arreter 'La virtualisation est coupee dans le BIOS.' 'Active-la (Intel VT-x, ou AMD SVM) : https://support.microsoft.com/windows c5578302-6e43-4b4b-a449-8ced115f58e1' }
  $libre = [math]::Floor((Get-PSDrive ($Dossier.Substring(0, 1))).Free / 1GB)
  if ($libre -lt 60) { Arreter "Il reste $libre Go sur le disque : il en faut 60." }
  $pris = @(Get-NetTCPConnection -State Listen -LocalPort 80, 443 -ErrorAction SilentlyContinue)
  if ($pris) { Arreter "Le port $($pris[0].LocalPort) est deja pris par $((Get-Process -Id $pris[0].OwningProcess).ProcessName)." 'Arrete ce logiciel (souvent IIS, Apache ou un autre serveur web), puis relance.' }
  Fait "$($carte[0]), $([math]::Round([int]$carte[2] / 1024)) Go libres sur $([math]::Round([int]$carte[1] / 1024)) ; $ram Go de memoire ; $libre Go de disque libres."
}

function Preparer-Wsl {
  Wsl-Muet --version | Out-Null
  if ($LASTEXITCODE -eq 0) { return }
  Etape 'WSL, la partie Linux de Windows'
  Note 'Windows va demander ton accord. Un redemarrage suivra ; l''installation reprendra toute seule.'
  New-Item -ItemType Directory -Force $Dossier | Out-Null
  $marque = Join-Path $Dossier 'wsl-ajoute'
  $avant = (Get-CimInstance Win32_OptionalFeature -Filter "Name='VirtualMachinePlatform'").InstallState   # 1 : deja active, a laisser
  if (-not (En-Admin 'wsl.exe --install --no-distribution; if ($LASTEXITCODE -ne 0) { throw "wsl --install : code $LASTEXITCODE" }')) {
    Arreter 'WSL n''a pas pu etre installe.' 'Dans un PowerShell administrateur : wsl --install --no-distribution, redemarre, puis relance.' }
  Set-Content $marque "$avant"
  if (-not (Test-Path $RunOnce)) { New-Item $RunOnce | Out-Null }   # jamais -Force : il viderait la cle
  Set-ItemProperty $RunOnce 'Hibou' "powershell.exe -NoProfile -ExecutionPolicy Bypass -NoExit -Command `"irm $Site/installer.ps1 | iex`""
  Fait 'WSL est installe.'
  if ((Read-Host '  Redemarrer maintenant ? (o/n) [o]') -notmatch '^[nN]') { Restart-Computer } else { Note 'Redemarre quand tu veux : l''installation reprendra a l''ouverture de ta session.' }
  throw [OperationCanceledException]'redemarrage'
}

function Preparer-Linux {
  if ((Distributions) -contains $Nom) { return }
  Etape 'Ubuntu, dans une machine a part'
  New-Item -ItemType Directory -Force $Dossier | Out-Null
  $u = 'https://releases.ubuntu.com/26.04'
  $empreinte, $fichier = Derniere-Image ((New-Object Net.WebClient).DownloadString("$u/SHA256SUMS"))
  $f = Join-Path $Dossier $fichier
  Invoke-WebRequest -UseBasicParsing "$u/$fichier" -OutFile $f
  if ((Get-FileHash $f -Algorithm SHA256).Hash -ne $empreinte) { Remove-Item $f; Arreter 'Ubuntu telecharge mais abime : rien n''est installe.' 'Relance la commande.' }
  & wsl.exe --import $Nom (Join-Path $Dossier 'disque') $f --version 2 | Out-Null
  $code = $LASTEXITCODE; Remove-Item $f
  if ($code -ne 0) { Arreter "WSL refuse de creer la machine Linux (code $code)." 'Redemarre le PC, puis relance. Si ca recommence : wsl --update' }
  # Coupee de Windows : pas d'acces aux disques du PC, pas de lancement de programmes Windows depuis Linux.
  Linux sh -c 'printf ''[boot]\nsystemd=true\n[automount]\nenabled=false\n[interop]\nenabled=false\nappendWindowsPath=false\n[network]\nhostname=hibou\ngenerateHosts=false\n'' > /etc/wsl.conf'
  & wsl.exe --terminate $Nom | Out-Null
  Fait "$fichier, empreinte verifiee."
}

function Installer {
  Write-Host "${pierre}Hibou - Tes donnees restent chez toi. Tes IA aussi.$fin"
  $deja = (Distributions) -contains $Nom
  if (-not $deja) { Controler }
  if (-not $deja -and -not (Test-Path (Join-Path $Dossier 'wsl-ajoute'))) {   # apres le redemarrage : deja accepte
    Note 'Hibou va ajouter : une machine Linux a part (WSL), des adresses en .hibou.lan dans le fichier hosts, un certificat et un dossier au menu Demarrer.'
    Note 'Compte 20 a 40 Go a telecharger. La desinstallation retire tout, en une commande.'
    if ((Read-Host '  On y va ? (o/n) [o]') -match '^[nN]') { Note 'Rien n''a ete modifie.'; return }
  }
  Preparer-Wsl
  Preparer-Linux
  Veiller
  # Archive de Hibou : empreinte et signatures verifiees par installer.sh avant toute execution. Relance : met a jour ou reprend.
  Linux env HIBOU_SEUL_DEMO=1 bash -c "systemctl is-system-running --wait >/dev/null; set -o pipefail; curl -fsSL $Site/installer.sh | bash"
  if ($LASTEXITCODE -ne 0) { Arreter 'L''installation s''est arretee.' 'Le message ci-dessus dit pourquoi. Relance la meme commande : elle reprend ou elle en etait.' }
  Etape 'Adresses et certificat'
  Note 'Windows va demander ton accord.'
  $pem = (Linux cat /srv/hibou/hibou-ca.crt) -join "`n"
  $b64 = ($pem -replace '-----[^-]+-----', '') -replace '\s', ''
  $c = New-Object Security.Cryptography.X509Certificates.X509Certificate2 (, [Convert]::FromBase64String($b64))
  Set-Content (Join-Path $Dossier 'certificat') $c.Thumbprint
  $noms = @("$(Linux grep "^127.*hibou-forge" /etc/hosts)" -split '\s+' | Where-Object { $_ -match '^[a-z.-]+\.lan$' })
  if (-not (Hosts-Et-Certificat $noms $b64 '')) { Arreter 'Adresses et certificat non poses.' 'Relance la commande et accepte la fenetre de Windows.' }
  # Raccourcis, et entree dans les applications installees
  Invoke-WebRequest -UseBasicParsing "$Site/installer.ps1" -OutFile $Script
  New-Item -ItemType Directory -Force $Menu | Out-Null
  $icone = Join-Path $Dossier 'hibou.ico'
  try { Invoke-WebRequest -UseBasicParsing "$Site/hibou.ico" -OutFile $icone } catch { $icone = '' }
  $w = New-Object -ComObject WScript.Shell
  foreach ($r in @(@('Hibou', 'demarrer', 'Normal'), @("Arr$([char]0xEA)ter Hibou", 'arreter', 'Hidden'), @("D$([char]0xE9)sinstaller Hibou", 'desinstaller', 'Normal'))) {
    $l = $w.CreateShortcut((Join-Path $Menu "$($r[0]).lnk")); $l.TargetPath = 'powershell.exe'
    $l.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle $($r[2]) -Command `"`$env:HIBOU_ACTION='$($r[1])'; iex (Get-Content -Raw '$($Script -replace "'", "''")')`""
    if ($icone) { $l.IconLocation = $icone }; $l.Save()
  }
  New-Item -Force $Fiche | Out-Null
  Set-ItemProperty $Fiche 'DisplayName' 'Hibou (version d''essai)'; Set-ItemProperty $Fiche 'Publisher' 'Hibou'
  Set-ItemProperty $Fiche 'UninstallString' "powershell.exe -NoProfile -ExecutionPolicy Bypass -Command `"irm $Site/desinstaller.ps1 | iex`""
  if ($icone) { Set-ItemProperty $Fiche 'DisplayIcon' $icone }
  Write-Host ''; Fait "Hibou est pret : https://$Domaine"
  Note 'Menu Demarrer > Hibou l''ouvre, Arreter Hibou rend la carte graphique et la memoire.'
  Demarrer
}

# WSL arrete une distribution sans programme Windows attache, services compris : un sleep cache la garde ouverte.
function Veiller {
  if (-not (Get-CimInstance Win32_Process -Filter "Name='wsl.exe'" | Where-Object { $_.CommandLine -like "*-d $Nom *sleep infinity*" })) {
    Start-Process wsl.exe -WindowStyle Hidden -ArgumentList "-d $Nom -u root --cd / --exec sleep infinity" }
}
function Demarrer {
  if ((Distributions) -notcontains $Nom) { Arreter 'Hibou n''est pas installe.' "irm $Site/installer.ps1 | iex" }
  Etape 'Hibou demarre (une a deux minutes), ton navigateur s''ouvrira'
  Veiller
  for ($i = 0; $i -lt 60; $i++) {
    try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 "https://chat.$Domaine/" | Out-Null; break } catch { Start-Sleep 5 }
  }
  Start-Process "https://$Domaine"
}
function Arreter-Hibou {
  if ((Distributions) -notcontains $Nom) { return }
  Linux systemctl stop docker.socket docker.service   # bases fermees proprement avant l'arret
  & wsl.exe --terminate $Nom | Out-Null
  Fait 'Hibou est arrete : la carte graphique et la memoire sont libres.'
}

function Desinstaller {
  Write-Host 'Hibou va etre retire de ce PC, avec tes conversations, tes documents et les modeles.'
  if ((Read-Host '  Tout effacer ? (o/n) [n]') -notmatch '^[oO]') { Note 'Rien n''a ete modifie.'; return }
  if ((Distributions) -contains $Nom) {
    & wsl.exe --terminate $Nom | Out-Null
    & wsl.exe --unregister $Nom | Out-Null
    if ($LASTEXITCODE -ne 0) { Arreter 'WSL refuse d''effacer la machine Linux.' 'Redemarre le PC, puis relance.' }
    Fait 'Machine Linux, donnees et modeles effaces.'
  }
  $f = Join-Path $Dossier 'certificat'; $empreinte = ''
  if (Test-Path $f) { $empreinte = "$(Get-Content $f)".Trim(); if ($empreinte -notmatch '^[0-9A-F]{40}$') { $empreinte = '' } }
  Note 'Windows va demander ton accord pour les adresses et le certificat.'
  if (-not (Hosts-Et-Certificat @() '' $empreinte)) { Arreter 'Adresses et certificat encore la.' 'Relance la commande et accepte la fenetre de Windows.' }
  Fait 'Adresses et certificat retires.'
  # WSL ajoute par Hibou et sans autre distribution : retire aussi. Deja la avant, ou utilise ailleurs : intact.
  $marque = Join-Path $Dossier 'wsl-ajoute'
  if ((Test-Path $marque) -and -not (Distributions)) {
    $code = 'wsl.exe --uninstall; if ($LASTEXITCODE -ne 0) { throw "wsl --uninstall : $LASTEXITCODE" }'
    if ("$(Get-Content $marque)".Trim() -ne '1') { $code += '; dism.exe /online /disable-feature /featurename:VirtualMachinePlatform /norestart /quiet; if ($LASTEXITCODE -notin 0, 3010) { throw "dism : $LASTEXITCODE" }' }
    if (En-Admin $code) { Fait 'WSL retire (effectif au prochain redemarrage).' }
    else { Note 'WSL est reste. Pour le retirer, en administrateur : wsl --uninstall' }
  }
  Remove-ItemProperty $RunOnce 'Hibou' -ErrorAction SilentlyContinue
  foreach ($x in @($Menu, $Fiche, $Dossier)) { if (Test-Path $x) { Remove-Item $x -Recurse -Force } }
  Write-Host ''; Fait 'Hibou est desinstalle. Ton pilote NVIDIA et tes fichiers n''ont pas ete touches.'
}

if ($env:HIBOU_ESSAI_PS) { return }   # autotest : seulement les fonctions
try {
  switch ($Action) {
    'installer' { Installer } 'demarrer' { Demarrer } 'arreter' { Arreter-Hibou } 'desinstaller' { Desinstaller }
    default { Arreter "Action inconnue : $Action." }
  }
} catch [OperationCanceledException] { }
}
