from __future__ import annotations

import re
from pathlib import Path

from .common import LabError, finite_positive, root_path, run_process

MIXES = {
    'A': {'readproportion': .5, 'updateproportion': .5},
    'B': {'readproportion': .95, 'updateproportion': .05},
    'C': {'readproportion': 1.0},
    'D': {'readproportion': .95, 'insertproportion': .05},
    'E': {'scanproportion': .95, 'insertproportion': .05},
    'F': {'readproportion': .5, 'readmodifywriteproportion': .5},
}


def properties(cfg, workload, records, operations):
    if workload not in MIXES:
        raise LabError('Workload desconocido.')
    props = dict(workload='site.ycsb.workloads.CoreWorkload', recordcount=records,
                 operationcount=operations, insertstart=0, table='usertable',
                 fieldcount=10, fieldlength=100, readallfields='true', writeallfields='false',
                 requestdistribution='latest' if workload == 'D' else 'zipfian',
                 insertorder='hashed', measurementtype='hdrhistogram',
                 **{'hdrhistogram.percentiles': '50,95,99', 'db.driver': 'com.microsoft.sqlserver.jdbc.SQLServerDriver',
                    'db.url': f"jdbc:sqlserver://127.0.0.1:{cfg['sql']['port']};databaseName={cfg['sql']['database']};integratedSecurity=true;encrypt=true;trustServerCertificate=true;applicationName=TesisEnergyLab",
                    'jdbc.autocommit': 'true', 'db.batchsize': 0, 'jdbc.fetchsize': 0})
    for name in ('readproportion', 'updateproportion', 'insertproportion', 'scanproportion', 'readmodifywriteproportion'):
        props[name] = MIXES[workload].get(name, 0)
    if workload == 'E': props.update(maxscanlength=100, scanlengthdistribution='uniform')
    return props


def command(cfg, props_file, load=False):
    jdk = root_path(cfg, 'herramientas/java')
    patched = root_path(cfg, 'herramientas/jdbc-binding-sqlserver.jar')
    libs = root_path(cfg, 'herramientas/ycsb/lib')
    jdbc = root_path(cfg, 'herramientas/jdbc')
    native = root_path(cfg, 'herramientas/auth')
    java = jdk / 'bin/java.exe'
    for required in (java, patched, libs, jdbc, native):
        if not required.exists(): raise LabError(f'Falta una herramienta: {required}. Ejecutá preparar.ps1 -Perfil Servidor.')
    return [str(java), f"-Xms{cfg['workload']['java_heap_mb']}m", f"-Xmx{cfg['workload']['java_heap_mb']}m",
            '-Dfile.encoding=UTF-8', '-Djava.library.path=' + str(native), '-cp',
            ';'.join((str(patched), str(libs / '*'), str(jdbc / '*'))), 'site.ycsb.Client',
            '-load' if load else '-t', '-db', 'site.ycsb.db.JdbcDBClient',
            '-threads', str(cfg['workload']['threads']), '-P', str(props_file), '-s']


def write_properties(path, props):
    Path(path).write_text('\n'.join(f'{k}={v}' for k, v in props.items()) + '\n', encoding='utf-8')


def parse_output(path):
    """Accept only structured YCSB export lines; status messages are not metrics."""
    metrics = {}
    for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines():
        m = re.match(r'^\[([^\]]+)\],\s*([^,]+),\s*(\S+)\s*$', line)
        if m:
            try: value = float(m[3])
            except ValueError: continue
            metrics.setdefault(m[1], {})[m[2].strip()] = value
    if 'OVERALL' not in metrics:
        raise LabError('YCSB no exportó métricas OVERALL.')
    for name in ('READ','UPDATE','INSERT','SCAN'):
        group=metrics.get(name,{})
        count=group.get('Operations',0)
        if count and (not finite_positive(count) or count!=int(count) or group.get('Return=OK')!=count):
            raise LabError('El conteo correcto no coincide con las operaciones de '+name)
    errors = sum(v for group in metrics.values() for key, v in group.items()
                 if key.startswith('Return=') and key != 'Return=OK')
    # RMW exports include component READ/UPDATE calls. Count logical RMW only once.
    rmw = metrics.get('READ-MODIFY-WRITE', metrics.get('READ_MODIFY_WRITE', {})).get('Operations', 0)
    reads = metrics.get('READ', {}).get('Operations', 0)
    updates = metrics.get('UPDATE', {}).get('Operations', 0)
    logical = reads + updates + metrics.get('INSERT', {}).get('Operations', 0) + metrics.get('SCAN', {}).get('Operations', 0) - rmw
    if rmw and (reads < rmw or updates < rmw): raise LabError('Conteos RMW inconsistentes.')
    if errors or any('FAILED' in group and values.get('Operations', 0) for group, values in metrics.items()):
        raise LabError(f'YCSB reportó operaciones incorrectas ({errors}).')
    if not finite_positive(logical): raise LabError('No hay operaciones correctas exportadas.')
    p95 = {name: values['95thPercentileLatency(us)'] for name, values in metrics.items()
           if name in ('READ','UPDATE','INSERT','SCAN','READ-MODIFY-WRITE','READ_MODIFY_WRITE')
           and values.get('Operations', 0) > 0 and '95thPercentileLatency(us)' in values}
    expected_groups = {name for name, values in metrics.items()
                       if name in ('READ','UPDATE','INSERT','SCAN','READ-MODIFY-WRITE','READ_MODIFY_WRITE')
                       and values.get('Operations', 0) > 0}
    if set(p95) != expected_groups or not p95 or not all(finite_positive(x) for x in p95.values()):
        raise LabError('Faltan percentiles p95 válidos.')
    return {'metrics': metrics, 'logical_operations': int(logical), 'errors': errors, 'p95_us': p95}


def execute(cfg, directory, workload, records, operations, load=False):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=True)
    props = properties(cfg, workload, records, operations)
    if load:
        props['insertstart'] = 0
        props['insertcount'] = records
    prop_file = directory / 'ycsb.properties'
    write_properties(prop_file, props)
    code, duration = run_process(command(cfg, prop_file, load), directory / 'ycsb.log', cfg['workload']['timeout_seconds'] if not load else max(3600, cfg['workload']['timeout_seconds']))
    if code: raise LabError(f'Java/YCSB terminó con código {code}. Ver {directory / "ycsb.log"}.')
    parsed = parse_output(directory / 'ycsb.log')
    parsed['wall_seconds'] = duration
    expected = records if load else operations
    if parsed['logical_operations'] != expected:
        raise LabError(f'Operaciones incompletas: {parsed["logical_operations"]} de {expected}.')
    return parsed
