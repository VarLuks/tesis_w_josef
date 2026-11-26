from __future__ import annotations

import copy
import itertools
import math
import random
import statistics

from .common import GENES, LabError, digest, finite_positive


def validate_candidate(candidate, cfg, memory_total_mb=None):
    if set(candidate) != set(GENES): raise LabError('La configuración debe contener los seis genes.')
    for name in GENES[:5]:
        if isinstance(candidate[name], bool) or not isinstance(candidate[name], int):
            raise LabError(f'{name} debe ser entero.')
    ranges = {'max_degree_of_parallelism': (0, 32767), 'cost_threshold_for_parallelism': (0, 32767),
              'max_server_memory_mb': (128, 2147483647), 'optimize_for_ad_hoc_workloads': (0, 1),
              'cursor_threshold': (-1, 2147483647)}
    if any(not lo <= candidate[key] <= hi for key, (lo, hi) in ranges.items()):
        raise LabError('Valor de parámetro fuera de límites.')
    classes = cfg['search']['affinity_classes']
    if candidate['affinity'] not in classes: raise LabError('Clase de afinidad desconocida.')
    cpus = classes[candidate['affinity']]
    if any(isinstance(x, bool) or not isinstance(x, int) or x < 0 for x in cpus) or len(cpus) != len(set(cpus)):
        raise LabError('Lista de CPU inválida.')
    if candidate['affinity'] != 'AUTO' and not cpus: raise LabError('La afinidad explícita requiere IDs de CPU.')
    if cpus and candidate['max_degree_of_parallelism'] > len(cpus): raise LabError('MAXDOP supera las CPU seleccionadas.')
    if memory_total_mb and candidate['max_server_memory_mb'] > memory_total_mb * cfg['limits']['memory_fraction_max']:
        raise LabError('La memoria excede el presupuesto permitido para este equipo.')
    return candidate


def normalize(candidate, cfg):
    result = copy.deepcopy(candidate)
    if result['max_degree_of_parallelism'] == 1:
        result['cost_threshold_for_parallelism'] = cfg.get('baseline', {}).get('cost_threshold_for_parallelism', 25)
    cpus = cfg['search']['affinity_classes'][result['affinity']]
    if cpus and result['max_degree_of_parallelism'] > len(cpus):
        result['max_degree_of_parallelism'] = len(cpus)
    return validate_candidate(result, cfg)


def objective(results, baseline, cfg):
    """Ratios are within workload, p95 within operation type, feasibility first."""
    if set(results) != set(baseline) or not results: raise LabError('Cobertura de workloads incompleta.')
    ratios, violations = [], []
    for workload in sorted(results):
        current, reference = results[workload], baseline[workload]
        for row in (current, reference):
            if row.get('status') != 'complete' or not finite_positive(row.get('joules_per_operation')) or not finite_positive(row.get('throughput')):
                raise LabError('El fitness requiere corridas válidas y completas.')
        ratios.append(current['joules_per_operation'] / reference['joules_per_operation'])
        tr = current['throughput'] / reference['throughput']
        if tr < cfg['limits']['throughput_ratio_min']:
            violations.append({'workload': workload, 'metric': 'throughput', 'ratio': tr})
        if set(current['p95_us']) != set(reference['p95_us']): raise LabError('Tipos de operación no comparables.')
        for operation, latency in current['p95_us'].items():
            if not finite_positive(latency) or not finite_positive(reference['p95_us'][operation]):
                raise LabError('Latencia no válida.')
            ratio = latency / reference['p95_us'][operation]
            if ratio > cfg['limits']['p95_ratio_max']:
                violations.append({'workload': workload, 'metric': 'p95_' + operation, 'ratio': ratio})
    return {'score': math.exp(sum(math.log(r) for r in ratios) / len(ratios)),
            'feasible': not violations, 'violations': violations}


def rank(record):
    fitness = record['fitness']
    return (not fitness['feasible'], len(fitness['violations']), fitness['score'])


class Search:
    """Small mixed categorical GA. Fully serializable state, no model training."""
    def __init__(self, cfg, baseline, method='ga', state=None):
        if method not in ('ga', 'aleatorio'): raise LabError('Método desconocido.')
        self.cfg, self.baseline, self.method = cfg, baseline, method
        self.rng = random.Random(cfg['search']['seed'])
        self.history, self.seen = [], set()
        self.population = cfg['search']['population']
        self.offspring = cfg['search']['offspring']
        if self.population < 2 or self.offspring < 1: raise LabError('Población o descendencia inválida.')
        if not cfg['search']['active_genes']: raise LabError('No hay genes activos.')
        if state:
            if state['method'] != method: raise LabError('El checkpoint pertenece a otro método.')
            self.history = state['history']
            self.seen = {digest(x['candidate']) for x in self.history}
            def tuples(x): return tuple(tuples(a) if isinstance(a, list) else a for a in x)
            self.rng.setstate(tuples(state['rng']))

    def random_candidate(self):
        candidate = self.baseline.copy()
        for gene in self.cfg['search']['active_genes']:
            candidate[gene] = self.rng.choice(self.cfg['search']['levels'][gene])
        return normalize(candidate, self.cfg)

    def ask(self):
        if not self.history: return normalize(self.baseline, self.cfg)
        elite = sorted(self.history, key=rank)[:self.population]
        for _ in range(500):
            if self.method == 'aleatorio' or len(self.history) < self.population or self.rng.random() < .2:
                candidate = self.random_candidate()
            else:
                def tournament(): return min(self.rng.sample(elite, min(2, len(elite))), key=rank)['candidate']
                p1, p2 = tournament(), tournament()
                candidate = self.baseline.copy()
                active = self.cfg['search']['active_genes']
                for gene in active:
                    candidate[gene] = self.rng.choice((p1[gene], p2[gene]))
                    if self.rng.random() < 1 / len(active):
                        candidate[gene] = self.rng.choice(self.cfg['search']['levels'][gene])
                candidate = normalize(candidate, self.cfg)
            if digest(candidate) not in self.seen: return candidate
        # Deterministic finite-space fallback avoids endless duplicate loops.
        active = self.cfg['search']['active_genes']
        for values in itertools.product(*(self.cfg['search']['levels'][g] for g in active)):
            candidate = normalize(dict(self.baseline, **dict(zip(active, values))), self.cfg)
            if digest(candidate) not in self.seen: return candidate
        return None

    def tell(self, candidate, fitness):
        key = digest(candidate)
        if key in self.seen: raise LabError('Evaluación duplicada en el historial de búsqueda.')
        self.history.append({'candidate': candidate, 'fitness': fitness})
        self.seen.add(key)

    def state(self):
        return {'method': self.method, 'history': self.history, 'rng': self.rng.getstate()}
