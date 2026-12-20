# =====================================================================
#  Comprime los GLB de exportar/ y los deja en web/ (lo que se publica).
#  - Draco: geometría (siempre).
#  - KTX2: texturas. ETC1S para el color (más liviano) y UASTC para la
#    normal y el ORM (más fiel). Solo si está instalado KTX-Software (toktx);
#    si no, avisa y deja las texturas en PNG.
#
#  Uso (en PowerShell, desde la carpeta del proyecto):
#    powershell -ExecutionPolicy Bypass -File scripts/comprimir.ps1
#  Opcional: -Solo sala   o   -Solo piezas
# =====================================================================
param([ValidateSet('todo', 'sala', 'piezas')][string]$Solo = 'todo')
$ErrorActionPreference = 'Stop'

$raiz = Split-Path -Parent $PSScriptRoot
$env:Path = "C:\Program Files\nodejs;$env:APPDATA\npm;C:\Program Files\KTX-Software\bin;" + $env:Path
if (-not (Get-Command gltf-transform -ErrorAction SilentlyContinue)) { throw 'Falta gltf-transform: npm install -g @gltf-transform/cli' }
$hayKtx = [bool](Get-Command toktx -ErrorAction SilentlyContinue)
if (-not $hayKtx) { Write-Warning 'No está KTX-Software (toktx): solo se aplica Draco y las texturas quedan en PNG.' }

# Precisión de las coordenadas de textura: 16 bits. Con el valor por defecto
# (12 bits) en un atlas de 4096 px los bordes se moverían hasta 1 píxel.
$draco = @('--method', 'edgebreaker', '--quantize-position', '14', '--quantize-texcoord', '16', '--quantize-normal', '10')

function Comprimir([string]$entrada, [string]$salida) {
    New-Item -ItemType Directory -Force (Split-Path $salida) | Out-Null
    $tmp1 = "$salida.tmp1.glb"; $tmp2 = "$salida.tmp2.glb"
    # Primero las texturas y Draco al final: cada paso de gltf-transform vuelve
    # a comprimir la geometría Draco, y hacerlo varias veces suma pérdidas.
    $actual = $entrada
    if ($hayKtx) {
        gltf-transform etc1s $actual $tmp1 --slots 'baseColorTexture' --quality 255 | Out-Null
        if ($LASTEXITCODE) { throw "Falló ETC1S en $entrada" }
        gltf-transform uastc $tmp1 $tmp2 --slots '{normalTexture,metallicRoughnessTexture,occlusionTexture}' --level 2 --zstd 18 | Out-Null
        if ($LASTEXITCODE) { throw "Falló UASTC en $entrada" }
        $actual = $tmp2
    }
    gltf-transform draco $actual $salida @draco | Out-Null
    if ($LASTEXITCODE) { throw "Falló Draco en $entrada" }
    Remove-Item -ErrorAction SilentlyContinue $tmp1, $tmp2
    $antes = (Get-Item $entrada).Length / 1MB; $despues = (Get-Item $salida).Length / 1MB
    '{0,-45} {1,7:N1} MB -> {2,6:N1} MB' -f (Resolve-Path -Relative $salida), $antes, $despues
}

Push-Location $raiz
try {
    if ($Solo -in 'todo', 'sala') { Comprimir 'exportar\sala.glb' 'web\sala.glb' }
    if ($Solo -in 'todo', 'piezas') {
        foreach ($version in 'baja', 'alta') {
            foreach ($f in Get-ChildItem "exportar\piezas\$version\*.glb") {
                Comprimir $f.FullName "web\piezas\$version\$($f.Name)"
            }
        }
    }
} finally { Pop-Location }
