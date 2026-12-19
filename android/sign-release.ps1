# Sign a local Android build on Windows. Keep the signing folder private and backed up.
$ErrorActionPreference = 'Stop'
$privateDir = Join-Path $PSScriptRoot '.signing'
$secretFile = Join-Path $privateDir 'password.dpapi'
$key = Join-Path $privateDir 'driver.p12'
$inputFile = Join-Path $PSScriptRoot 'app\build\outputs\apk\release\app-release-unsigned.apk'
$dist = Join-Path (Split-Path $PSScriptRoot -Parent) 'dist'
$apk = Join-Path $dist 'GiamSatTaiXe_TrinhHungLoi.apk'
if (!(Test-Path -LiteralPath $inputFile)) { throw 'Run gradlew.bat :app:assembleRelease first.' }
foreach ($tool in 'keytool.exe', 'apksigner.bat', 'zipalign.exe') {
    Get-Command $tool -ErrorAction Stop | Out-Null
}
New-Item -ItemType Directory -Force -Path $privateDir, $dist | Out-Null
$create = !(Test-Path -LiteralPath $key)
if ($create -ne (!(Test-Path -LiteralPath $secretFile))) { throw 'Incomplete signing folder. Restore from backup.' }
if ($create -and (Test-Path -LiteralPath $apk)) { throw 'Restore the original signing folder before updating this APK.' }
if ($create) {
    $random = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($random) } finally { $rng.Dispose() }
    $secret = ConvertTo-SecureString ([Convert]::ToBase64String($random)) -AsPlainText -Force
    ConvertFrom-SecureString $secret | Set-Content -Encoding ascii -LiteralPath $secretFile
} else {
    $secret = Get-Content -LiteralPath $secretFile | ConvertTo-SecureString
}
try {
    $env:DRIVER_APK_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
    if ($create) {
        keytool.exe -genkeypair -keystore $key -storetype PKCS12 -alias driver -keyalg RSA -keysize 3072 -validity 12000 -storepass:env DRIVER_APK_PASSWORD -dname 'CN=Trinh Hung Loi, O=Giam Sat Tai Xe, C=VN'
        if ($LASTEXITCODE -ne 0) { throw 'Could not generate local app signing key.' }
    }
    apksigner.bat sign --ks $key --ks-key-alias driver --ks-pass env:DRIVER_APK_PASSWORD --v4-signing-enabled false --out $apk $inputFile
    if ($LASTEXITCODE -ne 0) { throw 'Signing failed.' }
} finally {
    Remove-Item Env:DRIVER_APK_PASSWORD -ErrorAction SilentlyContinue
}
apksigner.bat verify --verbose --print-certs $apk
if ($LASTEXITCODE -ne 0) { throw 'Signature check failed.' }
zipalign.exe -c -P 16 4 $apk
if ($LASTEXITCODE -ne 0) { throw 'Alignment check failed.' }
Get-FileHash -LiteralPath $apk -Algorithm SHA256 | Format-List
