# Datos y evidencias del laboratorio de SQL Server

Esta guía define qué recopilar para describir y reproducir el laboratorio y sustentar el documento oficial. Cada etapa se trabaja con un objetivo, una acción, una evidencia y una revisión. Los pasos ejecutables están en la [guía operativa](../../experimentos/README.md); los hechos recibidos se registran en la [bitácora](bitacora_laboratorio.md).

## Qué guardamos y dónde

| Registro | Contenido | Ubicación |
| --- | --- | --- |
| Bitácora y decisiones | Objetivos, hechos revisados, cambios, incidencias y pendientes. | `documentos/tecnica/bitacora_laboratorio.md`, versionada. |
| Documentación del método | Diseño, rangos justificados, hipótesis, alcance de medición y análisis previsto. | `documentos/tecnica/`, versionada. |
| Originales de evidencias | Inventarios, perfiles, logs, recibos, CSV y resultados sin editar. | Raíz local del laboratorio y `experimentos/local/`; excluidos de Git. |
| Corridas de desarrollo | Simulaciones con identificación explícita de datos ficticios. | `Desktop\Resultados` según el perfil actual. |
| Corridas del servidor | Tareas, intentos, propiedades YCSB, CSV/log energético y resultados. | `C:\TesisEnergia\resultados` por defecto, o `results_dir` configurado antes de la campaña. |
| Conjunto publicable | Datos seleccionados, documentados y con identificadores consistentes. | Una carpeta de entregables definida al preparar la publicación. |

Conservar el original y trabajar con copias para limpiar datos o preparar tablas. Un SHA-256 identifica el contenido de un archivo; no demuestra por sí solo que el instrumento sea exacto ni que se haya seguido el protocolo. Una transcripción de chat se identifica como transcripción y no sustituye al original.

No recopilar contraseñas, tokens, claves ni identificadores de sesión SSH. Los documentos públicos usan alias de equipo. Los perfiles y logs pueden incluir rutas y nombres de cuenta: se revisan antes de publicarlos. El registro persistente del proyecto son sus archivos y versiones, para poder continuar sin depender únicamente del historial de conversación.

## 1 Equipo y condiciones de la sesión

| Dato | Para qué sirve | Estado del registro |
| --- | --- | --- |
| Alias de equipo y condición física o virtual | Identificar dónde se midió y distinguir equipos. | SRV01 es físico, informado por el usuario. |
| CPU, núcleos, procesadores lógicos y RAM total | Dimensionar concurrencia, memoria y afinidad. | Inventario inicial recibido. |
| Discos, tipo, capacidad, espacio libre y ubicación de datos y logs | Interpretar E/S y tiempos de restauración. | Inventario inicial parcial; distribución SQL pendiente. |
| Windows, build, edición y PowerShell | Reproducir el entorno y compatibilidad. | Recibidos. |
| BIOS/firmware, controlador de almacenamiento, módulos RAM y mapa de CPU | Documentar características relevantes del caso estudiado. | Recopilación complementaria pendiente; registrar no disponible cuando no pueda obtenerse. |
| Plan de energía activo, alimentación de red o batería y políticas relevantes | Interpretar frecuencia, consumo y variabilidad. | Registrar antes de cada sesión real y cuando cambien. |
| Temperatura ambiente aproximada, ventilación, temperatura/frecuencia CPU si hay sensor disponible | Evaluar deriva térmica y posibles limitaciones de frecuencia. | Observación manual o herramienta identificada; no asumir que el inventario lo mide. |
| Aplicaciones activas, actualizaciones, copias y tareas de fondo | Investigar variación entre réplicas. | Registrar incidencias y mantener condiciones comparables. |
| Fecha, hora, zona horaria, reinicios y pausas | Ordenar eventos y alinear instrumentos. | Registrar UTC u offset y comprobar reloj del servidor. |

La frecuencia comercial del procesador y la frecuencia efectiva durante una prueba son datos diferentes. El inventario no identifica qué CPU lógicas comparten recursos físicos; el mapeo se revisa antes de estudiar afinidad.

## 2 Código y dependencias

Guardar commit completo, rama, cambios sin commit relevantes, perfil utilizado, fecha de preparación y salida de errores. Conservar versiones efectivas de Python, Java, YCSB, JDBC, DLL de autenticación, CodeCarbon, pyodbc y ODBC. Los manifiestos fijados indican lo solicitado; los recibos y diagnósticos permiten comprobar lo instalado.

Archivos principales: `software.lock.json`, `requirements.win.lock.txt`, `python.freeze.txt`, `herramientas/instalacion.json` y `doctor.json`. Conservar también hashes de instaladores y del binding JDBC parcheado. Un cambio de versión o código se registra como cambio de contexto; no se mezclan silenciosamente campañas anteriores y posteriores.

## 3 Instalación y configuración SQL

Recopilar edición, versión y compilación exacta del motor; instancia; resultado y logs de instalación; fecha de reinicio; cuenta de ejecución identificada localmente; y ubicación de archivos. Registrar collation, nivel de compatibilidad, recuperación, archivos de datos y log, tamaños, crecimiento y disposición de tempdb.

Guardar valores pedidos y efectivos de las seis variables candidatas, configuración de `show advanced options` y estado de afinidad. Documentar otras opciones que puedan influir, como DOP feedback, junto con cualquier hint o configuración de base que altere la ejecución.

No alcanza con que `sp_configure` acepte un valor: el análisis debe comprobar qué se aplicó y qué mecanismos utilizó la carga. `doctor` y los resultados ofrecen parte de estos datos; el inventario inicial no los acredita y la recopilación SQL completa se verificará durante la integración.

## 4 Mecanismo energético y alcance

| Dato | Evidencia que necesitamos |
| --- | --- |
| Mecanismo realmente seleccionado | Nombre del backend y log completo de CodeCarbon, no solamente el CSV. |
| Contador o modelo | Clasificar cada componente como medido, estimado o ausente. |
| Modo e intervalo | `tracking_mode`, `sample_seconds`, PUE, versiones y opciones que fuerzan modelos. |
| Prueba del sensor | `sensor.json`, CSV y log del sondeo, contador CPU avanzando y fecha/equipo/código coincidentes. |
| Validación bajo carga | Repeticiones, coherencia de las lecturas, duración y contraste con referencia externa si se dispone. |
| Instrumento externo | Modelo, resolución, exactitud declarada, cadencia, datos crudos, enchufe y alineación de tiempos. |
| Componentes cubiertos | Delimitar CPU/GPU/RAM y cualquier exclusión; distinguir componentes de consumo en el enchufe. |
| Unidades | kWh originales; conversión a J registrada como `kWh × 3.600.000`. |

El sondeo inicial solo demuestra el mecanismo detectado y una lectura preliminar. No certifica su exactitud. CodeCarbon documenta que hay estimaciones de respaldo y que no modela separadamente disco, red, pantalla y otros periféricos. Esto es relevante con el HDD de SRV01. [Metodología de CodeCarbon 3.3](https://docs.codecarbon.io/3.3/explanation/methodology/).

Para emisiones, registrar además país, fuente y fecha de intensidad de carbono y si es promedio o dato temporal. Una conclusión sobre energía no depende de escoger el factor de carbono que produzca una cifra menor.

## 5 Dataset y workloads

Guardar esquema, tipos, campos, tamaños, índice, collation de claves, orden de inserción, cantidad inicial de filas y tamaño utilizado de datos e índices. Conservar tiempo de carga, errores, tamaño del backup y SHA-256, versión SQL del backup y resultado de la restauración.

Por workload registrar las propiedades efectivas: mezcla de operaciones, distribución de solicitudes, `operationcount`, `recordcount`, hilos, campos leídos/actualizados, tamaño de valores, longitud de scans, autocommit, tamaño de lote, timeout y heap Java. Conservar `ycsb.properties` de cada intento.

La implementación actual utiliza A–F, diez campos de cien bytes, claves hashed, distribución latest en D y zipfian en las demás; E usa scans de hasta cien registros. F combina lectura y actualización con autocommit, sin garantizar atomicidad de la operación compuesta.

Registrar cantidad de filas después del calentamiento cuando haya inserciones. El tamaño definitivo debe justificarse con el comportamiento observado de memoria y E/S; la carga inicial de 100.000 filas comprueba integración.

## 6 Calibración y aplicabilidad de parámetros

Antes de fijar el protocolo registrar los tamaños probados, tiempos de restauración y calentamiento, conteos propuestos por `calibrar`, duraciones observadas, hilos y criterio utilizado para elegirlos. Comprobar que la ventana medida no esté dominada por inicio de JVM ni por una perturbación ajena.

Para cada variable documentar la hipótesis, el rango, la base, restricciones de recursos, condiciones mantenidas y mecanismo observado:

| Variable candidata | Evidencia a buscar |
| --- | --- |
| MAXDOP | Planes y ejecución paralela de consultas de la carga. |
| Umbral de paralelismo | Consultas y planes para los que cambiarlo puede intervenir en la elección del plan. |
| Memoria máxima | Uso efectivo, lecturas y presión del conjunto de datos activo. |
| Ad hoc | Entradas y reutilización de caché pertinentes al tipo de consultas enviadas. |
| Cursor threshold | Cursores del servidor y población susceptible de ser afectada. |
| Afinidad | Mapa de CPU, configuración efectiva y respuesta de rendimiento/energía. |

Separar las consultas auxiliares del ejecutor de las operaciones YCSB. Por ejemplo, los conteos de filas pueden alterar caché y aparecer en diagnósticos de paralelismo. Las instantáneas actuales no prueban por sí solas qué sucedió durante toda la ventana; esta influencia debe revisarse antes de calificar el protocolo definitivo.

## 7 Registro de cada evaluación

| Grupo | Datos que deben quedar asociados a la evaluación |
| --- | --- |
| Identidad | Campaña, equipo, commit, perfil, etapa, fecha y workload. |
| Configuración | ID de candidata, seis valores pedidos y efectivos, base de comparación. |
| Diseño | Réplica, intento, orden dentro del bloque, semilla de búsqueda y tipo: base, búsqueda, control o confirmación. |
| Trabajo | Operaciones previstas y correctas por tipo, filas, calentamiento, hilos y errores. |
| Tiempo | Inicio/fin de fases, duración medida, duración de YCSB y tiempos fuera de la medición. |
| Energía | CSV/log crudos, backend, energía por componente, energía total registrada y alcance. |
| Rendimiento | Throughput y latencias por tipo, incluidos p95; mantener unidades. |
| Diagnósticos | Memoria, esperas, E/S, caché, paralelismo, CPU y condiciones de la sesión, según instrumentos disponibles. |
| Integridad | Estado final, timeout/interrupción/error, logs, resultado y razón de cualquier exclusión. |

El ejecutor ya guarda una parte importante en `task.json`, `result.json`, propiedades YCSB, logs y diagnósticos. El registro de condiciones ambientales, fases completas, exactitud del instrumento y evidencia de mecanismos necesita recopilación complementaria. El CSV de resumen no reemplaza esos originales.

Un intento es una ejecución técnica de la misma tarea; una réplica es una nueva observación prevista en el diseño. `control0010` identifica un control después de diez propuestas, no diez réplicas. Una semilla del optimizador no fija por sí sola la secuencia exacta de operaciones YCSB; registrar los conteos realmente exportados y el orden de ejecución.

## 8 Cálculo e interpretación

La métrica principal es `J/op = energía registrada en J / operaciones lógicas correctas`. En F se evita sumar dos veces los componentes de read-modify-write; un scan cuenta como operación lógica y puede devolver varias filas. Una evaluación con errores no se considera un ahorro.

La ventana actual de energía incluye inicio y cierre de JVM y exportación. La carga inicial, restauración, calentamiento y optimizador quedan fuera. El throughput principal usa la duración de CodeCarbon; el throughput nativo YCSB puede usar otra frontera temporal. La p95 se conserva por tipo de operación y no se confunde con una media.

Los contadores SQL requieren interpretación según tipo y tiempo de muestreo. No se publica directamente `cntr_value` como tasa solo porque el nombre termina en `/sec`: esos valores pueden ser acumulativos y necesitan diferencias entre muestras e intervalo. Conservar muestras y semántica del contador. [Documentación de sys.dm_os_performance_counters](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-objects/sys-dm-os-performance-counters-transact-sql?view=sql-server-ver17).

Registrar tamaño de muestra, dispersión, intervalos de incertidumbre, comparación con la base y criterios establecidos antes de mirar el mejor resultado. Distinguir exploración de confirmación y conservar outliers con una explicación de cualquier descarte. Los criterios preliminares del código —throughput mínimo del 95 % y aumento máximo de p95 del 10 %— siguen siendo decisiones del protocolo; no son garantías universales.

La deriva se revisa con controles repetidos de la base y el contexto. El ejecutor actual los conserva, pero no invalida automáticamente la campaña. Si cambian código, dataset, sensor o condiciones relevantes, registrar el cambio y definir una campaña nueva en lugar de mezclar observaciones incompatibles.

## 9 Búsqueda y confirmación

Guardar algoritmo y versión, genes activos, niveles, restricciones, canonizaciones, semilla, población, estrategia de selección/cruce/mutación, presupuesto, controles, historial, propuestas pendientes y paradas. El algoritmo actual es un GA discreto de estado estacionario y la comparación implementada es búsqueda aleatoria.

Conservar presupuesto por método y por semilla, configuración elegida, desempeño por workload, criterios de factibilidad y resultados de confirmación independiente. La búsqueda actual compara configuraciones globales sobre A–F mediante cocientes normalizados por workload; las ponderaciones y su justificación deben explicitarse en el protocolo definitivo.

Para evaluar beneficio neto de un tuner, medir o estimar con alcance explícito el costo de buscar, restaurar, calentar y aplicar cambios, además del ahorro durante el uso. Esos costos no se obtienen automáticamente del J/op actual.

## 10 Material para el documento oficial

| Parte del documento | Evidencia de origen |
| --- | --- |
| Entorno experimental | Inventario, condiciones de sesión, versiones y configuración SQL. |
| Método de medición | Backend, alcance, contraste, intervalos, unidades y tratamiento de errores. |
| Selección de datos y cargas | Esquema, tamaños, mezclas y calibración. |
| Selección de variables | Hipótesis, rangos, mecanismos y pruebas exploratorias. |
| Diseño experimental | Bases, bloques, réplicas, controles, presupuesto y semillas. |
| Optimización | Implementación, objetivo, restricciones e historial. |
| Resultados | Datos reales crudos, procesamiento reproducible, incertidumbre y confirmación. |
| Limitaciones | Un equipo, HDD, variables inactivas, alcance energético y mediciones no disponibles. |

Los datos ficticios se usan para explicar y verificar software. Las afirmaciones sobre SQL, energía o ahorro se sustentan en mediciones reales y sus condiciones. Cada tabla o figura final debe poder rastrearse a archivos e identificadores de evaluaciones concretos.

## Ficha para cada paso que compartimos

```text
Hito y equipo:
Fecha/hora de inicio y fin, con zona u offset:
Commit y perfil utilizados:
Objetivo:
Comando ejecutado:
Mensaje final y código de salida si está disponible:
Archivos producidos y SHA-256 cuando se disponga:
Observaciones o errores:
Decisión y siguiente comprobación:
```

En cada intercambio se solicitará solamente la evidencia necesaria para el paso actual. Si algo no está medido o el archivo no se recibió, se registra pendiente; no se completa con una suposición.
