# Wilson - veilleur du relais Claude du PC de la maison (relais 13, 01/12/26).
# Lance toutes les 5 min par la tache planifiee "Wilson veilleur du relais" (creee par installer.ps1), fenetre cachee.
# Le 27/11 et le 29/11/26, le relais s'est arrete pour se relancer mais n'a ete relance qu'au reveil ou au redemarrage
# du PC (plus d'une journee sans relais). Le veilleur relance le relais :
#   - s'il n'y a plus aucun relais (node relais.mjs) ;
#   - ou si le relais n'a pas reecrit vivant.txt depuis 10 min (bloque).
# Avant d'agir il attend 90 s et regarde de nouveau (sortie de veille, relance deja en cours par boucle.cmd).
# Fichier en ASCII seulement : le relais le met a jour sans BOM et Windows PowerShell 5.1 lirait mal les accents.
param([int]$MuetMin = 10, [int]$AttenteS = 90, [switch]$Essai)

$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$vivant = Join-Path $dir 'vivant.txt'

function Noter($m) {
  $l = '{0} veilleur : {1}' -f (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.fffZ'), $m
  try { [IO.File]::AppendAllText((Join-Path $dir 'relais.log'), $l + "`r`n", (New-Object Text.UTF8Encoding $false)) } catch {}
}
function Relais {
  @(Get-CimInstance Win32_Process -Filter "Name='node.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match 'relais\.mjs' -and $_.CommandLine -notmatch '--essai' })
}
function Boucles {
  $b = [regex]::Escape((Join-Path $dir 'boucle.cmd'))
  @(Get-CimInstance Win32_Process -Filter "Name='cmd.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -match $b })
}
# Ce qui ne va pas, ou $null si tout va bien.
function Probleme {
  $p = Relais
  if ($p.Count -eq 0) { return 'aucun relais lance' }
  if (Test-Path $vivant) {
    $ecrit = (Get-Item $vivant).LastWriteTime
    $depart = ($p | ForEach-Object { $_.CreationDate } | Sort-Object | Select-Object -Last 1)
    # vivant.txt plus ancien que le relais : ce relais ne l'ecrit pas (version d'avant le relais 13), on ne juge pas.
    if ($depart -and $ecrit -gt $depart) {
      $min = ((Get-Date) - $ecrit).TotalMinutes
      if ($min -gt $MuetMin) { return ('relais muet depuis {0} min' -f [int]$min) }
    }
  }
  return $null
}

$pb = Probleme
if ($Essai) { if ($pb) { "probleme : $pb" } else { 'relais en bonne sante' }; exit 0 }
if (-not $pb) { exit 0 }
Start-Sleep -Seconds $AttenteS
$pb = Probleme
if (-not $pb) { exit 0 }

Noter "$pb : je relance le relais"
foreach ($p in Relais) { & taskkill.exe /pid $p.ProcessId /T /F 2>&1 | Out-Null }
foreach ($b in Boucles) { Stop-Process -Id $b.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2
Start-Process wscript.exe -ArgumentList ('"{0}"' -f (Join-Path $dir 'demarrer.vbs'))
