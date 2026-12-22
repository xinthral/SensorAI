# Opens the real game with the mod loaded, checks it, and closes it again.
. "$PSScriptRoot\common.ps1"
Invoke-Step "$Repo\mod" "$Repo\mod\gradlew.bat" @('runClientGameTest', '--console=plain')
