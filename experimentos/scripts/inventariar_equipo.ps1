<#
Inventario de solo lectura. No instala herramientas, conecta a bases ni ejecuta cargas.
Escribe únicamente el archivo JSON indicado por Salida.
Compatible con Windows PowerShell 5.1 y PowerShell 7.
#>
[CmdletBinding()]
param([string]$Salida='')

$ErrorActionPreference='Stop'
$taskRoot=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if([string]::IsNullOrWhiteSpace($Salida)){
    $Salida=Join-Path $taskRoot ('experimentos\local\inventario_'+(Get-Date -Format 'yyyyMMdd_HHmmss')+'.json')
}
$taskOutput=[IO.Path]::GetFullPath($Salida)
if(Test-Path -LiteralPath $taskOutput){throw 'El inventario de salida ya existe; se conserva sin sobrescribir.'}
$taskCpu=@(Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors)
$taskSystem=Get-CimInstance Win32_ComputerSystem
$taskOs=Get-CimInstance Win32_OperatingSystem
$taskCommands=@()
foreach($taskName in @('git','python','java','sqlcmd')){
    $taskCommand=Get-Command $taskName -ErrorAction SilentlyContinue | Select-Object -First 1
    $taskCommands += [ordered]@{nombre=$taskName;disponible=[bool]$taskCommand;ruta=if($taskCommand){$taskCommand.Source}else{$null}}
}
$taskInstances=@()
$taskRegistry='HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL'
if(Test-Path -LiteralPath $taskRegistry){
    $taskSqlRegistry=Get-ItemProperty -LiteralPath $taskRegistry
    foreach($taskProperty in $taskSqlRegistry.PSObject.Properties | Where-Object {$_.Name -notlike 'PS*'}){
        $taskVersionPath='HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server\'+$taskProperty.Value+'\MSSQLServer\CurrentVersion'
        $taskVersion=Get-ItemProperty -LiteralPath $taskVersionPath -ErrorAction SilentlyContinue
        $taskInstances += [ordered]@{nombre=$taskProperty.Name;id=$taskProperty.Value;version=if($taskVersion){$taskVersion.CurrentVersion}else{$null}}
    }
}
$taskCommit=$null
if(Get-Command git -ErrorAction SilentlyContinue){
    try{
        $taskHead=& git -C $taskRoot rev-parse --verify HEAD 2>$null
        if($LASTEXITCODE -eq 0){$taskCommit=([string]$taskHead).Trim()}
    }catch{}
}
$taskDisks=@()
try{$taskDisks=@(Get-PhysicalDisk | Select-Object FriendlyName,MediaType,Size)}catch{}
$taskRecord=[ordered]@{
    schema_version='inventario_v1'
    fecha_utc=[DateTime]::UtcNow.ToString('o')
    tipo='inventario_sin_benchmark'
    commit=$taskCommit
    powershell=$PSVersionTable.PSVersion.ToString()
    sistema=[ordered]@{nombre=$taskOs.Caption;version=$taskOs.Version;build=$taskOs.BuildNumber;arquitectura=$taskOs.OSArchitecture}
    memoria_total_bytes=[long]$taskSystem.TotalPhysicalMemory
    cpu=$taskCpu
    discos=$taskDisks
    volumenes=@(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Select-Object DeviceID,FileSystem,Size,FreeSpace)
    instancias_sql=$taskInstances
    servicios_sql=@(Get-Service | Where-Object {$_.Name -match '^MSSQLSERVER$|^MSSQL\$'} | Select-Object Name,@{Name='Estado';Expression={$_.Status.ToString()}})
    comandos=$taskCommands
    energia=[ordered]@{estado='pendiente_verificacion';nota='Este inventario no demuestra disponibilidad de EMI, RAPL o CodeCarbon.'}
    topologia_smt=[ordered]@{estado='pendiente_mapeo';nota='Los conteos no identifican qué CPU lógicas comparten núcleo.'}
}
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $taskOutput) | Out-Null
$taskRecord | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $taskOutput -Encoding utf8
Write-Output ('Inventario guardado: '+$taskOutput)
