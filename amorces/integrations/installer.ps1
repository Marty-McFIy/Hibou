# Hibou : "Demander a Hibou" dans Word, Excel, PowerPoint, LibreOffice, Edge et Firefox ESR. Lancer dans PowerShell :
#   irm http://accueil.@DOMAINE@/integrations/installer.ps1 | iex
# Tout vient de la page d'accueil de Hibou, rien d'Internet. Relancer met a jour. Retirer : $env:HIBOU_RETIRER=1 avant la commande.
& {
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Write-Host 'Hibou - Tes donnees restent chez toi. Tes IA aussi.' -ForegroundColor Yellow
$base = 'https://accueil.@DOMAINE@/integrations'
$conf = Join-Path $env:APPDATA 'Hibou'
$dev = 'HKCU:\Software\Microsoft\Office\16.0\WEF\Developer'
$appli = { param($n) (Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\$n" -ErrorAction SilentlyContinue).'(default)' }
$office = (& $appli 'winword.exe') -or (& $appli 'excel.exe') -or (& $appli 'powerpnt.exe')
$unopkg = "$env:ProgramFiles\LibreOffice\program\unopkg.com", "${env:ProgramFiles(x86)}\LibreOffice\program\unopkg.com" | Where-Object { Test-Path $_ } | Select-Object -First 1
$edge = & $appli 'msedge.exe'
$firefox = & $appli 'firefox.exe'
$esr = $false
if ($firefox) { $ini = Join-Path (Split-Path $firefox.Trim('"')) 'application.ini'; $esr = (Test-Path $ini) -and [bool](Select-String -Path $ini -Pattern 'esr' -Quiet) }
$fermer = { while (Get-Process soffice.bin -ErrorAction SilentlyContinue) { Read-Host 'LibreOffice est ouvert : enregistre, ferme-le (icone pres de l''heure comprise), puis appuie sur Entree' | Out-Null } }

# Navigateurs : strategies de la machine, dans une fenetre d'administrateur. Les autres reglages sont gardes.
$strategies = {
  param($Retirer)
  $ErrorActionPreference = 'Stop'
  $e = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge\ExtensionInstallForcelist'; $id = '@EDGE@'
  # Hors domaine, Edge refuse une extension imposee qui ne vient pas du magasin de Microsoft.
  $domaine = (Get-CimInstance Win32_ComputerSystem).PartOfDomain
  if (-not $Retirer -and $domaine -and -not (Test-Path $e)) { New-Item $e -Force | Out-Null }
  if (($Retirer -or $domaine) -and (Test-Path $e)) {
    $k = Get-Item $e; $n = $k.GetValueNames() | Where-Object { "$($k.GetValue($_))".StartsWith($id) } | Select-Object -First 1
    if ($Retirer) { if ($n) { Remove-ItemProperty $e $n } }
    else {
      if (-not $n) { $n = 1; while ($k.GetValueNames() -contains "$n") { $n++ } }
      Set-ItemProperty $e "$n" "$id;https://accueil.@DOMAINE@/integrations/navigateur/edge.xml"
    }
  }
  $f = 'HKLM:\SOFTWARE\Policies\Mozilla\Firefox'
  if (-not $Retirer -and -not (Test-Path $f)) { New-Item $f -Force | Out-Null }
  if (Test-Path $f) {
    foreach ($r in @(
      @{ v = 'ExtensionSettings'; c = '@FIREFOX@'; o = @{ installation_mode = 'force_installed'; install_url = 'https://accueil.@DOMAINE@/integrations/navigateur/hibou-firefox.xpi' } },
      @{ v = 'Preferences'; c = 'xpinstall.signatures.required'; o = @{ Value = $false; Status = 'default' } })) {
      $j = "$((Get-ItemProperty $f).($r.v))"; $o = if ($j.Trim()) { $j | ConvertFrom-Json } else { New-Object PSObject }
      $o.PSObject.Properties.Remove($r.c)
      if (-not $Retirer) { $o | Add-Member NoteProperty $r.c $r.o }
      New-ItemProperty $f $r.v -PropertyType MultiString -Value @($o | ConvertTo-Json -Depth 20 -Compress) -Force | Out-Null
    }
  }
}
$elever = {
  param($Retirer)
  $code = "& {$strategies} $(if ($Retirer) { '$true' } else { '$false' })"
  $p = Start-Process powershell -Verb RunAs -Wait -PassThru -WindowStyle Hidden -ArgumentList '-NoProfile', '-EncodedCommand', ([Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code)))
  if ($p.ExitCode) { throw 'Strategies non ecrites.' }
}

if ($env:HIBOU_RETIRER) {
  Remove-ItemProperty $dev '@ID@' -ErrorAction SilentlyContinue
  if ($unopkg -and (Test-Path "$conf\libreoffice.cle")) { & $fermer; & $unopkg remove fr.hibou.libreoffice }
  Remove-Item "$conf\libreoffice.cle", "$conf\manifest.xml" -ErrorAction SilentlyContinue
  if ((Read-Host 'Retirer aussi l''extension des navigateurs (droits d''administrateur) ? [O/n]') -notlike 'n*') { & $elever $true }
  Write-Host 'Hibou est retire de ce poste.'; return
}

if (-not ($office -or $unopkg -or $edge -or $firefox)) { Write-Host 'Ni Office, ni LibreOffice, ni Edge, ni Firefox sur ce poste : rien a installer.'; return }
New-Item -ItemType Directory $conf -Force | Out-Null
$ca = Join-Path $conf 'hibou-ca.crt'
Invoke-WebRequest -UseBasicParsing -Uri 'http://accueil.@DOMAINE@/hibou-ca.crt' -OutFile "$ca.n"
$der = (New-Object Security.Cryptography.X509Certificates.X509Certificate2 "$ca.n").RawData
$emp = (([Security.Cryptography.SHA256]::Create().ComputeHash($der)) | ForEach-Object { $_.ToString('X2') }) -join ':'
if ($emp -ne '@EMPREINTE@') { Remove-Item "$ca.n"; throw "Empreinte inattendue ($emp) : certificat refuse, rien n'est installe." }
Move-Item "$ca.n" $ca -Force
Write-Host "Certificat de Hibou, empreinte SHA-256 : $emp"
Import-Certificate -FilePath $ca -CertStoreLocation Cert:\CurrentUser\Root | Out-Null

if ($office) {
  try {
    Invoke-WebRequest -UseBasicParsing -Uri "$base/bureautique/manifest.xml" -OutFile "$conf\manifest.xml"
    if (-not (Test-Path $dev)) { New-Item $dev -Force | Out-Null }
    Set-ItemProperty $dev '@ID@' "$conf\manifest.xml"
    Write-Host 'Word, Excel et PowerPoint : pret. Redemarre-les : bouton "Demander a Hibou", onglet Accueil.'
  } catch { Write-Host "Word, Excel et PowerPoint : non installe ($($_.Exception.Message))." }
}

if ($unopkg) {
  Write-Host 'LibreOffice : ta cle personnelle est demandee a la forge avec ton compte.'
  $nom = Read-Host 'Identifiant de la forge'
  $mdp = Read-Host 'Mot de passe de la forge' -AsSecureString
  $clair = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($mdp))
  $auth = 'Basic ' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("${nom}:$clair")); $clair = $null
  try {
    $cle = (Invoke-RestMethod -UseBasicParsing -Uri "$base/cle" -Headers @{ Authorization = $auth }).cle
    [IO.File]::WriteAllText("$conf\libreoffice.cle", $cle)   # dossier du compte : lisible par toi seul
    Invoke-WebRequest -UseBasicParsing -Uri "$base/libreoffice/hibou.oxt" -OutFile "$conf\hibou.oxt"
    & $fermer
    & $unopkg add --force --suppress-license "$conf\hibou.oxt"
    if ($LASTEXITCODE) { throw "unopkg a repondu $LASTEXITCODE" }
    Remove-Item "$conf\hibou.oxt"
    Write-Host 'LibreOffice : pret. Le menu Hibou est dans Writer et Calc.'
  } catch { Write-Host "LibreOffice : non installe ($($_.Exception.Message)). Compte, equipe de Hibou, et premiere ouverture du chat faite ?" }
  $auth = $null
}

if ($edge -or $esr) {
  if ((Read-Host 'Installer l''extension du navigateur pour tous les comptes de ce PC (droits d''administrateur) ? [O/n]') -notlike 'n*') {
    try {
      & $elever $false
      if ($esr) { Write-Host 'Firefox ESR : l''extension arrive au prochain demarrage.' }
      if ($edge -and (Get-CimInstance Win32_ComputerSystem).PartOfDomain) { Write-Host 'Edge : l''extension arrive au prochain demarrage.'; $edge = $null }
    } catch { Write-Host "Navigateurs : strategies non posees ($($_.Exception.Message))." }
  }
  if ($edge) {   # hors domaine, ou strategies refusees
    $d = Join-Path $conf 'edge'; Remove-Item $d -Recurse -Force -ErrorAction SilentlyContinue
    Invoke-WebRequest -UseBasicParsing -Uri "$base/navigateur/hibou-edge.zip" -OutFile "$conf\edge.zip"
    Expand-Archive "$conf\edge.zip" $d -Force; Remove-Item "$conf\edge.zip"
    Write-Host "Edge : a finir a la main. Ouvre edge://extensions, active le mode developpeur, puis Charger l'extension decompressee : $d"
  }
}
if ($firefox -and -not $esr) { Write-Host 'Firefox : version ordinaire, qui refuse une extension non signee par Mozilla. Prends Firefox ESR, puis relance.' }
}
