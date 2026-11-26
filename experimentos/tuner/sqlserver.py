from __future__ import annotations

import contextlib
import time

from .common import DATABASE, INSTANCE, SQL_NAMES, LabError, checked_identifier, file_hash, read_json, root_path, write_json
from .optimizer import validate_candidate


class SqlServer:
    def __init__(self, cfg):
        if cfg['profile'] != 'servidor': raise LabError('El perfil desarrollo no conecta a SQL Server.')
        marker = root_path(cfg, 'instancia.json')
        if not marker.exists(): raise LabError('Falta instancia.json. Ejecutá el instalador de la instancia aislada.')
        identity = read_json(marker)
        if identity.get('instance') != INSTANCE or identity.get('port') != cfg['sql']['port']:
            raise LabError('La instancia registrada no coincide con la configuración.')
        import pyodbc
        driver = cfg['sql']['odbc_driver']
        if driver != 'ODBC Driver 18 for SQL Server' or driver not in pyodbc.drivers():
            raise LabError('Se necesita Microsoft ODBC Driver 18 x64. Ver guía de instalación.')
        self.cfg = cfg
        self.conn = pyodbc.connect(f'DRIVER={{{driver}}};SERVER=127.0.0.1,{cfg["sql"]["port"]};DATABASE=master;Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes;APP=TesisEnergyLab;', timeout=15, autocommit=True)
        self.conn.timeout = max(60, cfg['workload']['timeout_seconds'])
        self.odbc_version = self.conn.getinfo(pyodbc.SQL_DRIVER_VER)
        row = self.rows("SELECT CAST(SERVERPROPERTY('InstanceName') AS nvarchar(128)),CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(128)),CAST(SERVERPROPERTY('IsClustered') AS int)")[0]
        if row[0] != INSTANCE or row[2]: self.conn.close(); raise LabError('Instancia incorrecta o no aislada.')
        if self.rows('SELECT name FROM sys.databases WHERE database_id>4 AND name<>?', DATABASE):
            self.conn.close(); raise LabError('La instancia contiene otras bases. Se aborta para preservar sus datos.')
        self.version = row[1]
        self.memory_mb = int(self.rows('SELECT physical_memory_kb/1024 FROM sys.dm_os_sys_info')[0][0])

    def close(self): self.conn.close()
    def __enter__(self): return self
    def __exit__(self, *args): self.close()

    def rows(self, query, *params):
        cursor = self.conn.cursor()
        try: return [tuple(row) for row in cursor.execute(query, *params).fetchall()]
        finally: cursor.close()

    def execute(self, query, *params):
        cursor = self.conn.cursor()
        try:
            cursor.execute(query, *params)
            while cursor.nextset(): pass
        finally: cursor.close()

    def baseline(self):
        result = {}
        for gene, sql_name in SQL_NAMES.items():
            value, effective = self.rows('SELECT CAST(value AS bigint),CAST(value_in_use AS bigint) FROM sys.configurations WHERE name=?', sql_name)[0]
            if value != effective: raise LabError(f'{sql_name} tiene un cambio pendiente; corregir antes de medir.')
            result[gene] = int(effective)
        affinity = self.rows('SELECT affinity_type_desc FROM sys.dm_os_sys_info')[0][0]
        if affinity != 'AUTO': raise LabError('La base debe comenzar con afinidad AUTO para permitir restauración inequívoca.')
        result['affinity'] = 'AUTO'
        validate_candidate(result, self.cfg, self.memory_mb)
        return result

    def snapshot_options(self):
        vals = {gene: int(self.rows('SELECT CAST(value_in_use AS bigint) FROM sys.configurations WHERE name=?', name)[0][0]) for gene, name in SQL_NAMES.items()}
        vals['advanced'] = int(self.rows("SELECT CAST(value_in_use AS int) FROM sys.configurations WHERE name='show advanced options'")[0][0])
        vals['affinity_type'] = self.rows('SELECT affinity_type_desc FROM sys.dm_os_sys_info')[0][0]
        vals['cpus'] = [int(x[0]) for x in self.rows("SELECT cpu_id FROM sys.dm_os_schedulers WHERE status='VISIBLE ONLINE' ORDER BY cpu_id")]
        return vals

    def apply(self, candidate):
        validate_candidate(candidate, self.cfg, self.memory_mb)
        valid_cpus = {int(x[0]) for x in self.rows('SELECT cpu_id FROM sys.dm_os_schedulers WHERE scheduler_id<1048576')}
        ids = self.cfg['search']['affinity_classes'][candidate['affinity']]
        if not set(ids) <= valid_cpus: raise LabError('La afinidad contiene CPU inexistentes en el servidor.')
        self.execute("EXEC sp_configure 'show advanced options',1; RECONFIGURE;")
        for gene, name in SQL_NAMES.items():
            self.execute('EXEC sp_configure ?,?; RECONFIGURE;', name, candidate[gene])
        self.execute('ALTER SERVER CONFIGURATION SET PROCESS AFFINITY CPU = ' + (','.join(map(str, ids)) if ids else 'AUTO') + ';')
        for gene, name in SQL_NAMES.items():
            effective = int(self.rows('SELECT CAST(value_in_use AS bigint) FROM sys.configurations WHERE name=?', name)[0][0])
            if effective != candidate[gene]: raise LabError(f'No se aplicó {name}.')

    def restore_options(self, saved):
        self.execute("EXEC sp_configure 'show advanced options',1; RECONFIGURE;")
        for gene, name in SQL_NAMES.items(): self.execute('EXEC sp_configure ?,?; RECONFIGURE;', name, saved[gene])
        affinity = 'AUTO' if saved['affinity_type'] == 'AUTO' else ','.join(map(str, saved['cpus']))
        if not affinity: raise LabError('No se puede restaurar la afinidad anterior.')
        self.execute('ALTER SERVER CONFIGURATION SET PROCESS AFFINITY CPU = ' + affinity + ';')
        self.execute("EXEC sp_configure 'show advanced options',?; RECONFIGURE;", saved['advanced'])

    def owns_database(self):
        if not self.rows('SELECT name FROM sys.databases WHERE name=?', DATABASE): return False
        tag = self.rows(f"SELECT CAST(value AS nvarchar(128)) FROM {checked_identifier(DATABASE)}.sys.extended_properties WHERE class=0 AND name='tesis_energy_lab'")
        if not tag or tag[0][0] != 'v1': raise LabError('La base existe pero no pertenece a este laboratorio.')
        return True

    def count(self):
        if not self.owns_database(): raise LabError('Todavía no hay una base de laboratorio.')
        return int(self.rows(f'SELECT COUNT_BIG(*) FROM {checked_identifier(DATABASE)}.dbo.usertable')[0][0])

    def create(self, reset=False):
        owned = self.owns_database()
        if owned:
            if not reset: raise LabError('La base ya existe. Para recrearla se necesita --reset-dataset explícito.')
            self.execute(f'ALTER DATABASE {checked_identifier(DATABASE)} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE {checked_identifier(DATABASE)};')
        self.execute(f'CREATE DATABASE {checked_identifier(DATABASE)};')
        fields = ','.join(f'field{i} varchar(100) NOT NULL' for i in range(10))
        self.execute(f"USE {checked_identifier(DATABASE)}; EXEC sys.sp_addextendedproperty @name=N'tesis_energy_lab',@value=N'v1'; CREATE TABLE dbo.usertable(YCSB_KEY varchar(255) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY CLUSTERED,{fields}); ALTER DATABASE {checked_identifier(DATABASE)} SET RECOVERY SIMPLE;")
        self.execute('USE master;')
        self.execute(f'USE {checked_identifier(DATABASE)}; ALTER DATABASE SCOPED CONFIGURATION SET DOP_FEEDBACK = OFF;')
        self.execute('USE master;')

    def backup(self):
        if not self.owns_database(): raise LabError('Base no administrada.')
        path = root_path(self.cfg, 'sql/backup/tesis_ycsb_inicial.bak')
        path.parent.mkdir(parents=True, exist_ok=True)
        self.execute(f'DECLARE @path nvarchar(4000)=?; BACKUP DATABASE {checked_identifier(DATABASE)} TO DISK=@path WITH INIT,COPY_ONLY,CHECKSUM,COMPRESSION;', str(path))
        info = {'schema_version': 1, 'database': DATABASE, 'records': self.count(), 'sql_version': self.version,
                'backup': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size,
                'mtime_ns': path.stat().st_mtime_ns,
                'used_mb': float(self.rows(f'SELECT SUM(used_page_count)*8./1024 FROM {checked_identifier(DATABASE)}.sys.dm_db_partition_stats')[0][0])}
        write_json(root_path(self.cfg, 'dataset.json'), info)
        return info

    def restore_database(self, dataset):
        if not self.owns_database(): raise LabError('Se necesita la base propia antes de restaurar.')
        path = root_path(self.cfg, 'sql/backup/tesis_ycsb_inicial.bak')
        if dataset['backup'] != str(path) or path.stat().st_size != dataset['bytes'] or path.stat().st_mtime_ns != dataset['mtime_ns']:
            raise LabError('La imagen inicial cambió. Crear y verificar un nuevo dataset.')
        self.execute(f'ALTER DATABASE {checked_identifier(DATABASE)} SET SINGLE_USER WITH ROLLBACK IMMEDIATE;')
        try:
            self.execute(f'DECLARE @path nvarchar(4000)=?; RESTORE DATABASE {checked_identifier(DATABASE)} FROM DISK=@path WITH REPLACE,CHECKSUM; ', str(path))
        finally:
            self.execute(f'ALTER DATABASE {checked_identifier(DATABASE)} SET MULTI_USER;')
        if self.count() != dataset['records']: raise LabError('La restauración no produjo el número de filas esperado.')

    def stabilize(self):
        """Wait for memory release after lowering the cap; don't require allocation to cap."""
        limit = int(self.rows("SELECT CAST(value_in_use AS bigint) FROM sys.configurations WHERE name='max server memory (MB)'")[0][0])
        deadline = time.monotonic() + self.cfg['limits']['stabilize_seconds_max']
        while True:
            total = self.rows("SELECT cntr_value/1024. FROM sys.dm_os_performance_counters WHERE counter_name='Total Server Memory (KB)'")[0][0]
            if total <= limit * 1.05: return
            if time.monotonic() >= deadline: raise LabError('La memoria no se liberó dentro del tiempo permitido.')
            time.sleep(2)

    def diagnostics(self):
        return {
            'memory': [list(x) for x in self.rows("SELECT RTRIM(counter_name),cntr_value FROM sys.dm_os_performance_counters WHERE counter_name IN ('Total Server Memory (KB)','Target Server Memory (KB)','Page reads/sec','Page writes/sec','SQL Compilations/sec')")],
            'waits': [list(x) for x in self.rows('SELECT wait_type,waiting_tasks_count,wait_time_ms FROM sys.dm_os_wait_stats WHERE waiting_tasks_count>0')],
            'plan_cache': [list(x) for x in self.rows('SELECT objtype,cacheobjtype,COUNT_BIG(*),SUM(CAST(size_in_bytes AS bigint)) FROM sys.dm_exec_cached_plans GROUP BY objtype,cacheobjtype')],
            'dops': [list(x) for x in self.rows('SELECT last_dop,COUNT_BIG(*) FROM sys.dm_exec_query_stats GROUP BY last_dop')],
            'schedulers': [list(x) for x in self.rows("SELECT scheduler_id,cpu_id,status FROM sys.dm_os_schedulers WHERE scheduler_id<1048576")],
            'cursors_at_snapshot': [list(x) for x in self.rows('SELECT session_id,cursor_id,properties FROM sys.dm_exec_cursors(0)')],
        }
