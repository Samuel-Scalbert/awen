<#
.SYNOPSIS
    Pousse la veille emploi du pipeline Claude cowork vers le serveur Awen.

.DESCRIPTION
    Le pipeline ecrit chaque matin sur le PC Windows, mais le serveur Debian
    ne voit pas ce disque. Ce script copie ce qu'Awen lit, et rien d'autre,
    via une archive tar transmise en SSH.

    On ne copie deliberement PAS tout le dossier de recherche d'emploi : les
    CV en PDF, notes d'entretien et documents divers n'ont rien a faire sur le
    serveur. Quatre fichiers texte y vont pourtant, parce que les lettres de
    motivation ecrites dans Awen en ont besoin : la fiche profil et la source
    du CV ATS (les faits, sans lesquels Claude inventerait), les
    instructions de la veille (la section 8 donne les regles des lettres) et
    le suivi des candidatures (les lettres qui ont obtenu un entretien
    servent de modeles).

    Le script est concu pour tourner TRES souvent (toutes les 30 minutes).
    Il calcule une empreinte du contenu et ne transfere rien quand rien n'a
    bouge : une execution a vide coute quelques millisecondes et zero reseau.
    C'est ce qui permet de ne plus dependre de l'heure a laquelle le pipeline
    se termine.

.EXAMPLE
    .\scripts\sync-jobs.ps1
    .\scripts\sync-jobs.ps1 -Verbose
    .\scripts\sync-jobs.ps1 -Force        # transfere meme sans changement
#>
[CmdletBinding()]
param(
    [string] $Source     = "$env:USERPROFILE\Claude\Projects\Recherche de CDI",
    [string] $RemoteHost = 'awen',
    [string] $RemoteDir  = '/srv/recherche-cdi',
    [switch] $Force
)

$ErrorActionPreference = 'Stop'

# Ce que lisent app/services/job_watch.py (les deux dossiers),
# app/services/lettres.py (les quatre fichiers), app/services/rattrapage.py
# (le registre, pour retrouver le lien d'une offre ecartee) et, depuis le
# 14/12/2026, le tri de midi : services/collecte_offres.py (les listes de la
# collecte Welcome to the Jungle, et le registre pour les offres deja vues)
# et services/job_matcher.py (les criteres et les complements du profil).
$Wanted = @('Veille quotidienne', 'Lettres de motivation',
            'Offres collectees',
            'Fiche profil - Samuel Scalbert.md',
            'Fiche profil - tests et GitHub.md',
            '_CV ATS (source modifiable).html',
            '_Criteres du matching.md',
            '_Instructions veille PO (tache quotidienne).md',
            'Suivi des candidatures.md',
            'Offres vues.csv')

# L'empreinte du dernier envoi reussi. Hors du depot : c'est un etat local,
# propre a cette machine, pas quelque chose a versionner.
$StateFile = Join-Path $env:LOCALAPPDATA 'awen-sync-jobs.state'

if (-not (Test-Path -LiteralPath $Source)) {
    throw "Dossier source introuvable : $Source"
}

# --- Dans l'autre sens : les offres rattrapees dans Awen --------------------
#
# Quand la veille ecarte une offre a tort, Samuel la rattrape sur la page Jobs
# d'Awen, qui ecrit la liste sur le serveur. La veille ne lit que ce dossier :
# on la rapatrie ici, a chaque passage et avant le test « rien de neuf »,
# puisqu'elle change cote serveur. Un serveur eteint ou un fichier absent ne
# bloquent pas l'envoi qui suit.
$Retour = Join-Path $Source 'Offres rattrapees.md'
$avant = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
try {
    scp -q "${RemoteHost}:awen/data/offres-rattrapees.md" $Retour 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) { Write-Verbose "Offres rattrapees rapatriees : $Retour" }
} catch { }
$ErrorActionPreference = $avant

$present = @($Wanted | Where-Object { Test-Path -LiteralPath (Join-Path $Source $_) })
if ($present.Count -eq 0) {
    throw "Aucun des dossiers attendus dans $Source : $($Wanted -join ', ')"
}
Write-Verbose "A synchroniser : $($present -join ', ')"

# --- Rien de neuf ? On s'arrete avant de toucher au reseau. ----------------
#
# L'empreinte combine nombre de fichiers, taille totale et date de
# modification la plus recente. Un fichier ajoute, modifie ou supprime la
# change forcement ; deux executions d'affilee sans changement ne la changent
# jamais.
$files = foreach ($d in $present) {
    Get-ChildItem -LiteralPath (Join-Path $Source $d) -Recurse -File -ErrorAction SilentlyContinue
}
$count = ($files | Measure-Object).Count
$bytes = ($files | Measure-Object -Property Length -Sum).Sum
$newest = ($files | Measure-Object -Property LastWriteTimeUtc -Maximum).Maximum
$fingerprint = "$count|$bytes|$($newest.Ticks)"
Write-Verbose "Empreinte : $fingerprint"

if (-not $Force -and (Test-Path -LiteralPath $StateFile)) {
    if ((Get-Content -LiteralPath $StateFile -Raw).Trim() -eq $fingerprint) {
        Write-Verbose 'Aucun changement depuis le dernier envoi : rien a faire.'
        exit 0
    }
}

# --- Transfert -------------------------------------------------------------
#
# On passe par un fichier temporaire plutot qu'un pipe : le pipeline
# PowerShell transforme les octets en texte et corromprait l'archive.
# Chemin explicite vers le tar de Windows. Si Git for Windows est plus haut
# dans le PATH, c'est son tar GNU qui repond -- et GNU tar lit « C:\... »
# comme « hote:chemin », donc il tente une connexion reseau et echoue sur
# « Cannot connect to C: resolve failed ». La tache planifiee ne voyait pas
# le probleme parce que son PATH ne contient pas Git ; un lancement a la main
# depuis un terminal de developpement, si.
$tar = Join-Path (Join-Path $env:SystemRoot 'System32') 'tar.exe'
if (-not (Test-Path $tar)) { $tar = 'tar' }

$archive = Join-Path $env:TEMP 'awen-jobs.tar'

try {
    & $tar -cf $archive -C $Source $present
    if ($LASTEXITCODE -ne 0) { throw "tar a echoue (code $LASTEXITCODE)" }

    $size = [math]::Round((Get-Item $archive).Length / 1KB)
    Write-Verbose "Archive : $size Ko"

    scp -q $archive "${RemoteHost}:/tmp/awen-jobs.tar"
    if ($LASTEXITCODE -ne 0) { throw "scp a echoue (code $LASTEXITCODE)" }

    # tar ecrase les fichiers existants mais ne supprime rien : un compte
    # rendu efface par erreur cote Windows ne disparait pas du serveur.
    ssh $RemoteHost "mkdir -p '$RemoteDir' && tar -xf /tmp/awen-jobs.tar -C '$RemoteDir' && rm -f /tmp/awen-jobs.tar"
    if ($LASTEXITCODE -ne 0) { throw "extraction distante echouee (code $LASTEXITCODE)" }

    # L'empreinte n'est enregistree qu'apres un envoi reussi : si le serveur
    # dort, la prochaine execution reessaiera au lieu de croire le travail
    # fait.
    Set-Content -LiteralPath $StateFile -Value $fingerprint -NoNewline

    Write-Host "Veille emploi synchronisee vers ${RemoteHost}:${RemoteDir} ($count fichiers, $size Ko)"
}
finally {
    Remove-Item $archive -ErrorAction SilentlyContinue
}
