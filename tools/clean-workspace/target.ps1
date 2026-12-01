$requiredCargoRoles = @('build', 'test', 'check', 'release')

function Get-WorktreeStamps([string]$Workspace) {
    $lines = @(& git -C $Workspace worktree list --porcelain)
    if ($LASTEXITCODE -ne 0) { throw 'Could not enumerate Cargo worktrees' }
    $stamps = [ordered]@{}
    $compiler = @(& rustc -Vv)
    if ($LASTEXITCODE -ne 0 -or -not $compiler.Count) { throw 'Could not identify the current Rust toolchain' }
    $cargoEnvironment = @([Environment]::GetEnvironmentVariables().GetEnumerator() |
        Where-Object { $_.Key -match '^(?:CARGO_(?:BUILD_|PROFILE_|TARGET_DIR$|INCREMENTAL$|ENCODED_RUSTFLAGS$)|RUST(?:C(?:_WRAPPER|_WORKSPACE_WRAPPER)?|FLAGS|DOCFLAGS|UP_TOOLCHAIN)$)' } |
        Sort-Object Key | ForEach-Object { "$($_.Key)=$($_.Value)" })
    $worktrees = @($lines | Where-Object { $_.StartsWith('worktree ') } | ForEach-Object { Get-AbsolutePath $_.Substring(9) } | Sort-Object -Unique)
    foreach ($tree in $worktrees) {
        if (-not (Get-PlainItem $tree (Join-Path $tree 'Cargo.toml'))) { continue }
        $files = @(& git -C $tree ls-files --cached --others --exclude-standard -- Cargo.toml Cargo.lock .cargo rust-toolchain rust-toolchain.toml 'crates/**/Cargo.toml' 'crates/**/build.rs')
        if ($LASTEXITCODE -ne 0) { throw "Could not enumerate Cargo inputs in $tree" }
        $hashes = foreach ($name in ($files | Sort-Object -Unique)) {
            $file = Get-PlainItem $tree (Join-Path $tree $name)
            if ($file -and -not $file.PSIsContainer) { "$name=$((Get-FileHash -LiteralPath $file.FullName).Hash)" }
        }
        $stamps[$tree] = Get-Digest ((@($hashes) + $cargoEnvironment + $compiler) -join "`n")
    }
    if (-not $stamps.Contains($Workspace)) { throw 'The shared workspace Cargo inputs could not be stamped' }
    return $stamps
}

function Cargo-Relative([string]$Target, [string]$Path) {
    return [IO.Path]::GetRelativePath($Target, $Path).Replace('\', '/')
}

function Test-RetirableArtifact([string]$Target, [string]$Path) {
    $relative = Cargo-Relative $Target $Path
    return $relative -match '^(?:debug|release)/(?:deps/lib[a-z0-9_]+-[a-f0-9]{16}|build/[a-z0-9_-]+/[a-f0-9]{16}/out/lib[a-z0-9_-]+)\.(?:rlib|rmeta)$'
}

function Get-CargoRootManifestPaths([string]$Worktree) {
    $crates = Join-Path $Worktree 'crates'
    if (-not (Get-PlainItem $Worktree $crates).PSIsContainer) { throw "Cargo workspace members missing: $Worktree" }
    foreach ($directory in [IO.Directory]::EnumerateDirectories($crates)) {
        $item = Get-PlainItem $Worktree (Join-Path $directory 'Cargo.toml')
        if ($item) { $item.FullName }
    }
}

function Read-CargoArtifactLog([string]$Log, [string]$Target, [string]$Worktree, [string[]]$Members) {
    $current = [bool]$Worktree
    $files = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $families = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $roles = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $workspaceTests = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $workspaceChecks = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $clientManifest = if ($Current) { Join-Path $Worktree 'crates/empire-client/Cargo.toml' } else { '' }
    $finished = $false
    $text = [IO.File]::ReadAllText($Log)
    foreach ($line in ($text -split '\r?\n')) {
        if (-not $line.TrimStart().StartsWith('{')) { continue }
        $message = ConvertFrom-Json -AsHashtable -InputObject $line
        if ($finished) { throw "Concatenated Cargo logs: $Log" }
        switch ($message.reason) {
            'compiler-artifact' {
                $paths = @($message.filenames)
                if ($message.executable) { $paths += $message.executable }
                foreach ($path in $paths) {
                    if (-not $path -or -not (Test-Within $Target $path)) {
                        if ($Current) { throw "Cargo log has artifacts outside the shared target: $Log" }
                        continue
                    }
                    $absolute = Get-AbsolutePath $path
                    if ($Current -or (Test-RetirableArtifact $Target $absolute)) { [void]$files.Add($absolute) }
                    if ($Current -and (Cargo-Relative $Target $absolute) -match '^(?:debug|release)/build/[^/]+/[a-f0-9]{16}/out/') {
                        # A current unit keeps its entire output family and any implicit auxiliary files.
                        $family = Join-Path $Target ((Cargo-Relative $Target $absolute).Split('/')[0..3] -join '/')
                        [void]$families.Add((Get-AbsolutePath $family))
                    }
                }
                $manifestPath = if ($Current -and $message.manifest_path) { Get-AbsolutePath $message.manifest_path } else { '' }
                if ($manifestPath -in $Members) {
                    $meta = @($message.filenames | Where-Object { (Cargo-Relative $Target $_) -match '^debug/.*\.rmeta$' })
                    if (-not $message.executable -and -not $message.profile.test -and $meta.Count) { [void]$workspaceChecks.Add($manifestPath) }
                    if ($message.profile.test -and $message.executable) { [void]$workspaceTests.Add($manifestPath) }
                }
                if ($Current -and $manifestPath -eq $clientManifest -and $message.target.name -in @('empire-client', 'empire_client')) {
                    if ($message.target.kind -contains 'bin' -and $message.executable -and -not $message.profile.test) {
                        $where = Cargo-Relative $Target $message.executable
                        if ($where.StartsWith('debug/') -and 'desktop-dev' -in $message.features -and 'webview2-hud' -in $message.features) { [void]$roles.Add('build') }
                        if ($where.StartsWith('release/')) { [void]$roles.Add('release') }
                    }
                }
            }
            'build-script-executed' {
                if (-not $Current) { continue }
                if (-not $message.out_dir -or -not (Test-Within $Target $message.out_dir)) {
                    throw "Build-script output outside the shared target: $Log"
                }
                [void]$families.Add([IO.Path]::GetDirectoryName((Get-AbsolutePath $message.out_dir)))
                foreach ($searchPath in $message.linked_paths) {
                    $path = $searchPath -replace '^[a-z]+=', ''
                    if (Test-Within $Target $path) { [void]$families.Add((Get-AbsolutePath $path)) }
                }
            }
            'build-finished' {
                if ($message.success -ne $true) { throw "Unsuccessful Cargo log: $Log" }
                $finished = $true
            }
        }
    }
    if (-not $finished -or -not $files.Count) { throw "Incomplete Cargo artifact log: $Log" }
    if ($Members.Count -and $workspaceTests.Count -eq $Members.Count) { [void]$roles.Add('test') }
    if ($Members.Count -and $workspaceChecks.Count -eq $Members.Count) { [void]$roles.Add('check') }
    return @{ files = $files; families = $families; roles = $roles; digest = Get-Digest $text }
}

function Resolve-LogPath([string]$Evidence, [string]$Path) {
    if ([IO.Path]::IsPathFullyQualified($Path)) { return Get-AbsolutePath $Path }
    return Get-AbsolutePath (Join-Path ([IO.Path]::GetDirectoryName($Evidence)) $Path)
}

function Get-TargetReferenceSet([string]$Workspace, [string]$Evidence) {
    $target = Join-Path $Workspace 'target'
    $text = [IO.File]::ReadAllText($Evidence)
    $bundle = ConvertFrom-Json -AsHashtable -InputObject $text
    if ($bundle.version -ne 1) { throw 'Unsupported Cargo evidence schema' }
    $stamps = Get-WorktreeStamps $Workspace
    $keep = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $families = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $retired = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $digests = [Collections.Generic.List[string]]::new()
    $digests.Add((Get-Digest $text))
    foreach ($root in @($bundle.worktrees)) {
        $tree = Get-AbsolutePath $root.path
        if (-not $seen.Add($tree) -or -not $stamps.Contains($tree) -or $stamps[$tree] -ne $root.stamp) {
            throw "Cargo inputs differ from the current trace: $tree"
        }
        $members = @(Get-CargoRootManifestPaths $tree)
        foreach ($role in $requiredCargoRoles) {
            if (-not $root.traces[$role]) { throw "Missing Cargo $role trace for $tree" }
        }
        foreach ($role in ($root.traces.Keys | Sort-Object)) {
            foreach ($source in @($root.traces[$role])) {
                $log = Resolve-LogPath $Evidence $source
                $trace = Read-CargoArtifactLog $log $target $tree $members
                if ($role -in $requiredCargoRoles -and -not $trace.roles.Contains($role)) {
                    throw "Cargo $role root not found in $log"
                }
                $keep.UnionWith($trace.files)
                $families.UnionWith($trace.families)
                $digests.Add($trace.digest)
            }
        }
    }
    if ($seen.Count -ne $stamps.Count) {
        throw "Current Cargo traces are missing for $(@($stamps.Keys | Where-Object { -not $seen.Contains($_) }) -join ', ')"
    }
    foreach ($source in $bundle.retired) {
        $log = Resolve-LogPath $Evidence $source
        $trace = Read-CargoArtifactLog $log $target
        $retired.UnionWith($trace.files)
        $digests.Add($trace.digest)
    }
    $legacyVariants = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($path in $keep) {
        if (-not (Get-PlainItem $target $path)) { throw "Current artifact missing: $path" }
        if ((Cargo-Relative $target $path) -match '^(?:debug|release)/deps/lib[a-z0-9_]+-[a-f0-9]{16}\.') {
            [void]$legacyVariants.Add([IO.Path]::ChangeExtension($path, $null))
        }
    }
    $retired.ExceptWith($keep)
    $candidates = @($retired | Where-Object {
        $path = $_
        -not $legacyVariants.Contains([IO.Path]::ChangeExtension($path, $null)) -and
            -not @($families | Where-Object { Test-Within $_ $path }).Count
    } | Sort-Object)
    return @{ paths = $candidates; digest = Get-Digest ($digests -join "`n") }
}

function Get-TargetProfiles([string]$Target) {
    return @(@('debug', 'release') | ForEach-Object { Join-Path $Target $_ } | Where-Object { (Get-PlainItem $Target $_).PSIsContainer })
}

function Get-ProfileLockPaths([string]$Target, [string]$Profile) {
    $baseline = Join-Path $Profile '.cargo-lock'
    if (-not (Get-PlainItem $Target $baseline)) { throw "Cargo profile lock missing: $baseline" }
    $locks = @($baseline)
    foreach ($name in @('.cargo-build-lock', '.cargo-artifact-lock')) {
        $path = Join-Path $Profile $name
        if (Get-PlainItem $Target $path) { $locks += $path }
    }
    return $locks
}

function Get-TargetGroups([string]$Workspace, [string]$Evidence, [object[]]$Processes, [switch]$ProfilesLocked) {
    $target = Join-Path $Workspace 'target'
    $proof = if ($Evidence) { Get-TargetReferenceSet $Workspace $Evidence } else { @{ paths = @(); digest = 'no Cargo trace evidence' } }
    $groups = [Collections.Generic.List[object]]::new()
    if (Test-TargetBusy $Processes $target) { return @{ groups = @(); proof = $proof.digest; busy = $true } }
    foreach ($profile in (Get-TargetProfiles $target)) {
        $locks = [Collections.Generic.List[IO.FileStream]]::new()
        try {
            if (-not $ProfilesLocked) {
                foreach ($path in (Get-ProfileLockPaths $target $profile)) { $locks.Add((Open-ArtifactLock $target $path)) }
            }
            foreach ($path in $proof.paths) {
                if ((Test-Within $profile $path) -and (Get-PlainItem $target $path)) {
                    try {
                        $snapshot = @(Read-TreeSnapshot $target $path)
                        if ($snapshot[0].directory) { continue }
                        $groups.Add([ordered]@{ reason = 'retired Cargo output absent from current references'; profile = $profile; lock = $null; items = $snapshot })
                    } catch { Write-Verbose $_ }
                }
            }
            Add-AbandonedSessions $target $profile $groups
        } catch { Write-Verbose $_ }
        finally { foreach ($stream in $locks) { $stream.Dispose() } }
    }
    return @{ groups = @($groups | Sort-Object { $_.items[0].path }); proof = $proof.digest; busy = $false }
}

function Test-TargetBusy([object[]]$Processes, [string]$Target) {
    if (@($Processes | Where-Object { $_.Name -match '^(?:cargo|rustc|rustdoc|rust-lld|link|cl)\.exe$' }).Count) { return $true }
    return Test-ProcessReferences $Processes $Target
}

function Add-AbandonedSessions([string]$Target, [string]$Profile, $Groups) {
    $incremental = Join-Path $Profile 'incremental'
    if (-not (Get-PlainItem $Target $incremental).PSIsContainer) { return }
    foreach ($cratePath in [IO.Directory]::EnumerateDirectories($incremental)) {
        if ([IO.Path]::GetFileName($cratePath) -notmatch '^[a-z0-9_]+-[a-z0-9]+$') { continue }
        try { [void](Get-PlainItem $Target $cratePath) } catch { continue }
        foreach ($session in [IO.Directory]::EnumerateDirectories($cratePath)) {
            if ([IO.Path]::GetFileName($session) -notmatch '^(s-[a-z0-9]+-[a-z0-9]+)-working$') { continue }
            $sessionLock = Join-Path $cratePath ($Matches[1] + '.lock')
            try { $stream = Open-ArtifactLock $Target $sessionLock }
            catch { continue }
            try {
                $items = @(Read-TreeSnapshot $Target $session)
                $Groups.Add([ordered]@{ reason = 'unfinalized rustc session with released lock'; profile = $Profile; lock = $sessionLock; items = $items })
            } catch { Write-Verbose $_ }
            finally { $stream.Dispose() }
        }
    }
}
