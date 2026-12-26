# A unique -Cprofile-* path creates an entire private Cargo graph. It can
# never be reused once training is gone. Do not clean by crate, age or glob:
# other worktrees, non-PGO builds and other training runs share this target.
. "$PSScriptRoot/../clean-workspace/filesystem.ps1"
. "$PSScriptRoot/../clean-workspace/target.ps1"

function Find-ArenaPgoUnits([string]$Build, [string[]]$Flags) {
    if (!(Get-PlainItem $Build $Build).PSIsContainer) { return }
    foreach ($pkg in [IO.Directory]::EnumerateDirectories($Build)) {
        if ([IO.Path]::GetFileName($pkg) -cnotmatch '^[a-zA-Z0-9_-]+$' -or
            !(Get-PlainItem $Build $pkg).PSIsContainer) { continue }
        foreach ($unit in [IO.Directory]::EnumerateDirectories($pkg)) {
            if ([IO.Path]::GetFileName($unit) -cnotmatch '^[0-9a-f]{16}$') { continue }
            $dir=Join-Path $unit 'fingerprint'
            if (!(Get-PlainItem $Build $dir).PSIsContainer) { continue }
            $files=@([IO.Directory]::EnumerateFiles($dir,'*.json'))
            if ($files.Count -ne 1 -or [IO.Path]::GetFileName($files[0]) -cnotmatch '^(lib-[a-zA-Z0-9_]+|bin-empire-sim-arena|run-build-script-build-script-build)\.json$') { continue }
            $json=(Get-PlainItem $Build $files[0]).FullName
            try { $flagsUsed=([IO.File]::ReadAllText($json) | ConvertFrom-Json -AsHashtable -ErrorAction Stop).rustflags }
            catch { continue }
            if ($flagsUsed.Count -ne 2 -or $flagsUsed[0] -cne '-Ctarget-cpu=native' -or
                $flagsUsed[1] -cnotmatch '^-Cprofile-(generate|use)=' -or $flagsUsed[1] -cnotin $Flags) { continue }
            [pscustomobject]@{Path=$unit; Flag=$flagsUsed[1]; Stamp=$json; Digest=(Get-FileHash -LiteralPath $json).Hash}
        }
    }
}

# Only known Cargo output names inside the unit we just identified. No recursion
# through directory links; an unknown sidecar leaves the entire unit intact.
function Read-ArenaPgoUnit([string]$Build, $Unit) {
    $path=$Unit.Path
    if (!(Get-PlainItem $Build $path).PSIsContainer -or
        [IO.Path]::GetRelativePath($Build,$path).Replace('\','/') -cnotmatch '^[a-zA-Z0-9_-]+/[0-9a-f]{16}$') { throw "Bad unit $path" }
    $stem=[IO.Path]::GetFileNameWithoutExtension($Unit.Stamp)
    if ($Unit.Stamp -cne (Join-Path $path "fingerprint/$stem.json")) { throw "Wrong fingerprint $path" }
    $files=[Collections.Generic.List[string]]::new()
    $dirs=[Collections.Generic.List[string]]::new()
    foreach ($dir in [IO.Directory]::EnumerateFileSystemEntries($path)) {
        $part=[IO.Path]::GetFileName($dir)
        if ($part -cnotin @('out','run','fingerprint') -or !(Get-PlainItem $Build $dir).PSIsContainer) { throw "Unexpected entry $dir" }
        $dirs.Add($dir)
        foreach ($leaf in [IO.Directory]::EnumerateFileSystemEntries($dir)) {
            $name=[IO.Path]::GetFileName($leaf)
            $known=switch ($part) {
                'fingerprint' { $name -cin @($stem,"$stem.json","output-$stem","dep-$stem",'invoked.timestamp') }
                'run' { $name -cin @('invoked.timestamp','root-output','stderr','stdout') }
                'out' {
                    $name -cmatch '^(?:lib[a-zA-Z0-9_]+-[0-9a-f]{16}\.(?:rlib|rmeta)|[a-zA-Z0-9_-]+\.d|empire_sim_arena\.(?:exe|pdb)|map-skeletons\.json|private\.rs|libmimalloc\.a|mimalloc\.lib|mimalloc-static\.cc|[0-9a-f]{16}-mimalloc-static\.o|flag_check\.(cpp|obj))$'
                }
            }
            if (!$known -or (Get-PlainItem $Build $leaf).PSIsContainer) { throw "Unknown Cargo artifact $leaf" }
            $files.Add($leaf)
        }
    }
    if (!$files.Contains($Unit.Stamp) -or (Get-FileHash -LiteralPath $Unit.Stamp).Hash -ne $Unit.Digest) {
        throw "PGO fingerprint changed $path"
    }
    $dirs.Add($path)
    [pscustomobject]@{Files=$files; Dirs=$dirs}
}

function Clear-ArenaPgoUnits([string]$Target, [string[]]$Flags, [switch]$Preview) {
    $profile=Join-Path $Target 'x86_64-pc-windows-msvc/release'
    $build=Join-Path $profile 'build'
    if (!(Get-PlainItem $Target $build).PSIsContainer) { return }
    $locks=@()
    try {
        foreach ($name in Get-ProfileLockPaths $Target $profile) { $locks+=Open-ArtifactLock $Target $name }
        $units=@(Find-ArenaPgoUnits $build $Flags)
        # A new Cargo layout or a mixed directory must fail before deleting
        # any sibling. Preview runs the very same checks as real retirement.
        $plans=@(foreach ($unit in $units) { Read-ArenaPgoUnit $build $unit })
        if ($Preview) { return $units }
        for ($i=0; $i -lt $units.Count; $i++) {
            $unit=$units[$i]
            $plan=$plans[$i]
            if ((Get-FileHash -LiteralPath (Get-PlainItem $build $unit.Stamp).FullName).Hash -ne $unit.Digest) {
                throw "PGO fingerprint changed $($unit.Path)"
            }
            # A newly copied arena and the two mimalloc archive names may be
            # hard links. Unlink only this unit's names, never their peers.
            foreach ($leaf in $plan.Files) {
                if ((Get-PlainItem $unit.Path $leaf).PSIsContainer) { throw $leaf }
                Remove-Item -LiteralPath $leaf -ErrorAction Stop
                if (Test-Path -LiteralPath $leaf) { throw "Still present: $leaf" }
            }
            foreach ($dir in $plan.Dirs) {
                if (!(Get-PlainItem $unit.Path $dir).PSIsContainer -or [IO.Directory]::EnumerateFileSystemEntries($dir).GetEnumerator().MoveNext()) { throw "PGO unit changed: $dir" }
                Remove-Item -LiteralPath $dir -ErrorAction Stop
                if (Test-Path -LiteralPath $dir) { throw "Still present: $dir" }
            }
            $unit
        }
    } finally {
        foreach ($stream in $locks) { $stream.Dispose() }
    }
}
