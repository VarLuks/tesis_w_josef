from __future__ import annotations

import copy
import csv
import importlib.metadata
import math
import os
import platform
import random
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from .common import (GENES, REPO, LabError, digest, exclusive_lock, file_hash, git_commit,
                     read_json, require_execution, root_path, source_fingerprint, write_json)
from .energy import Energy
from .optimizer import Search, objective, validate_candidate
from .sqlserver import SqlServer
from . import ycsb


def now(): return datetime.now(timezone.utc).isoformat()


def env_identity(cfg):
    identity = {'node': platform.node(), 'platform': platform.platform(), 'python': platform.python_version(),
            'source_fingerprint': source_fingerprint(), 'commit': git_commit(),
            'config': {k: v for k, v in cfg.items() if not k.startswith('_')},
            'packages': {name: importlib.metadata.version(name) for name in ('codecarbon', 'pyodbc')} if cfg['profile'] == 'servidor' else {}}
    if cfg['profile'] == 'servidor':
        identity['odbc_driver'] = odbc_identity()
        for name in ('dataset.json','sensor.json','doctor.json','herramientas/instalacion.json'):
            path=root_path(cfg,name)
            identity[name]=file_hash(path) if path.exists() else None
        # doctor.json includes timestamps; its stable inventory is recorded separately below.
        identity.pop('doctor.json')
    return identity


def odbc_identity():
    if os.name != 'nt': return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\ODBC\ODBCINST.INI\ODBC Driver 18 for SQL Server') as key:
            path=winreg.QueryValueEx(key,'Driver')[0]
        return {'path':path,'sha256':file_hash(path)}
    except FileNotFoundError:
        return None


def dataset_info(cfg, verify_hash=False):
    info = read_json(root_path(cfg, 'dataset.json'))
    if verify_hash and file_hash(info['backup']) != info['sha256']:
        raise LabError('El hash del backup no coincide con el estado inicial.')
    if info['records'] != cfg['workload']['records']:
        raise LabError('recordcount del perfil no coincide con el dataset. No se regenerará automáticamente.')
    return info


def verify_sensor(cfg):
    report = read_json(root_path(cfg, 'sensor.json'))
    if report.get('config_energy') != cfg['energy'] or report.get('source') != source_fingerprint():
        raise LabError('La validación energética no corresponde al código o configuración actual; repetir sensor.')
    if report.get('node') != platform.node(): raise LabError('El sensor se verificó en otra máquina.')
    if cfg['energy']['require_hardware'] and not report['result']['hardware_cpu']:
        raise LabError('El sensor validado es estimado.')
    return report


def doctor(cfg):
    info = env_identity(cfg)
    info['profile'] = cfg['profile']
    if cfg['profile'] == 'servidor':
        with SqlServer(cfg) as sql:
            info['sql_version'] = sql.version
            info['odbc_version'] = sql.odbc_version
            info['memory_total_mb'] = sql.memory_mb
            info['baseline'] = sql.baseline()
            info['diagnostics'] = sql.diagnostics()
        root = Path(cfg['root'])
        for relative in ('herramientas/java/bin/java.exe', 'herramientas/jdbc-binding-sqlserver.jar', 'herramientas/auth'):
            if not (root / relative).exists(): raise LabError('Falta herramienta: ' + relative)
        verify_tools(cfg)
    else:
        info['notice'] = 'Desarrollo: validación de software y simulación; sin conexión a SQL ni medición energética.'
    write_json(root_path(cfg, 'doctor.json'), info)
    return info


def verify_tools(cfg):
    receipt=read_json(root_path(cfg,'herramientas/instalacion.json'))
    if receipt['lock_sha256']!=file_hash(REPO/'experimentos/configuracion/software.lock.json'):
        raise LabError('El manifiesto de herramientas no corresponde al lock del repositorio.')
    for relative,checksum in receipt['files'].items():
        if file_hash(root_path(cfg,'herramientas',relative))!=checksum:
            raise LabError('Cambió una herramienta instalada: '+relative)


def probe(cfg, execute):
    require_execution(execute)
    if cfg['profile'] != 'servidor': raise LabError('La verificación energética se realiza en el servidor.')
    with exclusive_lock(cfg['root']):
        directory = root_path(cfg, 'sensores', datetime.now().strftime('%Y%m%d_%H%M%S'))
        energy = Energy(cfg, directory)
        try:
            energy.setup(); energy.start()
            time.sleep(max(cfg['energy']['probe_seconds'], 3 * cfg['energy']['sample_seconds']))
            result = energy.stop()
        finally: energy.close()
        report = {'created': now(), 'node': platform.node(), 'config_energy': cfg['energy'],
                  'source': source_fingerprint(), 'result': result,
                  'interpretation': 'CPU por contador; RAM puede estar modelada.' if result['hardware_cpu'] else 'Estimación: no equivale a energía eléctrica medida.'}
        write_json(root_path(cfg, 'sensor.json'), report)
        return report


def create_dataset(cfg, execute, reset=False):
    require_execution(execute)
    if cfg['profile'] != 'servidor': raise LabError('Solo el servidor crea bases.')
    verify_sensor(cfg)
    verify_tools(cfg)
    with exclusive_lock(cfg['root']), SqlServer(cfg) as sql:
        if root_path(cfg, 'dataset.json').exists() and not reset:
            info = dataset_info(cfg, verify_hash=True)
            if sql.count() != info['records']: raise LabError('La base cambió. Usar la imagen inicial durante las corridas.')
            return info
        sql.create(reset=reset)
        loaded = ycsb.execute(cfg, root_path(cfg, 'carga', datetime.now().strftime('%Y%m%d_%H%M%S')),
                              'A', cfg['workload']['records'], cfg['workload']['records'], load=True)
        if sql.count() != cfg['workload']['records']: raise LabError('Carga SQL incompleta.')
        info = sql.backup()
        info['load'] = loaded
        write_json(root_path(cfg, 'dataset.json'), info)
        return info


def baseline_for(cfg, synthetic=False):
    if synthetic:
        return dict(max_degree_of_parallelism=2, cost_threshold_for_parallelism=25,
                    max_server_memory_mb=2048, optimize_for_ad_hoc_workloads=0,
                    cursor_threshold=-1, affinity='AUTO')
    with SqlServer(cfg) as sql: return sql.baseline()


def make_plan(cfg, kind, workloads, repetitions, synthetic=False):
    if not workloads or len(set(workloads)) != len(workloads) or not set(workloads) <= set(ycsb.MIXES):
        raise LabError('Workloads inválidos o repetidos.')
    if repetitions < 1: raise LabError('La cantidad de réplicas debe ser positiva.')
    baseline = baseline_for(cfg, synthetic)
    if not synthetic:
        with SqlServer(cfg) as sql:
            memory_mb=sql.memory_mb
    else: memory_mb=None
    cfg = dict(cfg, baseline=baseline)
    candidates = [baseline]
    if kind == 'ofat':
        for gene in cfg['search']['active_genes']:
            for value in cfg['search']['levels'][gene]:
                candidate = dict(baseline, **{gene: value})
                validate_candidate(candidate, cfg, memory_mb)
                if digest(candidate) not in {digest(c) for c in candidates}: candidates.append(candidate)
    elif kind != 'baseline': raise LabError('Tipo de plan desconocido.')
    tasks = []
    rng = random.Random(cfg['search']['seed'])
    for repetition in range(repetitions):
        block = [{'workload': w, 'repetition': repetition + 1, 'candidate': c, 'kind': 'measurement'} for c in candidates for w in workloads]
        rng.shuffle(block)
        tasks.extend(block)
    for i, task in enumerate(tasks): task['task_id'] = f'{i+1:05d}'
    return {'schema_version': 1, 'created': now(), 'synthetic': synthetic, 'kind': kind,
            'identity': env_identity(cfg), 'baseline': baseline, 'workloads': workloads, 'tasks': tasks}


def simulated_result(cfg, candidate, workload, repetition, directory):
    """Deliberately fictional surface, with interactions; never research evidence."""
    key = digest([candidate, workload, repetition, cfg['search']['seed']])
    rng = random.Random(key)
    ideal_mem = 2048 if workload in ('C', 'B', 'D') else 4096
    factor = 1 + .15 * abs(math.log2(candidate['max_server_memory_mb'] / ideal_mem))
    factor += .04 * abs(candidate['max_degree_of_parallelism'] - 2)
    factor += .02 * abs(candidate['max_degree_of_parallelism'] - 2) * abs(candidate['cost_threshold_for_parallelism'] - 25) / 25
    factor *= rng.uniform(.995, 1.005)
    e = (1 + list(ycsb.MIXES).index(workload) / 10) * factor
    result = {'synthetic': True, 'status': 'complete', 'workload': workload, 'repetition': repetition,
              'candidate': candidate, 'joules_per_operation': e,
              'throughput': 1000 / (1 + .01 * abs(candidate['max_degree_of_parallelism']-2)),
              'p95_us': {'SYNTHETIC_OPERATION': 500 * factor}, 'energy': {'backend': 'SIMULATED'},
              'warning': 'DATOS SINTÉTICOS. No proceden de SQL Server ni de CodeCarbon.'}
    write_json(directory / 'result.json', result)
    return result


def real_result(cfg, candidate, workload, repetition, directory, dataset, sql):
    validate_candidate(candidate, cfg, sql.memory_mb)
    sql.restore_database(dataset)
    sql.apply(candidate)
    sql.stabilize()
    before_warm = sql.count()
    warmup = ycsb.execute(cfg, directory / 'warmup', workload, before_warm, cfg['workload']['warmup_operations'])
    # A new JVM starts its insert sequence at the actual post-warmup record count.
    records = sql.count()
    before = sql.diagnostics()
    energy = Energy(cfg, directory / 'energia')
    try:
        energy.setup()
        if energy.backend != read_json(root_path(cfg, 'sensor.json'))['result']['backend']:
            raise LabError('Cambió el backend energético desde la verificación previa.')
        energy.start()
        operations=cfg['workload'].get('operations_by_workload',{}).get(workload,cfg['workload']['operations'])
        measured = ycsb.execute(cfg, directory / 'medicion', workload, records, operations)
        measured_energy = energy.stop()
    finally: energy.close()
    after = sql.diagnostics()
    n = measured['logical_operations']
    result = {'synthetic': False, 'status': 'complete', 'created': now(), 'workload': workload,
              'repetition': repetition, 'candidate': candidate, 'effective': sql.snapshot_options(),
              'joules_per_operation': measured_energy['joules'] / n,
              'throughput': n / measured_energy['duration_seconds'], 'p95_us': measured['p95_us'],
              'energy': measured_energy, 'ycsb': measured, 'warmup': warmup,
              'records_before_warmup': before_warm, 'records_at_measurement': records,
              'diagnostics_before': before, 'diagnostics_after': after,
              'protocol_stage': cfg['protocol']['stage'], 'sql_version': sql.version}
    write_json(directory / 'result.json', result)
    return result


class Session:
    def __init__(self, cfg, directory, synthetic):
        self.cfg, self.directory, self.synthetic = cfg, Path(directory), synthetic
        self.sql, self.saved, self.dataset, self.lock = None, None, None, None

    def __enter__(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        self.lock = exclusive_lock(self.cfg['root']); self.lock.__enter__()
        try:
            identity={'environment':env_identity(self.cfg),'synthetic':self.synthetic}
            context_path=self.directory/'campaign.json'
            if context_path.exists():
                if read_json(context_path)!=identity:raise LabError('La campaña ya existe con otro código, equipo, dataset o configuración.')
            else:write_json(context_path,identity)
            if not self.synthetic:
                if self.cfg['profile'] != 'servidor': raise LabError('Desarrollo solo permite simulación.')
                verify_sensor(self.cfg)
                verify_tools(self.cfg)
                self.dataset = dataset_info(self.cfg, verify_hash=True)
                if self.cfg['protocol']['stage'] != 'calibracion':
                    qualification=read_json(root_path(self.cfg,self.cfg['protocol']['qualification_file']))
                    expected={'source':source_fingerprint(),'dataset_sha256':self.dataset['sha256'],
                              'node':platform.node(),'workload':self.cfg['workload'],
                              'active_genes':self.cfg['search']['active_genes']}
                    evidence=qualification.get('evidence',{})
                    evidence_ok=bool(evidence) and all(isinstance(v,str) and v.strip() and 'PENDIENTE' not in v.upper() for v in evidence.values())
                    if not qualification.get('approved') or qualification.get('context')!=expected or not evidence_ok:
                        raise LabError('Falta calificación explícita y vigente del protocolo definitivo.')
                self.sql = SqlServer(self.cfg)
                if self.dataset['sql_version'] != self.sql.version: raise LabError('Cambió la versión SQL desde la carga.')
                self.saved = self.sql.snapshot_options()
            return self
        except BaseException:
            self.__exit__(*__import__('sys').exc_info()); raise

    def __exit__(self, *args):
        try:
            if self.sql:
                try:
                    if self.saved: self.sql.restore_options(self.saved)
                finally: self.sql.close()
        finally:
            if self.lock: self.lock.__exit__(*args)

    def run(self, task, retry_failed=False):
        directory = self.directory / task['task_id']
        directory.mkdir(parents=True, exist_ok=True)
        result_path = directory / 'result.json'
        task_hash = digest(task)
        if result_path.exists():
            prior = read_json(result_path)
            if prior.get('task_hash') != task_hash: raise LabError('El ID de tarea ya existe con otro contenido.')
            if prior['status'] == 'complete': return prior
            if not retry_failed: raise LabError('Hay una corrida fallida. Revisar su motivo y usar --retry-failed explícitamente.')
        attempt_dir = directory / f'intento_{len(list(directory.glob("intento_*")))+1:03d}'
        attempt_dir.mkdir()
        write_json(attempt_dir / 'task.json', task)
        write_json(directory / 'running.json', {'task_hash': task_hash, 'started': now()})
        try:
            if self.synthetic:
                result = simulated_result(self.cfg, task['candidate'], task['workload'], task['repetition'], attempt_dir)
            else:
                result = real_result(self.cfg, task['candidate'], task['workload'], task['repetition'], attempt_dir, self.dataset, self.sql)
        except BaseException as exc:
            failed = {'status': 'failed', 'synthetic': self.synthetic, 'task_hash': task_hash,
                      'error': type(exc).__name__ + ': ' + str(exc), 'attempt': str(attempt_dir), 'finished': now()}
            write_json(directory / 'result.json', failed)
            write_json(attempt_dir / 'failure.json', failed)
            raise
        result.update(task_hash=task_hash, task_id=task['task_id'], kind=task.get('kind', 'measurement'), attempt=str(attempt_dir))
        write_json(directory / 'result.json', result)
        return result

    def enough_time(self, task, deadline):
        existing=self.directory/task['task_id']/'result.json'
        if existing.exists() and read_json(existing).get('status')=='complete':return True
        if self.synthetic:return True
        reserve=3*self.cfg['workload']['timeout_seconds']+self.cfg['limits']['stabilize_seconds_max']+30
        return time.monotonic()+reserve <= deadline


def execute_plan(cfg, plan_file, execute=False, session_minutes=180, retry_failed=False):
    plan = read_json(plan_file)
    synthetic = plan['synthetic']
    if not synthetic: require_execution(execute)
    if digest(plan['identity']) != digest(env_identity(dict(cfg, baseline=plan['baseline']))):
        raise LabError('El entorno, configuración o código no coincide con el plan. Generar otro plan.')
    campaign = root_path(cfg, 'simulaciones' if synthetic else 'resultados', Path(plan_file).stem)
    deadline = time.monotonic() + session_minutes * 60
    complete = 0
    with Session(cfg, campaign, synthetic) as session:
        for task in plan['tasks']:
            if not session.enough_time(task,deadline):
                return {'status': 'paused', 'completed_this_session': complete, 'directory': str(campaign), 'reason': 'time_budget'}
            session.run(task, retry_failed=retry_failed); complete += 1
            print(f"{complete}/{len(plan['tasks'])} {task['workload']} réplica {task['repetition']}", flush=True)
    return {'status': 'complete', 'directory': str(campaign), 'tasks': len(plan['tasks'])}


def run_search(cfg, name, method, workloads, synthetic=False, execute=False, session_minutes=180, retry_failed=False):
    if not synthetic: require_execution(execute)
    if not workloads or len(set(workloads))!=len(workloads) or not set(workloads)<=set(ycsb.MIXES):raise LabError('Cobertura de workloads inválida.')
    if cfg['search']['repetitions']!=1:raise LabError('Esta versión busca con una réplica; confirmar usa el plan independiente de varias réplicas.')
    if cfg['search']['control_every']<1:raise LabError('control_every debe ser positivo.')
    if not name or any(ch not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for ch in name):
        raise LabError('Nombre de campaña inválido.')
    baseline = baseline_for(cfg, synthetic)
    cfg = dict(cfg, baseline=baseline)
    directory = root_path(cfg, 'simulaciones' if synthetic else 'resultados', name)
    directory.mkdir(parents=True, exist_ok=True)
    identity = env_identity(cfg)
    checkpoint = directory / 'search.json'
    state = read_json(checkpoint) if checkpoint.exists() else None
    if state and state['identity'] != identity: raise LabError('El checkpoint corresponde a otro entorno/código/configuración.')
    if state and state['workloads']!=workloads:raise LabError('El checkpoint tiene otra cobertura de workloads.')
    search = Search(cfg, baseline, method, state=state['optimizer'] if state else None)
    budget = cfg['search']['population'] + cfg['search']['offspring'] * cfg['search']['generations']
    start = time.monotonic()
    deadline=start+session_minutes*60
    with Session(cfg, directory, synthetic) as session:
        baselines = {}
        for workload in workloads:
            task={'task_id':'base_'+workload,'candidate':baseline,'workload':workload,'repetition':1,'kind':'baseline'}
            if not session.enough_time(task,deadline):return {'status':'paused','reason':'time_budget','directory':str(directory)}
            baselines[workload]=session.run(task,retry_failed)
        while len(search.history) < budget:
            # Replay due controls after an interruption; successful runs are reused.
            for index in range(cfg['search']['control_every'],len(search.history)+1,cfg['search']['control_every']):
                for workload in workloads:
                    task={'task_id':f'control{index:04d}_{workload}','candidate':baseline,'workload':workload,'repetition':index,'kind':'control'}
                    if not session.enough_time(task,deadline):return {'status':'paused','reason':'time_budget','directory':str(directory)}
                    session.run(task,retry_failed)
            candidate = state.get('pending') if state else None
            if candidate is None: candidate = search.ask()
            if candidate is None: break
            state = {'identity': identity, 'optimizer': search.state(), 'pending': candidate, 'workloads': workloads}
            write_json(checkpoint, state)
            index = len(search.history)
            observations = {}
            for workload in workloads:
                if candidate == baseline:
                    observations[workload] = baselines[workload]
                else:
                    task={'task_id':f'c{index:04d}_{workload}','candidate':candidate,'workload':workload,'repetition':1,'kind':'search'}
                    if not session.enough_time(task,deadline):return {'status':'paused','reason':'time_budget','directory':str(directory)}
                    observations[workload]=session.run(task,retry_failed)
            fitness = objective(observations, baselines, cfg)
            search.tell(candidate, fitness)
            state.update(optimizer=search.state(), pending=None)
            write_json(checkpoint, state)
            print(f'{method}: {len(search.history)}/{budget} score={fitness["score"]:.5f} factible={fitness["feasible"]}', flush=True)
    best = min(search.history, key=lambda item: (not item['fitness']['feasible'], len(item['fitness']['violations']), item['fitness']['score']))
    write_json(directory / 'recommendation.json', {'synthetic': synthetic, 'stage': 'search_requires_confirmation', 'best': best,
        'identity': identity, 'workloads': workloads, 'evaluations': len(search.history),
        'note': 'Recomendación experimental; necesita réplicas independientes. No se aplica como configuración permanente.'})
    return {'status': 'complete', 'evaluations': len(search.history), 'best': best, 'directory': str(directory)}


def summarize(cfg, directory):
    directory = Path(directory).resolve()
    allowed_roots = (Path(cfg['root']).resolve(), root_path(cfg, 'simulaciones'), root_path(cfg, 'resultados'))
    if not any(directory.is_relative_to(root) for root in allowed_roots):
        raise LabError('Analizar únicamente una campaña de las raíces configuradas.')
    rows = [read_json(p) for p in directory.glob('*/result.json')]
    valid = [row for row in rows if row['status'] == 'complete']
    if not valid: raise LabError('No hay corridas completas.')
    if len({x['synthetic'] for x in valid}) != 1: raise LabError('No se mezclan resultados sintéticos y reales.')
    output = directory / 'resumen.csv'
    fields = ['synthetic', 'task_id', 'kind', 'workload', 'repetition', 'joules_per_operation', 'throughput', 'candidate', 'p95_us']
    import json
    with output.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields); writer.writeheader()
        for row in valid:
            writer.writerow({key: json.dumps(row[key], sort_keys=True) if key in ('candidate', 'p95_us') else row.get(key) for key in fields})
    return {'csv': str(output), 'complete': len(valid), 'failed': len(rows)-len(valid), 'synthetic': valid[0]['synthetic'],
            'note': 'Exportación descriptiva. No afirma significancia ni ahorro confirmado.'}


def calibrate(cfg,name,workloads,execute,target_seconds=300):
    require_execution(execute)
    if cfg['profile']!='servidor':raise LabError('Calibrar tiempos de SQL requiere el servidor.')
    if not workloads or len(set(workloads))!=len(workloads) or not set(workloads)<=set(ycsb.MIXES):
        raise LabError('Cobertura de workloads inválida.')
    directory=root_path(cfg,'calibraciones',name)
    if directory.exists():raise LabError('La calibración ya existe. Usar otro nombre para preservar sus logs.')
    baseline=baseline_for(cfg)
    proposed={}
    with Session(cfg,directory,False) as session:
        for workload in workloads:
            session.sql.restore_database(session.dataset)
            session.sql.apply(baseline)
            ycsb.execute(cfg,directory/workload/'warmup',workload,session.sql.count(),cfg['workload']['warmup_operations'])
            result=ycsb.execute(cfg,directory/workload/'tiempo',workload,session.sql.count(),cfg['workload']['operations'])
            proposed[workload]=max(1000,math.ceil(cfg['workload']['operations']/result['wall_seconds']*target_seconds/1000)*1000)
    report={'type':'timing_calibration_without_energy','target_seconds':target_seconds,'proposed_operations_by_workload':proposed,
            'note':'Propuesta a verificar con repeticiones. No modifica los conteos de la configuración ni demuestra estabilidad.'}
    write_json(directory/'calibracion.json',report)
    return report
