[CmdletBinding()]
param(
 [ValidateSet('Desarrollo','Servidor')][string]$Perfil='Desarrollo',
 [string]$RaizLocal='', [string]$PythonExe='', [switch]$Ejecutar
)
$ErrorActionPreference='Stop'
$taskRepo=Split-Path -Parent $PSScriptRoot
$taskLock=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'configuracion/software.lock.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if([string]::IsNullOrWhiteSpace($RaizLocal)){
 $RaizLocal=if($Perfil -eq 'Servidor'){'C:\TesisEnergia'}else{Join-Path $env:LOCALAPPDATA 'TesisEnergia\desarrollo'}
}
$taskRoot=[IO.Path]::GetFullPath($RaizLocal).TrimEnd('\')
if($taskRoot -match '(?i)(^|\\)OneDrive([^\\]*)(\\|$)'){throw 'Usar una raíz local fuera de OneDrive.'}
if($taskRoot.Length -lt 8 -or $taskRoot -eq [IO.Path]::GetPathRoot($taskRoot)){throw 'Elegir un subdirectorio dedicado.'}
if(-not $Ejecutar){
 Write-Output "Plan: perfil $Perfil, raiz $taskRoot, Python $($taskLock.python_version), entorno aislado y dependencias con hashes."
 if($Perfil -eq 'Servidor'){Write-Output 'Tambien descarga Java, JDBC, DLL nativa y YCSB verificados. SQL Server se instala con el script separado.'}
 Write-Output 'Agregar -Ejecutar para preparar este perfil.';return
}
$taskMarker=Join-Path $taskRoot 'tesis-energy-lab.json'
if(Test-Path -LiteralPath $taskRoot){
 if((Get-Item -LiteralPath $taskRoot -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'La raiz no puede ser un enlace.'}
 if(-not(Test-Path -LiteralPath $taskMarker) -and @(Get-ChildItem -LiteralPath $taskRoot -Force).Count){throw 'La carpeta elegida contiene archivos ajenos y no tiene marcador.'}
}
New-Item -ItemType Directory -Force -Path $taskRoot | Out-Null
if(Test-Path -LiteralPath $taskMarker){
 $taskExisting=Get-Content -LiteralPath $taskMarker -Raw -Encoding UTF8 | ConvertFrom-Json
 if($taskExisting.application -ne 'tesis-energy-lab' -or $taskExisting.profile -ne $Perfil.ToLowerInvariant()){throw 'El marcador pertenece a otro perfil.'}
}else{
 @{application='tesis-energy-lab';profile=$Perfil.ToLowerInvariant();schema_version=1} | ConvertTo-Json | Set-Content -LiteralPath $taskMarker -Encoding utf8
}
function Get-TaskAsset($asset){
 $taskCache=Join-Path $taskRoot 'descargas';New-Item -ItemType Directory -Force -Path $taskCache | Out-Null
 $taskFile=Join-Path $taskCache $asset.name
 if(-not(Test-Path -LiteralPath $taskFile)){
  [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
  Invoke-WebRequest -Uri $asset.url -OutFile $taskFile -UseBasicParsing
 }
 if((Get-FileHash -LiteralPath $taskFile -Algorithm SHA256).Hash.ToLowerInvariant() -ne $asset.sha256){throw 'Hash incorrecto en descarga.'}
 return $taskFile
}
$taskManagedPython=Join-Path $taskRoot 'python/python.exe'
if([string]::IsNullOrWhiteSpace($PythonExe) -and (Test-Path -LiteralPath $taskManagedPython -PathType Leaf)){
 $PythonExe=$taskManagedPython
 Write-Output 'Reutilizando el Python instalado en la raiz del laboratorio.'
}
if([string]::IsNullOrWhiteSpace($PythonExe)){
 $taskCommand=Get-Command python -ErrorAction SilentlyContinue | Select-Object -First 1
 if($taskCommand -and $taskCommand.Source -notmatch 'WindowsApps'){
  $taskVersion='import platform; print(platform.python_version())' | & $taskCommand.Source -
  if($LASTEXITCODE -eq 0 -and $taskVersion -eq $taskLock.python_version){$PythonExe=$taskCommand.Source}
 }
}
if([string]::IsNullOrWhiteSpace($PythonExe)){
 $taskInstaller=Get-TaskAsset $taskLock.artifacts.python
 $taskSignature=Get-AuthenticodeSignature -LiteralPath $taskInstaller
 if($taskSignature.Status -ne 'Valid' -or $taskSignature.SignerCertificate.Subject -notmatch 'Python Software Foundation'){throw 'Firma de Python no valida.'}
 $taskPythonRoot=Join-Path $taskRoot 'python'
 $taskInstall=Start-Process -FilePath $taskInstaller -ArgumentList @('/quiet','InstallAllUsers=0',('TargetDir="'+$taskPythonRoot+'"'),'Include_pip=1','Include_launcher=0','PrependPath=0','AssociateFiles=0','Shortcuts=0','Include_test=0') -WindowStyle Hidden -Wait -PassThru
 if($taskInstall.ExitCode -notin @(0,3010)){throw "Python Setup termino con $($taskInstall.ExitCode)."}
 $PythonExe=Join-Path $taskPythonRoot 'python.exe'
}
Write-Output 'Comprobando version y arquitectura de Python...'
# Passing source on stdin preserves quotes in Windows PowerShell 5.1.
$taskVersion='import platform,struct; print(platform.python_version()+"|"+str(struct.calcsize("P")*8))' | & $PythonExe -
if($LASTEXITCODE -ne 0){throw 'Fallo la consulta de version de Python; revisar el error anterior.'}
if($taskVersion -ne ($taskLock.python_version+'|64')){throw ('Se requiere Python '+$taskLock.python_version+' x64. Detectado: '+$taskVersion)}
Write-Output ('Python confirmado: '+$taskVersion)
$taskVenv=Join-Path $taskRoot '.venv'
$taskPython=Join-Path $taskVenv 'Scripts/python.exe'
if(-not(Test-Path -LiteralPath $taskPython)){
 & $PythonExe -m venv $taskVenv
 if($LASTEXITCODE -ne 0){throw 'No se pudo crear el entorno Python.'}
}
& $taskPython -m pip install --require-hashes --only-binary=:all: -r (Join-Path $PSScriptRoot 'requirements.win.lock.txt') --disable-pip-version-check
if($LASTEXITCODE -ne 0){throw 'Fallo la instalacion de paquetes verificados.'}
& $taskPython -m pip check
if($LASTEXITCODE -ne 0){throw 'Las dependencias no son consistentes.'}
if($Perfil -eq 'Servidor'){
 & $taskPython (Join-Path $PSScriptRoot 'scripts/instalar_herramientas.py') --root $taskRoot
 if($LASTEXITCODE -ne 0){throw 'Fallo la preparacion de herramientas.'}
}
$taskLocal=Join-Path $PSScriptRoot 'local';New-Item -ItemType Directory -Force -Path $taskLocal | Out-Null
$taskConfigPath=Join-Path $taskLocal ($Perfil.ToLowerInvariant()+'.json')
if(-not(Test-Path -LiteralPath $taskConfigPath)){
 $taskConfig=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'configuracion/base.json') -Raw -Encoding UTF8 | ConvertFrom-Json
 $taskConfig.profile=$Perfil.ToLowerInvariant();$taskConfig.root=$taskRoot
 if($Perfil -eq 'Desarrollo'){
  $taskConfig | Add-Member -NotePropertyName results_dir -NotePropertyValue (Join-Path $env:USERPROFILE 'Desktop\Resultados')
 }
 if($Perfil -eq 'Servidor'){
  $taskRam=[math]::Floor((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1MB)
  if($taskRam -lt 4096){throw 'Memoria insuficiente para el perfil inicial.'}
  $taskLevels=@(0.1,0.2,0.4) | ForEach-Object { [int]([math]::Max(1024,[math]::Floor([math]::Min($taskRam*$_,16384)/256)*256)) } | Select-Object -Unique
  $taskConfig.search.levels.max_server_memory_mb=@($taskLevels)
 }
 $taskConfig | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $taskConfigPath -Encoding utf8
}else{
 $taskConfig=Get-Content -LiteralPath $taskConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
 if($taskConfig.root -ne $taskRoot){throw 'El perfil apunta a otra raiz. No se sobrescribira.'}
}
& $taskPython -m pip freeze | Set-Content -LiteralPath (Join-Path $taskRoot 'python.freeze.txt') -Encoding utf8
Write-Output ('Perfil preparado. Configuracion local: '+$taskConfigPath)
