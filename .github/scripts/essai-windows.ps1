# Contrôle de site/installer.ps1 sans Windows : syntaxe, ASCII, puis fonctions pures et bloc envoyé en administrateur.
$source = Join-Path $PSScriptRoot '../../site/installer.ps1'
$err = $null; $ast = [Management.Automation.Language.Parser]::ParseFile((Resolve-Path $source), [ref]$null, [ref]$err)
function Rater($t) { Write-Host "ÉCHEC : $t"; exit 1 }
if ($err) { Rater "ligne $($err[0].Extent.StartLineNumber) : $($err[0].Message)" }
if ([IO.File]::ReadAllText((Resolve-Path $source)) -match '[^\x00-\x7F]') { Rater 'caractère hors ASCII (PowerShell 5.1 le lirait mal)' }
$ast.FindAll({ param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -in 'Bloc-Hosts', 'Derniere-Image', 'Hosts-Et-Certificat' }, $true) | ForEach-Object { Invoke-Expression $_.Extent.Text }

$a = "127.0.0.1 localhost`r`n# NAS`r`n10.0.0.5 nas"
$b = Bloc-Hosts (Bloc-Hosts $a @('hibou.lan', 'chat.hibou.lan')) @('hibou.lan')
if ([regex]::Matches($b, 'Hibou >>>').Count -ne 1 -or $b -notmatch "(?m)^127\.0\.0\.1 hibou\.lan\r$") { Rater "bloc hosts : $b" }
if ((Bloc-Hosts $b @()) -ne "$a`r`n") { Rater 'hosts non rendu' }

$h = 'a' * 64; $i = Derniere-Image "$h *ubuntu-26.04.10-wsl-amd64.wsl`n$('b' * 64) *ubuntu-26.04.9-wsl-amd64.wsl`n$h *ubuntu-26.04.11-desktop-amd64.iso`n"
if ($i[0] -ne $h -or $i[1] -ne 'ubuntu-26.04.10-wsl-amd64.wsl') { Rater "image Ubuntu : $i" }

# Le vrai bloc administrateur, exécuté sur un faux dossier Windows : pose puis retrait, octets accentués compris.
$env:SystemRoot = Join-Path ([IO.Path]::GetTempPath()) "hibou-$PID"; $d = Join-Path $env:SystemRoot 'System32/drivers/etc'
New-Item -ItemType Directory -Force $d | Out-Null
$l1 = [Text.Encoding]::GetEncoding(28591); [IO.File]::WriteAllText("$d/hosts", "# caf$([char]0xE9)`r`n", $l1)
function En-Admin([string]$code) { Invoke-Expression $code; return $true }
Hosts-Et-Certificat @('hibou.lan', 'chat.hibou.lan') '' '' | Out-Null
if ([IO.File]::ReadAllText("$d/hosts", $l1) -notmatch '127\.0\.0\.1 chat\.hibou\.lan') { Rater 'hosts non posé' }
Hosts-Et-Certificat @() '' '' | Out-Null
if ([IO.File]::ReadAllText("$d/hosts", $l1) -ne "# caf$([char]0xE9)`r`n") { Rater 'hosts abîmé' }
Remove-Item $env:SystemRoot -Recurse
Write-Host 'installer.ps1 : syntaxe, ASCII, hosts et image Ubuntu valides'
