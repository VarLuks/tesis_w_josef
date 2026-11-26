# Planificación de la nueva etapa

El protocolo completo está en [documentación técnica](../../documentos/tecnica/protocolo_experimental_ycsb_codecarbon_evolutivo.md). El PDF se guarda en `entregables/documentos/`.

La PC actual será desarrollo. Otra PC física dedicada, con Windows Server y Desktop Experience, será el equipo de medición. Su inventario y su backend energético deben verificarse antes de fijar memoria, dataset y duración. Los números actuales del presupuesto son supuestos ajustables.

## Calculadora de tiempo

El script `estimar_tiempos.py` usa únicamente la biblioteca estándar de Python. No conecta a SQL Server ni ejecuta YCSB o CodeCarbon.

Desde la raíz del repositorio:

```powershell
python experimentos/planificacion/estimar_tiempos.py --configuraciones 60 --workloads 6 --metodos 1 --semillas 1 --minutos-corrida 8
```

Los escenarios publicados en `escenarios_2026-11-25.json` se recalculan con:

```powershell
python experimentos/planificacion/estimar_tiempos.py --escenarios-documentados
```

Las corridas de confirmación se suman por separado. No están incluidas instalación, calibración, caracterización ni pruebas complementarias.

## Primer paso en el servidor

Después de clonar [VarLuks/tesis_w_josef](https://github.com/VarLuks/tesis_w_josef) en el servidor, ejecutar desde su raíz:

```powershell
.\experimentos\scripts\inventariar_equipo.ps1
```

El inventario solo lee información del sistema y guarda un JSON en `experimentos/local/`, excluido de Git. No instala SQL Server, no modifica instancias y no ejecuta benchmarks. Tampoco confirma todavía el sensor energético. Se puede elegir otro archivo con `-Salida`.

En una actualización, `git pull --ff-only` sincroniza código. Las dependencias y bases requieren preparación local: los scripts ya están disponibles en la [guía operativa](../README.md). Una campaña debe guardar el commit utilizado y no actualizarlo durante su ejecución. Los escenarios de esta carpeta corresponden al presupuesto del protocolo, no a una medición de tiempos ni al presupuesto inicial de 24 propuestas de la implementación 0.1.
