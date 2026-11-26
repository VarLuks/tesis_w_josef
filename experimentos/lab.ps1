[CmdletBinding()]
param(
 [ValidateSet('Desarrollo','Servidor')][string]$Perfil='Desarrollo',
 [ValidateSet('doctor','sensor','crear-datos','calibrar','planificar','ejecutar','optimizar','simular','confirmar','analizar','validar','configurar','calificar')][string]$Accion='doctor',
 [string]$Configuracion='', [string]$Nombre='piloto',
 [ValidateSet('baseline','ofat')][string]$Tipo='baseline',
 [ValidateSet('ga','aleatorio')][string]$Metodo='ga',
 [string[]]$Workloads=@('A','B','C','D','E','F'),
 [int]$Repeticiones=3, [double]$MinutosSesion=180,
 [string[]]$Recomendaciones=@(),
 [int]$Registros=0, [int]$Operaciones=0, [int]$Calentamiento=0, [int]$Hilos=0,
 [switch]$Ejecutar, [switch]$RecrearDatos, [switch]$ReintentarFallidas
)
$ErrorActionPreference='Stop'
if([string]::IsNullOrWhiteSpace($Configuracion)){$Configuracion=Join-Path $PSScriptRoot ('local/'+$Perfil.ToLowerInvariant()+'.json')}
$Configuracion=(Resolve-Path -LiteralPath $Configuracion).Path
$taskConfig=Get-Content -LiteralPath $Configuracion -Raw -Encoding UTF8 | ConvertFrom-Json
if($taskConfig.profile -ne $Perfil.ToLowerInvariant()){throw 'La configuracion no coincide con -Perfil.'}
$taskPython=Join-Path $taskConfig.root '.venv/Scripts/python.exe'
if(-not(Test-Path -LiteralPath $taskPython)){throw 'Ejecutar preparar.ps1 para este perfil.'}
$taskArgs=@('-m','tuner.cli','--config',$Configuracion,$Accion,'--name',$Nombre,'--kind',$Tipo,'--method',$Metodo,
 '--repetitions',[string]$Repeticiones,'--session-minutes',$MinutosSesion.ToString([Globalization.CultureInfo]::InvariantCulture),'--workloads')+$Workloads
if($Recomendaciones.Count){$taskArgs+=@('--recommendations')+$Recomendaciones}
if($Ejecutar){$taskArgs+='--execute'}
if($RecrearDatos){$taskArgs+='--reset-dataset'}
if($ReintentarFallidas){$taskArgs+='--retry-failed'}
foreach($taskPair in @(@($Registros,'--records'),@($Operaciones,'--operations'),@($Calentamiento,'--warmup'),@($Hilos,'--threads'))){
 if($taskPair[0] -lt 0){throw 'No se admiten valores negativos.'}
 if($taskPair[0] -gt 0){$taskArgs+=@($taskPair[1],[string]$taskPair[0])}
}
Push-Location -LiteralPath $PSScriptRoot
$taskPriorUtf8=$env:PYTHONUTF8;$taskPriorEncoding=$env:PYTHONIOENCODING
try{
 $env:PYTHONUTF8='1';$env:PYTHONIOENCODING='utf-8'
 & $taskPython @taskArgs;$taskExit=$LASTEXITCODE
}finally{Pop-Location;$env:PYTHONUTF8=$taskPriorUtf8;$env:PYTHONIOENCODING=$taskPriorEncoding}
if($taskExit -ne 0){throw "El laboratorio termino con codigo $taskExit. Revisar el mensaje y los logs; no se continua automaticamente."}
