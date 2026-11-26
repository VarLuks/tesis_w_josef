from __future__ import annotations

import csv
import logging
import re
import time

from .common import LabError, finite_positive


class Energy:
    def __init__(self, cfg, directory):
        self.cfg, self.directory = cfg, directory
        self.tracker = None
        self.started = False
        self.backend = None
        self.handler = None

    def setup(self):
        from codecarbon import OfflineEmissionsTracker
        from codecarbon.external.hardware import CPU
        from importlib.metadata import version
        if version('codecarbon') != '3.3.3':
            raise LabError('Se requiere la versión fijada CodeCarbon 3.3.3.')
        self.directory.mkdir(parents=True, exist_ok=True)
        self.handler = logging.FileHandler(self.directory / 'codecarbon.log', encoding='utf-8')
        logging.getLogger('codecarbon').addHandler(self.handler)
        self.tracker = OfflineEmissionsTracker(
            country_iso_code=self.cfg['energy']['country_iso_code'],
            tracking_mode='machine', measure_power_secs=self.cfg['energy']['sample_seconds'],
            pue=1.0, save_to_file=True, save_to_api=False, output_dir=str(self.directory),
            output_file='emissions.csv', project_name='TesisEnergyLab', log_level='info',
            allow_multiple_runs=False,
        )
        # CodeCarbon 3.3.3 doesn't expose a stable public backend property.
        # Pin its version, record the actual internal mode plus the complete log.
        self.tracker._ensure_hardware_ready()
        cpu = next((x for x in self.tracker._hardware if isinstance(x, CPU)), None)
        self.backend = str(getattr(cpu, '_mode', getattr(cpu, 'mode', 'unknown')))
        text = (self.directory / 'codecarbon.log').read_text(encoding='utf-8')
        if self.backend in ('None', 'unknown'):
            matches = re.findall(r'CPU tracking mode[: ]+([\w_]+)', text, re.I)
            if matches: self.backend = matches[-1]
        if self.backend not in ('intel_rapl', 'windows_emi', 'intel_power_gadget', 'cpu_load', 'constant'):
            raise LabError('No se pudo identificar el backend de CPU. Ver codecarbon.log; no se acepta una etiqueta desconocida.')
        if self.cfg['energy']['require_hardware'] and self.backend not in ('intel_rapl', 'windows_emi', 'intel_power_gadget'):
            raise LabError(f'Backend {self.backend}: estimación, no contador. Revisar sensor; para explorar estimaciones configurar require_hardware=false explícitamente.')
        return self

    def start(self):
        self.tracker.start()
        if getattr(self.tracker, '_start_time', None) is None:
            raise LabError('CodeCarbon no inició el tracker; revisar bloqueo y logs.')
        self.started = True
        self.start_time = time.perf_counter()

    def stop(self):
        try:
            if not self.started: return None
            self.tracker.stop()
            wall_duration = time.perf_counter() - self.start_time
            self.started = False
            with (self.directory / 'emissions.csv').open(encoding='utf-8-sig', newline='') as stream:
                row = list(csv.DictReader(stream))[-1]
            duration=float(row['duration'])
            kwh = float(row['energy_consumed'])
            if not finite_positive(kwh) or not finite_positive(duration):
                raise LabError('Lectura de energía inválida o congelada.')
            if self.cfg['energy']['require_hardware'] and not finite_positive(float(row['cpu_energy'])):
                raise LabError('El contador de energía CPU no avanzó; RAM estimada no valida el sensor CPU.')
            return {'joules': kwh * 3600000, 'kwh': kwh, 'duration_seconds': duration, 'wall_duration_seconds':wall_duration,
                    'backend': self.backend, 'cpu_kwh': float(row['cpu_energy']),
                    'ram_kwh': float(row['ram_energy']), 'gpu_kwh': float(row['gpu_energy']),
                    'hardware_cpu': self.backend in ('intel_rapl', 'windows_emi', 'intel_power_gadget'),
                    'measurement_boundary': 'machine_components_including_java'}
        finally:
            self.close_logger()

    def close_logger(self):
        if self.handler:
            logging.getLogger('codecarbon').removeHandler(self.handler)
            self.handler.close(); self.handler = None

    def close(self):
        try:
            if self.started: self.stop()
        finally: self.close_logger()
