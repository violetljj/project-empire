# Exercise an actual write-denied external installation, without changing the
# ACL of the input ZIP/folder, the user profile or even the scratch directory.
using namespace System.Security.AccessControl
using namespace System.Security.Principal
param(
    [Parameter(Mandatory)][string]$Directory,
    [Parameter(Mandatory)][string]$Owner,
    [Parameter(Mandatory)][ValidateSet('protect','restore')][string]$Action
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'staging.ps1')
$stage = Resolve-EmpireStaging $Directory $Owner
$install = [IO.DirectoryInfo]::new((Join-Path $stage '代号 帝国'))
if (-not $install.Exists -or $install.Parent.FullName -ne $stage -or
    -not [IO.File]::Exists((Join-Path $install.FullName 'hud/index.html'))) {
    throw 'Expected our extracted copy'
}
$user = [WindowsIdentity]::GetCurrent().User
$section = [AccessControlSections]::Access
$acl = [IO.FileSystemAclExtensions]::GetAccessControl($install, $section)
$rule = [FileSystemAccessRule]::new($user, 'Write,Delete,DeleteSubdirectoriesAndFiles',
    'ContainerInherit,ObjectInherit', 'None', 'Deny')
if ($Action -eq 'protect') {
    if ($acl.GetAccessRules($true, $false, [SecurityIdentifier]).Count) {
        throw 'Expected a fresh installation without explicit ACLs'
    }
    $acl.AddAccessRule($rule)
} else {
    # Remove only our exact rule. Do not replace or rewrite a parent ACL.
    $acl.RemoveAccessRuleSpecific($rule)
}
[IO.FileSystemAclExtensions]::SetAccessControl($install, $acl)
