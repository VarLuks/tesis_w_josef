"""Calcula presupuestos. No instala software, conecta a SQL ni ejecuta benchmarks."""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Presupuesto:
    configuraciones: int
    workloads: int = 6
    repeticiones: int = 1
    metodos: int = 1
    semillas: int = 1
    minutos_corrida: float = 8.0
    fraccion_controles: float = 0.10

    def calcular(self) -> dict:
        counts = (self.configuraciones, self.workloads, self.repeticiones, self.metodos, self.semillas)
        if any(n < 1 for n in counts):
            raise ValueError('Los conteos deben ser positivos.')
        if not math.isfinite(self.minutos_corrida) or self.minutos_corrida <= 0:
            raise ValueError('La duración debe ser positiva y finita.')
        if not math.isfinite(self.fraccion_controles) or self.fraccion_controles < 0:
            raise ValueError('La fracción de controles debe ser no negativa y finita.')
        base = math.prod(counts)
        controles = math.ceil(base * self.fraccion_controles)
        total = base + controles
        horas = total * self.minutos_corrida / 60
        return {
            'supuestos': asdict(self), 'corridas_base': base,
            'corridas_control': controles, 'corridas_totales': total,
            'horas_maquina': round(horas, 4),
            'sesiones_3h_redondeadas': math.ceil(horas / 3),
        }


def escenarios_documentados() -> dict:
    confirmacion = Presupuesto(configuraciones=4, repeticiones=5).calcular()
    data = {
        'fecha': '2026-11-25',
        'tipo': 'planificacion_sin_ejecucion',
        'minutos_corrida_supuesto': 8,
        'advertencia': 'Estimaciones aritméticas; deben recalibrarse con el nuevo laboratorio.',
        'actividades': {
            'primer_piloto': Presupuesto(3, workloads=1, repeticiones=3, fraccion_controles=0).calcular(),
            'ofat_maximo': Presupuesto(12, repeticiones=3).calcular(),
            'busqueda_30': Presupuesto(30).calcular(),
            'busqueda_60': Presupuesto(60).calcular(),
            'confirmacion_comun': confirmacion,
        },
        'campanas': {},
        'exclusiones': ['instalacion', 'calibracion', 'ofat', 'complementarias', 'fallos'],
    }
    for name, config in {
        'demostracion': Presupuesto(30, metodos=2),
        'intermedia': Presupuesto(60, metodos=3),
        'tres_semillas': Presupuesto(60, metodos=3, semillas=3),
    }.items():
        search = config.calcular()
        total_h = search['horas_maquina'] + confirmacion['horas_maquina']
        reserve_h = total_h * 1.25
        data['campanas'][name] = {
            'busqueda': search, 'confirmacion': confirmacion,
            'horas_maquina': round(total_h, 4),
            'sesiones_3h_redondeadas': math.ceil(total_h / 3),
            'contingencia_fraccion': 0.25,
            'horas_con_contingencia': round(reserve_h, 4),
            'semanas_a_15h': round(reserve_h / 15, 4),
        }
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--configuraciones', type=int, default=60)
    parser.add_argument('--workloads', type=int, default=6)
    parser.add_argument('--repeticiones', type=int, default=1)
    parser.add_argument('--metodos', type=int, default=1)
    parser.add_argument('--semillas', type=int, default=1)
    parser.add_argument('--minutos-corrida', type=float, default=8)
    parser.add_argument('--fraccion-controles', type=float, default=.10)
    parser.add_argument('--escenarios-documentados', action='store_true')
    parser.add_argument('--salida', type=Path)
    args = parser.parse_args()
    try:
        result = escenarios_documentados() if args.escenarios_documentados else Presupuesto(
            args.configuraciones, args.workloads, args.repeticiones, args.metodos,
            args.semillas, args.minutos_corrida, args.fraccion_controles,
        ).calcular()
    except ValueError as error:
        parser.error(str(error))
    output = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(output, encoding='utf-8')
    else:
        print(output, end='')


if __name__ == '__main__':
    main()
