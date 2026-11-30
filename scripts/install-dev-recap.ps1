<#
.SYNOPSIS
    Installe (ou retire) les hooks de recap de fin de session Claude Code.

.DESCRIPTION
    Pose trois hooks dans <projet>\.claude\settings.json pour chaque projet
    passe en parametre :

      Stop         -> dev-recap.ps1 -Mode journal
      SessionEnd   -> dev-recap.ps1 -Mode finish
      SessionStart -> dev-recap.ps1 -Mode prime   (matcher startup|clear)

    Les deux premiers ecrivent le recap, le troisieme le relit : il ressort
    recap.json sur stdout, que Claude Code injecte dans le contexte avant le
    premier prompt. C'est ce qui rend --resume inutile -- et donc ses 14 %
    de quota -- pour reprendre un projet la ou on l'avait laisse.

    Le script dev-recap.ps1 n'est PAS recopie dans chaque projet : les trois
    projets pointent vers la copie de ce depot, pour qu'une correction
    profite aux trois sans avoir a reinstaller.

    settings.json est fusionne, pas ecrase : d'autres hooks deja presents
    sont conserves. Relancer le script met simplement les chemins a jour.

    Ajoute aussi .claude/recap/ au .gitignore du projet (journal et recap
    sont un etat local) et une commande /recap pour synthetiser a la main.

.EXAMPLE
    .\scripts\install-dev-recap.ps1
    .\scripts\install-dev-recap.ps1 -Projects C:\Users\User\awen
    .\scripts\install-dev-recap.ps1 -Uninstall
#>
[CmdletBinding()]
param(
    # awen n'est pas dans la liste par defaut : son depot vivant est ailleurs
    # que sous le dossier personnel, il se passe donc en parametre.
    #   .\install-dev-recap.ps1 -Projects "<chemin du depot awen>"
    [string[]] $Projects = @(
        "$env:USERPROFILE\ASVP_STATOR",
        "$env:USERPROFILE\Keychain_Manon"
    ),
    [string] $ScriptPath  = (Join-Path $PSScriptRoot 'dev-recap.ps1'),
    [string] $CommandPath = (Join-Path $PSScriptRoot 'recap-command.md'),
    [switch] $Uninstall
)

$ErrorActionPreference = 'Stop'

if (-not $Uninstall -and -not (Test-Path -LiteralPath $ScriptPath)) {
    throw "dev-recap.ps1 introuvable : $ScriptPath"
}
$ScriptPath = (Resolve-Path -LiteralPath $ScriptPath -ErrorAction SilentlyContinue).Path

function New-HookEntry([string] $mode, [int] $timeout, [string] $matcher = '') {
    $hook = [ordered]@{
        type    = 'command'
        command = 'powershell.exe'
        args    = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $ScriptPath, '-Mode', $mode)
    }
    if ($timeout -gt 0) { $hook.timeout = $timeout }
    $group = [ordered]@{}
    # Sans matcher, SessionStart partirait aussi sur --resume, ou la session
    # passee est deja dans le contexte, et a chaque compaction.
    if ($matcher) { $group['matcher'] = $matcher }
    $group['hooks'] = @($hook)
    return $group
}

# Reconnaitre NOS hooks parmi d'autres, pour pouvoir les remplacer ou les
# retirer sans toucher a ceux que tu ajouterais par ailleurs.
function Test-OurHook($group) {
    foreach ($h in @($group.hooks)) {
        if (($h.args -join ' ') -match 'dev-recap\.ps1') { return $true }
    }
    return $false
}

function Edit-Settings([string] $projectRoot) {
    $dir  = Join-Path $projectRoot '.claude'
    $path = Join-Path $dir 'settings.json'
    $settings = [ordered]@{}
    if (Test-Path -LiteralPath $path) {
        try {
            $existing = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
            # On repasse par un dictionnaire ordonne : ConvertFrom-Json rend
            # un PSCustomObject, peu pratique a modifier par cle.
            foreach ($p in $existing.PSObject.Properties) { $settings[$p.Name] = $p.Value }
        } catch {
            throw "settings.json illisible dans $projectRoot : corrige-le ou deplace-le."
        }
    }

    $hooks = [ordered]@{}
    if ($settings.Contains('hooks') -and $settings.hooks) {
        foreach ($p in $settings.hooks.PSObject.Properties) { $hooks[$p.Name] = @($p.Value) }
    }

    # Un seul endroit qui dit quel evenement appelle quel mode. SessionEnd et
    # SessionStart partagent un budget de 1,5 s par defaut ; le timeout le
    # releve. Les deux rendent la main tout de suite (l'un detache la synthese,
    # l'autre lit un fichier), 10 s sont une marge, pas une attente.
    $plan = [ordered]@{
        'Stop'         = @{ mode = 'journal'; timeout = 0;  matcher = ''              }
        'SessionEnd'   = @{ mode = 'finish';  timeout = 10; matcher = ''              }
        'SessionStart' = @{ mode = 'prime';   timeout = 10; matcher = 'startup|clear' }
    }

    foreach ($evt in @($plan.Keys)) {
        $kept = @()
        if ($hooks.Contains($evt)) {
            $kept = @($hooks[$evt] | Where-Object { -not (Test-OurHook $_) })
        }
        if ($Uninstall) {
            if ($kept.Count) { $hooks[$evt] = $kept } else { $hooks.Remove($evt) }
        } else {
            $p = $plan[$evt]
            $hooks[$evt] = @($kept + @(New-HookEntry $p.mode $p.timeout $p.matcher))
        }
    }

    if ($hooks.Count) { $settings['hooks'] = $hooks } else { $settings.Remove('hooks') }

    if (-not $settings.Count) {
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
        return 'settings.json retire'
    }
    $null = New-Item -ItemType Directory -Force -Path $dir
    $settings | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $path -Encoding UTF8
    return 'settings.json a jour'
}

function Copy-RecapCommand([string] $projectRoot) {
    # La commande /recap vit a un seul endroit (scripts/recap-command.md) et
    # est recopiee : Claude Code ne lit les commandes que dans le projet.
    $target = Join-Path $projectRoot '.claude\commands\recap.md'
    if ($Uninstall) {
        if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target }
        return
    }
    if (-not (Test-Path -LiteralPath $CommandPath)) {
        Write-Warning "recap-command.md introuvable : $CommandPath"
        return
    }
    $null = New-Item -ItemType Directory -Force -Path (Split-Path $target)
    Copy-Item -LiteralPath $CommandPath -Destination $target -Force
}

function Edit-GitIgnore([string] $projectRoot) {
    $path = Join-Path $projectRoot '.gitignore'
    if (-not (Test-Path -LiteralPath $path)) { return }
    $lines = @(Get-Content -LiteralPath $path -Encoding UTF8)
    $marker = '.claude/recap/'
    if ($Uninstall) { return }
    if ($lines -contains $marker) { return }
    Add-Content -LiteralPath $path -Encoding UTF8 -Value @(
        '',
        '# Journal et recap de session Claude Code : etat local, pas versionne',
        $marker
    )
}

foreach ($p in $Projects) {
    if (-not (Test-Path -LiteralPath $p)) {
        Write-Warning "Projet introuvable, ignore : $p"
        continue
    }
    $root = (Resolve-Path -LiteralPath $p).Path
    $result = Edit-Settings $root
    Copy-RecapCommand $root
    Edit-GitIgnore $root
    Write-Host ("{0,-28} {1}" -f (Split-Path -Leaf $root), $result)
}

if (-not $Uninstall) {
    Write-Host ''
    Write-Host 'Reste a faire une seule fois :'
    Write-Host '  setx AWEN_DEV_API_KEY "<la cle DEV_API_KEY du .env serveur>"'
    Write-Host '  (puis rouvrir VS Code pour que la variable soit vue)'
}
