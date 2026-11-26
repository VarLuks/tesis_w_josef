from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
INSTANCE = 'TESIS_ENERGIA'
DATABASE = 'tesis_ycsb_v1'
GENES = ('max_degree_of_parallelism', 'cost_threshold_for_parallelism',
         'max_server_memory_mb', 'optimize_for_ad_hoc_workloads', 'cursor_threshold', 'affinity')
SQL_NAMES = dict(zip(GENES[:5], ('max degree of parallelism', 'cost threshold for parallelism',
                               'max server memory (MB)', 'optimize for ad hoc workloads', 'cursor threshold')))


class LabError(RuntimeError):
    pass


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f'.{os.getpid()}.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    os.replace(temp, path)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def source_fingerprint():
    files = sorted((REPO / 'experimentos/tuner').glob('*.py'))
    files += sorted((REPO / 'experimentos/configuracion').glob('*.json'))
    files += sorted((REPO / 'experimentos/scripts').glob('*.py'))
    files += sorted((REPO / 'experimentos/scripts').glob('*.ps1'))
    files += [REPO/'experimentos/requirements.win.lock.txt', REPO/'experimentos/lab.ps1', REPO/'experimentos/preparar.ps1']
    files = [p for p in files if p.exists()]
    return digest({str(p.relative_to(REPO)): file_hash(p) for p in files})


def git_commit():
    p = subprocess.run(['git', '-C', str(REPO), 'rev-parse', '--verify', 'HEAD'], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else None


def checked_identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}', value):
        raise LabError('Identificador SQL inválido.')
    return '[' + value + ']'


def sql_literal(value):
    return "N'" + str(value).replace("'", "''") + "'"


def require_execution(execute):
    if not execute:
        raise LabError('Esta operación modifica el laboratorio o mide energía. Agregá -Ejecutar / --execute al comando elegido.')


def verify_root(root):
    root = Path(root).resolve()
    marker = root / 'tesis-energy-lab.json'
    if not marker.is_file() or read_json(marker).get('application') != 'tesis-energy-lab':
        raise LabError('Falta el marcador del laboratorio. Ejecutá preparar.ps1 para esta raíz.')
    return root


def load_config(path):
    cfg = read_json(path)
    if cfg.get('schema_version') != 1 or cfg.get('profile') not in ('desarrollo', 'servidor'):
        raise LabError('Configuración o perfil inválido.')
    cfg['root'] = str(verify_root(cfg['root']))
    if read_json(Path(cfg['root']) / 'tesis-energy-lab.json').get('profile') != cfg['profile']:
        raise LabError('La raíz pertenece a otro perfil.')
    cfg['_path'] = str(Path(path).resolve())
    if 'results_dir' in cfg:
        result_root = cfg['results_dir']
        if not isinstance(result_root, str) or not result_root.strip() or not Path(result_root).is_absolute():
            raise LabError('results_dir debe ser una ruta absoluta.')
        cfg['results_dir'] = str(Path(result_root).resolve())
    if cfg['sql']['instance'] != INSTANCE or cfg['sql']['database'] != DATABASE:
        raise LabError('El ejecutor solo administra TESIS_ENERGIA / tesis_ycsb_v1.')
    if cfg['sql'].get('host') != '127.0.0.1' or not 1024 <= cfg['sql']['port'] <= 65535:
        raise LabError('Se requiere conexión local por el puerto configurado.')
    for name in ('records', 'operations', 'warmup_operations', 'threads', 'timeout_seconds'):
        value = cfg['workload'][name]
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise LabError(f'workload.{name} debe ser un entero positivo.')
    if cfg['workload']['threads'] > 256:
        raise LabError('Concurrencia excesiva para este perfil.')
    overrides=cfg['workload'].get('operations_by_workload',{})
    if not set(overrides)<=set('ABCDEF') or any(isinstance(v,bool) or not isinstance(v,int) or v<1 for v in overrides.values()):
        raise LabError('operations_by_workload debe asignar conteos positivos a cargas A-F.')
    if cfg['workload']['field_count']!=10 or cfg['workload']['field_length']!=100:
        raise LabError('Esta versión del esquema requiere diez campos de cien bytes.')
    if cfg['protocol']['stage'] not in ('calibracion','definitivo'):raise LabError('Etapa de protocolo desconocida.')
    if not 0 < cfg['energy']['sample_seconds'] <= 60:
        raise LabError('Intervalo energético inválido.')
    if not 0 < cfg['limits']['throughput_ratio_min'] <= 1 or cfg['limits']['p95_ratio_max'] < 1:
        raise LabError('Restricciones de servicio inválidas.')
    if not 0 < cfg['limits']['memory_fraction_max'] <= .8:
        raise LabError('Fracción máxima de memoria inválida.')
    if not set(cfg['search']['active_genes']) <= set(GENES):
        raise LabError('Hay genes desconocidos.')
    return cfg


def root_path(cfg, *parts):
    root = Path(cfg['root']).resolve()
    # Campaign outputs can live separately from tools, datasets and the venv.
    if parts and parts[0] in ('simulaciones', 'resultados') and cfg.get('results_dir'):
        root = Path(cfg['results_dir']).resolve()
        parts = parts[1:]
    result = root.joinpath(*parts).resolve()
    if not result.is_relative_to(root):
        raise LabError('La ruta queda fuera del laboratorio.')
    return result


@contextlib.contextmanager
def exclusive_lock(root):
    lock = Path(root) / 'laboratorio.lock'
    with lock.open('a+b') as stream:
        stream.seek(0, 2)
        if stream.tell() == 0:
            stream.write(b'0'); stream.flush()
        stream.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise LabError('Otro proceso está usando el laboratorio.') from exc
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def run_process(args, log, timeout):
    """No shell. On timeout terminate the whole Windows process tree."""
    log = Path(log); log.parent.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
    with log.open('w', encoding='utf-8') as stream:
        child = subprocess.Popen([str(x) for x in args], stdout=stream, stderr=subprocess.STDOUT,
                                 shell=False, creationflags=flags, start_new_session=os.name != 'nt')
        try:
            code = child.wait(timeout=timeout)
        except BaseException:
            if child.poll() is None:
                if os.name == 'nt':
                    subprocess.run(['taskkill', '/PID', str(child.pid), '/T', '/F'], capture_output=True)
                else:
                    import signal
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=30)
            raise
    return code, time.perf_counter() - start


def finite_positive(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value) and value > 0
