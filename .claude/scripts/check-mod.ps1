# Builds the mod and runs the Java -> Python -> Java round trip, as CI does.
. "$PSScriptRoot\common.ps1"
Invoke-Step "$Repo\mod" "$Repo\mod\gradlew.bat" @('build', 'roundTripTest', '--console=plain')
