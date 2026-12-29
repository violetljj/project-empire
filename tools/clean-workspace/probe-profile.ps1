# Private WebView2 data for a single desktop-probe/runtime.py launch, never
# the player's data directory. Unknown names or a crash dump veto retirement.
$probeProfileNames = @(
    'Subresource Filter/Unindexed Rules/\d+(?:\.\d+){3}/manifest\.json'
    'Trust Protection Lists/\d+(?:\.\d+){3}/(?:Mu|Sigma)/(?:Advertising|Analytics|CompatExceptions|Content|Cryptomining|Entities|Fingerprinting|Other|Social|Staging|TransparentAdvertisers)'
    'Breadcrumbs|Last Version|Local State|Variations(?:RuntimeSeedV2|SafeSeedV2|SeedV2)?|DevToolsActivePort'
    'CrashpadMetrics(?:-active)?\.pma|BrowserMetrics-spare\.pma|BrowserMetrics/BrowserMetrics-[0-9A-F]+-[0-9A-F]+\.pma'
    'Crashpad/(?:metadata|settings\.dat|throttle_store\.dat)'
    'Default/(?:BookmarkMergedSurfaceOrdering|LOCK|LOG(?:\.old)?|README|(?:Secure )?Preferences(?:\.bak)?|(?:favorites|settings)_diagnostic\.log)'
    'Default/(?:declarative_performance_observer\.db|DIPS|ExtensionActivityEdge|Favicons|History|Login Data(?: For Account)?|Network Action Predictor|ServerCertificate|Top Sites|Vpn Tokens|Web Data|DashTrackerDatabase)(?:-journal|-wal)?'
    'Default/Network/(?:Cookies|Device Bound Sessions|Network Persistent State|NetworkDataMigrated|Reporting and NEL|SCT Auditing Pending Reports|Sdch Dictionaries|Trust Tokens)(?:-journal)?'
    'Default/(?:AutofillAiModelCache|AutofillStrikeDatabase|BudgetDatabase|ClientCertificates|commerce_subscription_db|discount_infos_db|discounts_db|Extension (?:Rules|Scripts|State)|Feature Engagement Tracker/(?:AvailabilityDB|EventDB)|Local Storage/leveldb|optimization_guide_hint_cache_store|parcel_tracking_db|PersistentOriginTrials|Session Storage|shared_proto_db(?:/metadata)?|Site Characteristics Database|Sync Data/LevelDB)/(?:CURRENT|MANIFEST-\d+|LOCK|LOG(?:\.old)?|\d+\.(?:log|ldb))'
    'Default/EdgeSessions/SessionRestoreLog|Default/Shared Dictionary/db(?:-journal)?'
    '(?:ShaderCache|Default/(?:Cache/Cache_Data|Code Cache/(?:js|wasm)|(?:DawnGraphite|DawnWebGPU|GPU)Cache|Shared Dictionary/cache))/(?:data_[0-3]|index|index-dir/the-real-index|[0-9a-f]{16}_[01s]|f_[0-9a-f]{6})'
    'GPUPersistentCache/DawnGraphiteCache/[A-Z2-7]{32}/cache\.(?:db(?:-wal|-shm)?|journal)'
    '(?:extensions|component)_crx_cache/(?:metadata\.json|[a-f0-9]{64})'
    'SmartScreen/local/(?:download|uri)Cache_?|SmartScreen/RemoteData/(?:topTraffic(?:_\d+)?|edgeSettings(?:_2\.0-(?:0|[a-f0-9]{64}))?|customSettings(?:_[0-9A-F]{32})?)'
    'Subresource Filter/(?:Indexed Rules/\d+|Unindexed Rules)/\d+(?:\.\d+){3}/(?:Ruleset Data|Filtering Rules(?:-[A-Z]{2})?|Part-[A-Z]{2}|LICENSE|adblock_snippet\.js)'
    '(?:AutoLaunchProtocolsComponent|CertificateRevocation|hyphen-data|OriginTrials|PKIMetadata|Speech Recognition|TrustTokenKeyCommitments|Trust Protection Lists)/\d+(?:\.\d+){2,4}/(?:manifest\.json|protocols\.json|_metadata/verified_contents\.json|keys\.json|LICENSE|crl-set|hyph-[a-z0-9-]+\.hyb|crs\.pb|ct_config\.pb|kp_pinslist\.pb|Microsoft\.CognitiveServices\.Speech\.core\.dll|trust_protection_lists\.bin|Advertising|Analytics|CompatExceptions|Content|Cryptomining|Entities|Fingerprinting|Other|Social|Staging|TransparentAdvertisers)'
)
$probeFilePattern = [regex]::new('\A(?:'+($probeProfileNames -join '|')+')\z')

function Invoke-ExpiredProbeProfile([string]$Root, [string]$Run, [datetime]$Cutoff, [switch]$Preview) {
    # Called only after Test-ClosedDesktopRun, with workspace exclusion held.
    if ($Run -cnotmatch '\\tmp\\desktop-runs\\[a-f0-9]{32}$') { return }
    $profile = Join-Path $Run 'webview/EBWebView'
    $base = Get-PlainItem $Root $profile
    if (!$base.PSIsContainer -or (Resolve-Path -LiteralPath $profile).ProviderPath -cne $profile) { return }
    if (!(Select-String -LiteralPath (Join-Path $Run 'game.log') -Pattern '^EMPIRE_READY\s*$' -CaseSensitive -Quiet)) { return }
    $pending = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $dirs = [Collections.Generic.Stack[string]]::new()
    $files = [Collections.Generic.List[string]]::new()
    $handles = [Collections.Generic.List[IO.FileStream]]::new()
    $pending.Push($base)
    $size = 0L
    try {
        while ($pending.Count) {
            $dir = $pending.Pop()
            $dirs.Push($dir.FullName)
            if ($dirs.Count -gt 256) { return }
            foreach ($item in $dir.EnumerateFileSystemInfos()) {
                if ($item.Attributes -band ([IO.FileAttributes]'ReparsePoint,Hidden,System,ReadOnly')) { return }
                if ($item -is [IO.DirectoryInfo]) {
                    if ($item.Name.StartsWith('.') -or $item.Name -in 'saves','Player','Downloads','Bookmarks') { return }
                    $pending.Push($item)
                    continue
                }
                $relative = $item.FullName.Substring($profile.Length+1).Replace('\','/')
                if (!$probeFilePattern.IsMatch($relative) -or $item.LastWriteTimeUtc -ge $Cutoff -or
                    $item.CreationTimeUtc -ge $Cutoff -or $item.LinkType -or $files.Count -ge 1000) { return }
                $files.Add($item.FullName)
                $size += $item.Length
            }
        }
        foreach ($leaf in 'Local State','Last Version','Default/Preferences') {
            if (!$files.Contains((Join-Path $profile $leaf))) { return }
        }
        # No content reads. Reject shared handles, extra streams or a late change.
        foreach ($path in $files) {
            $handles.Add([IO.File]::Open($path,'Open','Read','Delete'))
        }
        if (@(Get-Item -LiteralPath $files.ToArray() -Stream * -ErrorAction Stop | Where-Object Stream -ne ':$DATA').Count) { return }
        if ((Get-PlainItem $Root $profile).CreationTimeUtc -ne $base.CreationTimeUtc -or
            (Get-PlainItem $Root (Join-Path $Run 'run.failed')) -or (Get-PlainItem $Root (Join-Path $Run '.keep'))) { return }
        foreach ($dirPath in $dirs) {
            if ([IO.File]::GetAttributes($dirPath) -band [IO.FileAttributes]::ReparsePoint) { return }
        }
        foreach ($path in $files) {
            if ([IO.File]::GetLastWriteTimeUtc($path) -ge $Cutoff -or [IO.File]::GetCreationTimeUtc($path) -ge $Cutoff) { return }
        }
        if (!$Preview) {
            # Literal approved leaves only: never recurse through a late addition.
            Remove-Item -LiteralPath $files.ToArray() -ErrorAction Stop
        }
    } finally {
        foreach ($stream in $handles) { $stream.Dispose() }
    }
    if (!$Preview) {
        foreach ($path in $dirs) {
            if ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint -or
                [IO.Directory]::EnumerateFileSystemEntries($path).GetEnumerator().MoveNext()) {
                throw "Cleanup interrupted: private profile changed at $path"
            }
            Remove-Item -LiteralPath $path -ErrorAction Stop
        }
        if (Test-Path -LiteralPath $profile) { throw "Cleanup interrupted: profile still exists at $profile" }
    }
    Write-Host ("{0} private profile {1} ({2} logical bytes)" -f $(if ($Preview) {'Candidate'} else {'Removed'}),$profile,$size)
    return @{files=$files.Count; bytes=$size}
}
