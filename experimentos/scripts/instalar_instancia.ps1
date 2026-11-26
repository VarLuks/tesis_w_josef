<# Instala exclusivamente TESIS_ENERGIA en el Windows Server dedicado. #>
[CmdletBinding()]
param([string]$MedioSQL='', [int]$MemoriaMaxMB=0, [switch]$Ejecutar, [switch]$AceptoLicencia)
$ErrorActionPreference='Stop'
$taskExperimentos=Split-Path -Parent $PSScriptRoot
$taskConfigPath=Join-Path $taskExperimentos 'local/servidor.json'
if(-not $Ejecutar){Write-Output 'Plan: instalar ODBC 18 y una instancia Developer TESIS_ENERGIA, TCP solo 127.0.0.1:14339. Se necesita preparar.ps1 -Perfil Servidor y el setup.exe del medio completo de SQL Server 2025 Developer.';return}
if(-not $AceptoLicencia){throw 'Leer las licencias de Microsoft y usar -AceptoLicencia al elegir instalar.'}
$taskPrincipal=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if(-not $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Ejecutar este instalador desde PowerShell como administrador.'}
if((Get-CimInstance Win32_OperatingSystem).ProductType -eq 1){throw 'Este instalador se limita al Windows Server dedicado; no instala SQL en la PC de desarrollo.'}
$taskConfig=Get-Content -LiteralPath $taskConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$taskRoot=[IO.Path]::GetFullPath($taskConfig.root).TrimEnd('\')
$taskRootMarker=Get-Content -LiteralPath (Join-Path $taskRoot 'tesis-energy-lab.json') -Raw | ConvertFrom-Json
if($taskRootMarker.application -ne 'tesis-energy-lab' -or $taskRootMarker.profile -ne 'servidor'){throw 'Raiz sin marcador del servidor.'}
$taskInstance='TESIS_ENERGIA';$taskRegistry='HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL'
$taskMarker=Join-Path $taskRoot 'instancia.json'
$taskNames=Get-ItemProperty -LiteralPath $taskRegistry -ErrorAction SilentlyContinue
if($taskNames -and $taskNames.PSObject.Properties[$taskInstance]){
 if(-not(Test-Path -LiteralPath $taskMarker)){throw 'La instancia ya existe sin marcador propio. No se modifica.'}
 $taskPrior=Get-Content -LiteralPath $taskMarker -Raw | ConvertFrom-Json
 if($taskPrior.instance -ne $taskInstance -or $taskPrior.instance_id -ne $taskNames.$taskInstance){throw 'No coincide la instancia registrada.'}
 Start-Service -Name 'MSSQL$TESIS_ENERGIA';Write-Output 'La instancia propia ya estaba instalada; servicio iniciado sin reinstalar.';return
}
if(-not(Test-Path -LiteralPath $MedioSQL -PathType Leaf)){throw 'Indicar -MedioSQL con setup.exe del medio completo de SQL Server 2025 Developer.'}
$taskSetup=(Resolve-Path -LiteralPath $MedioSQL).Path
$taskSignature=Get-AuthenticodeSignature -LiteralPath $taskSetup
if($taskSignature.Status -ne 'Valid' -or $taskSignature.SignerCertificate.Subject -notmatch 'Microsoft'){throw 'Firma Microsoft no valida en el instalador.'}
if((Get-Item -LiteralPath $taskSetup).VersionInfo.ProductMajorPart -ne 17){throw 'El instalador requiere el medio SQL Server 2025, version 17.'}
if(Get-NetTCPConnection -LocalPort $taskConfig.sql.port -State Listen -ErrorAction SilentlyContinue){throw 'El puerto esta ocupado.'}
$taskRamMB=[math]::Floor((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1MB)
if($MemoriaMaxMB -eq 0){$MemoriaMaxMB=[int]([math]::Floor([math]::Min($taskRamMB*0.4,16384)/256)*256)}
if($MemoriaMaxMB -lt 1024 -or $MemoriaMaxMB -gt $taskRamMB*$taskConfig.limits.memory_fraction_max){throw 'Memoria solicitada fuera del presupuesto de esta PC.'}
$taskCores=(Get-CimInstance Win32_Processor | Measure-Object NumberOfCores -Sum).Sum
$taskDop=[int][math]::Max(1,[math]::Min(4,$taskCores))
$taskLock=Get-Content -LiteralPath (Join-Path $taskExperimentos 'configuracion/software.lock.json') -Raw | ConvertFrom-Json
if(-not(Test-Path -LiteralPath 'HKLM:\SOFTWARE\ODBC\ODBCINST.INI\ODBC Driver 18 for SQL Server')){
 $taskOdbc=Join-Path $taskRoot ('descargas\'+$taskLock.artifacts.odbc.name)
 if(-not(Test-Path -LiteralPath $taskOdbc)){Invoke-WebRequest -Uri $taskLock.artifacts.odbc.url -OutFile $taskOdbc -UseBasicParsing}
 if((Get-FileHash -LiteralPath $taskOdbc -Algorithm SHA256).Hash.ToLowerInvariant() -ne $taskLock.artifacts.odbc.sha256){throw 'Hash ODBC incorrecto.'}
 $taskSignature=Get-AuthenticodeSignature -LiteralPath $taskOdbc
 if($taskSignature.Status -ne 'Valid' -or $taskSignature.SignerCertificate.Subject -notmatch 'Microsoft'){throw 'Firma ODBC no valida.'}
 $taskProcess=Start-Process -FilePath 'msiexec.exe' -ArgumentList @('/i',('"'+$taskOdbc+'"'),'/qn','IACCEPTMSODBCSQLLICENSETERMS=YES','ADDLOCAL=ALL','/norestart') -WindowStyle Hidden -Wait -PassThru
 if($taskProcess.ExitCode -notin @(0,3010)){throw 'Fallo instalacion de ODBC.'}
}
$taskSqlRoot=Join-Path $taskRoot 'sql'
foreach($taskSub in @('data','log','backup','tempdb')){New-Item -ItemType Directory -Force -Path (Join-Path $taskSqlRoot $taskSub) | Out-Null}
$taskAccount=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$taskArgs=@('/Q','/ACTION=Install','/FEATURES=SQLENGINE','/INSTANCENAME=TESIS_ENERGIA','/INSTANCEID=TESIS_ENERGIA',
 '/PID=22222-00000-00000-00000-00000','/IACCEPTSQLSERVERLICENSETERMS','/SUPPRESSPRIVACYSTATEMENTNOTICE',
 ('/SQLSYSADMINACCOUNTS="'+$taskAccount+'"'),'/SQLSVCACCOUNT="NT Service\MSSQL$TESIS_ENERGIA"',
 '/SQLSVCSTARTUPTYPE=Automatic','/AGTSVCSTARTUPTYPE=Manual','/TCPENABLED=1','/NPENABLED=0',
 ('/SQLMAXDOP='+$taskDop),('/SQLMAXMEMORY='+$MemoriaMaxMB),'/SQLMINMEMORY=0','/SQLTEMPDBFILECOUNT=4',
 ('/SQLUSERDBDIR="'+(Join-Path $taskSqlRoot 'data')+'"'),('/SQLUSERDBLOGDIR="'+(Join-Path $taskSqlRoot 'log')+'"'),
 ('/SQLBACKUPDIR="'+(Join-Path $taskSqlRoot 'backup')+'"'),('/SQLTEMPDBDIR="'+(Join-Path $taskSqlRoot 'tempdb')+'"'),
 '/SQLSVCINSTANTFILEINIT=True','/UpdateEnabled=False')
$taskProcess=Start-Process -FilePath $taskSetup -ArgumentList $taskArgs -WindowStyle Hidden -Wait -PassThru
if($taskProcess.ExitCode -notin @(0,3010)){throw "SQL Setup termino con $($taskProcess.ExitCode). Consultar Setup Bootstrap/Log; no se borra ni reinstala automaticamente."}
$taskNames=Get-ItemProperty -LiteralPath $taskRegistry
if($taskNames.$taskInstance -ne 'MSSQL17.TESIS_ENERGIA'){throw 'ID de instancia inesperado.'}
$taskAcl=Get-Acl -LiteralPath $taskSqlRoot
$taskRule=New-Object System.Security.AccessControl.FileSystemAccessRule('NT SERVICE\MSSQL$TESIS_ENERGIA','FullControl','ContainerInherit,ObjectInherit','None','Allow')
$taskAcl.AddAccessRule($taskRule);Set-Acl -LiteralPath $taskSqlRoot -AclObject $taskAcl
$taskTcp='HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server\MSSQL17.TESIS_ENERGIA\MSSQLServer\SuperSocketNetLib\Tcp'
Set-ItemProperty -LiteralPath $taskTcp -Name Enabled -Value 1
Set-ItemProperty -LiteralPath $taskTcp -Name ListenOnAllIPs -Value 0
$taskLoopback=0
foreach($taskIp in Get-ChildItem -LiteralPath $taskTcp){
 if($taskIp.PSChildName -eq 'IPAll'){
  Set-ItemProperty -LiteralPath $taskIp.PSPath -Name TcpDynamicPorts -Value ''
  Set-ItemProperty -LiteralPath $taskIp.PSPath -Name TcpPort -Value ([string]$taskConfig.sql.port)
 }else{
  $taskValue=Get-ItemProperty -LiteralPath $taskIp.PSPath
  $taskEnabled=[int]($taskValue.IpAddress -eq '127.0.0.1');$taskLoopback+=$taskEnabled
  Set-ItemProperty -LiteralPath $taskIp.PSPath -Name Enabled -Value $taskEnabled
  Set-ItemProperty -LiteralPath $taskIp.PSPath -Name TcpDynamicPorts -Value ''
  Set-ItemProperty -LiteralPath $taskIp.PSPath -Name TcpPort -Value ([string]$taskConfig.sql.port)
 }
}
if($taskLoopback -lt 1){throw 'No se encontro la interfaz de loopback en SQL TCP.'}
Restart-Service -Name 'MSSQL$TESIS_ENERGIA' -Force
@{instance=$taskInstance;instance_id=$taskNames.$taskInstance;port=$taskConfig.sql.port;memory_mb=$MemoriaMaxMB;setup_sha256=(Get-FileHash -LiteralPath $taskSetup).Hash.ToLowerInvariant();setup_exit_code=$taskProcess.ExitCode;account=$taskAccount} | ConvertTo-Json | Set-Content -LiteralPath $taskMarker -Encoding utf8
Write-Output 'Instancia aislada instalada. Ejecutar lab.ps1 -Perfil Servidor -Accion doctor.'
