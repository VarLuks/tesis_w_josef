# Laboratorio reproducible: SQL Server, YCSB y energía

Implementación 0.1, 25 de noviembre de 2026. Este documento describe los scripts disponibles; el [protocolo técnico](../documentos/tecnica/protocolo_experimental_ycsb_codecarbon_evolutivo.md) explica el diseño experimental y la bibliografía. La integración real con SQL Server y el sensor queda pendiente de verificación en el servidor dedicado.

## Qué hace cada computadora

| Equipo | Trabajo | Datos que produce |
| --- | --- | --- |
| PC actual, perfil `Desarrollo` | Desarrollar, probar el software y simular búsquedas. No conecta a SQL. | Resultados explícitamente sintéticos. |
| PC física con Windows Server, perfil `Servidor` | Cargar datos, ejecutar YCSB, medir con CodeCarbon y evaluar las propuestas del optimizador. | Mediciones experimentales, después de verificar la integración y el sensor. |

Se comparte el código, pero memoria, afinidad, tamaño y concurrencia se calibran para el servidor. No se trata de hacer la misma prueba más exigente en un equipo. El algoritmo genético inicial no entrena una red: propone una configuración, el servidor la prueba, devuelve su costo energético y el algoritmo propone otra. Por simplicidad, optimizador y evaluador corren en el servidor. Colab no es necesario. Un modelo sustituto entrenado con mediciones reales sería una ampliación posterior.

## Archivos y versiones

- `preparar.ps1`: entorno Python aislado; en el servidor también Java, YCSB, JDBC y su DLL de autenticación.
- `scripts/instalar_instancia.ps1`: instala exclusivamente `TESIS_ENERGIA`, SQL Server 2025 Developer, con autenticación Windows y TCP en `127.0.0.1:14339`.
- `lab.ps1`: entrada común para diagnóstico, sensor, dataset, planes, corridas, optimización, confirmación y exportación.
- `tuner/`: ejecutor Python, adaptadores, métrica, búsqueda genética y búsqueda aleatoria.
- `tests/`: pruebas automatizadas de aislamiento, métricas, restauración, reanudación y contrato energético.
- `configuracion/base.json`: plantilla; `local/desarrollo.json` y `local/servidor.json` son perfiles locales ignorados por Git.
- `configuracion/software.lock.json` y `requirements.win.lock.txt`: versiones y SHA-256. Python 3.14.6 x64, Temurin 21.0.13.1+2, YCSB 0.17.0, JDBC 13.6.2, CodeCarbon 3.3.3 y pyodbc 5.5.0. Las dependencias Python transitivas también están fijadas.

El instalador verifica hashes y firmas de los instaladores de Python y ODBC. SQL requiere el medio completo de SQL Server 2025 Developer: registra el hash del `setup.exe` y la versión real del motor. Dos instalaciones de SQL solo se comparan después de verificar que usan la misma compilación; fijar el año no basta. Las actualizaciones de Windows, firmware, planes de energía y versiones de drivers se registran y se mantienen constantes durante cada campaña.

Si ODBC 18 ya existe, se conserva. `doctor` registra su versión efectiva y la identidad de campaña incluye el hash de su DLL: no se presupone que una instalación previa coincida con el MSI fijado. Revisar esa versión al preparar el servidor. No se actualizan drivers durante una campaña.

YCSB JDBC 0.17.0 divide las URL por punto y coma, lo que rompe propiedades de SQL Server. `instalar_herramientas.py` compila un parche mínimo sobre la fuente verificada y coloca ese JAR primero en el classpath; conserva hashes y fuente parcheada localmente. Las propiedades de conexión son `db.driver` y `db.url`. [Fuente oficial del binding](https://github.com/brianfrankcooper/YCSB/blob/0.17.0/jdbc/src/main/java/site/ycsb/db/JdbcDBClient.java).

## 1. Desarrollo, en esta PC

Desde la raíz del repositorio, en PowerShell 5.1 o 7:

En esta PC la raíz actual es `C:\Users\lucas\Desktop\Tesis`. Para abrirla en PowerShell: `Set-Location 'C:\Users\lucas\Desktop\Tesis'`. El acceso directo **Tesis (local)** del Escritorio visible apunta a esa carpeta; el contenido real queda fuera de OneDrive.

```powershell
.\experimentos\preparar.ps1 -Perfil Desarrollo -Ejecutar
.\experimentos\lab.ps1 -Perfil Desarrollo -Accion validar
.\experimentos\lab.ps1 -Perfil Desarrollo -Accion doctor
.\experimentos\lab.ps1 -Perfil Desarrollo -Accion simular -Metodo ga -Nombre demo_ga
.\experimentos\lab.ps1 -Perfil Desarrollo -Accion simular -Metodo aleatorio -Nombre demo_aleatorio
.\experimentos\lab.ps1 -Perfil Desarrollo -Accion confirmar -Nombre demo_confirmacion -Recomendaciones demo_ga,demo_aleatorio -Repeticiones 5
.\experimentos\lab.ps1 -Perfil Desarrollo -Accion ejecutar -Nombre demo_confirmacion
.\experimentos\lab.ps1 -Perfil Desarrollo -Accion analizar -Nombre demo_confirmacion
```

La preparación de desarrollo ya se ejecutó en esta PC. El entorno y las herramientas están fuera de OneDrive, en `%LOCALAPPDATA%\TesisEnergia\desarrollo`. Las corridas se guardan en `%USERPROFILE%\Desktop\Resultados`, cada una en una subcarpeta cuyo nombre es `-Nombre`. La ruta se configura mediante `results_dir` en `local/desarrollo.json`; si esa opción falta se usan las subcarpetas tradicionales `simulaciones`/`resultados` de la raíz del entorno. Los perfiles nuevos de desarrollo proponen el Escritorio local automáticamente. El servidor mantiene su ubicación predeterminada salvo configuración explícita.

El Escritorio visible está sincronizado con OneDrive, por eso contiene únicamente un acceso directo llamado **Resultados**. Los archivos reales permanecen en el Escritorio local. El enlace de compatibilidad en la ubicación antigua permite leer las rutas absolutas registradas en corridas anteriores.

```text
C:\Users\lucas\Desktop\Resultados\
  primera_prueba_lucas\
    campaign.json
    search.json
    recommendation.json
    resumen.csv
    base_A\ ... c0001_A\ ...   tareas e intentos de esa corrida
  otra_corrida\
    ...
```

La verificación inicial usó nombres `verificacion_v01_*`; usar nombres nuevos al cambiar el código o si ya existe una campaña de ejemplo. Las corridas anteriores conservan su identidad original; el cambio de scripts para admitir esta ruta no reescribe sus checkpoints. Las simulaciones activan cinco genes para ejercitar el algoritmo; su superficie energética es ficticia y no establece qué parámetros funcionan en SQL.

## 2. Preparar el servidor, donde falta SQL Server

Con Git instalado, clonar el repositorio fuera de OneDrive y entrar en la carpeta:

```powershell
git clone https://github.com/VarLuks/tesis_w_josef.git C:\Proyectos\Tesis
cd C:\Proyectos\Tesis
```

Si ya se clonó, usar `git pull --ff-only` desde esa carpeta entre campañas. Todos los comandos siguientes se ejecutan desde la raíz del proyecto. Los perfiles locales y las dependencias de la PC de desarrollo no se transfieren: se preparan para el servidor.

Primero inventariar y preparar las herramientas:

```powershell
.\experimentos\scripts\inventariar_equipo.ps1
.\experimentos\preparar.ps1 -Perfil Servidor -Ejecutar
```

La raíz de ejecución predeterminada es `C:\TesisEnergia`, con marcador de propiedad. La preparación propone niveles de memoria del 10, 20 y 40 % de la RAM, redondeados, con mínimo de 1 GB y tope de 16 GB; son puntos de partida para calibración. El límite configurable inicial es 50 % de RAM para dejar espacio al sistema, Java y el medidor. El servidor necesita al menos 4 GB para este perfil inicial; ese mínimo no demuestra que sea suficiente para la campaña definitiva.

Si una versión inicial del preparador mostró `SyntaxError` al consultar Python desde PowerShell 5.1, actualizar con `git pull --ff-only` y repetir la preparación. La consulta corregida usa entrada estándar y reutiliza el Python instalado en la raíz propia. Un fallo de esa consulta no debe interpretarse como una versión de Python incorrecta. El inventario y las descargas se conservan.

Descargar desde Microsoft el **medio completo** de SQL Server 2025 Developer y montarlo o extraerlo. El descargador pequeño no sirve como `-MedioSQL`. En PowerShell **como administrador**, con la misma cuenta Windows que ejecutará las pruebas, sustituir `D:\setup.exe` por la ruta real:

```powershell
.\experimentos\scripts\instalar_instancia.ps1 -MedioSQL 'D:\setup.exe' -Ejecutar -AceptoLicencia
.\experimentos\lab.ps1 -Perfil Servidor -Accion doctor
```

`-AceptoLicencia` expresa la decisión de aceptar las licencias de Microsoft. Developer se destina a desarrollo y pruebas. El script verifica firma y versión del instalador, instala el motor y ODBC 18 si falta, asigna permisos a las carpetas propias y reinicia exclusivamente el servicio nuevo. No instala SSMS ni abre puertos de red. Si aparece código 3010, completar el reinicio del servidor antes de medir. [Instalación oficial por terminal](https://learn.microsoft.com/en-us/sql/database-engine/install-windows/install-sql-server-from-the-command-prompt?view=sql-server-ver17).

Si hay una instalación parcial o una instancia del mismo nombre sin marcador, el instalador se detiene y conserva los archivos para investigar. No la elimina ni la adopta automáticamente. Las instancias `MSSQLSERVER` y `MSSQLSERVER01` quedan fuera de este laboratorio.

## 3. Verificar energía antes de cargar datos

```powershell
.\experimentos\lab.ps1 -Perfil Servidor -Accion sensor -Ejecutar
```

Guarda un sondeo de al menos 15 segundos, backend y logs. El valor inicial `energy.require_hardware=true` rechaza los modos estimados `cpu_load` y `constant`, y también rechaza un contador CPU que no avance. Que Windows Server esté instalado no garantiza acceso a un contador compatible. Si falla, revisar el log antes de continuar. Es posible explorar estimaciones con `require_hardware=false` explícitamente en el perfil local, pero esos datos deben presentarse como estimaciones.

El sondeo identifica el mecanismo; no calibra su exactitud contra un instrumento externo. Para afirmar consumo eléctrico de la PC completa hay que contrastar con un medidor físico y definir ese alcance. CodeCarbon en modo `machine` incluye los componentes que conoce del equipo, por lo que también incorpora Java/YCSB y otros procesos; la RAM puede estar modelada incluso con contador CPU. No representa necesariamente disco, fuente ni consumo total en el enchufe. Revisar también el país `PRY` antes de interpretar emisiones. [Metodología de CodeCarbon](https://docs.codecarbon.io/3.3/explanation/methodology/).

## 4. Dataset y duración: calibrar antes de la campaña

La configuración inicial de 100.000 filas es **solo una carga pequeña de integración**. Diez campos de cien bytes dan unos 100 MB de valores, además de claves y estructura. No es un tamaño definitivo justificado para detectar presión de memoria. El tamaño final se elige con la RAM, memoria SQL, páginas usadas, E/S y duración reales; un número universal de filas no garantiza fiabilidad.

```powershell
.\experimentos\lab.ps1 -Perfil Servidor -Accion crear-datos -Ejecutar
.\experimentos\lab.ps1 -Perfil Servidor -Accion calibrar -Nombre tiempos_iniciales -Ejecutar
```

`crear-datos` crea solo `tesis_ycsb_v1`, la etiqueta como propia, carga YCSB y guarda un backup con checksum y SHA-256. Si ya existe una base ajena con ese nombre se detiene. `calibrar` restaura ese estado para cada carga, calienta y estima cuántas operaciones durarían unos cinco minutos con la configuración base. No mide energía ni modifica los conteos automáticamente. Su resultado es `calibraciones\tiempos_iniciales\calibracion.json`.

Revisar esa propuesta y copiar los valores adecuados al objeto opcional `workload.operations_by_workload` del JSON local. Debe contener enteros positivos con claves A–F. Cada workload puede tener distinto número de operaciones; dentro de ese workload el número se mantiene igual para todas las configuraciones. Verificar la duración propuesta con varias corridas: E puede tardar mucho más que C. El calentamiento predeterminado de 2.000 operaciones y los dos hilos tampoco son parámetros definitivos.

Para ajustar los conteos comunes, por ejemplo al aumentar progresivamente el dataset:

```powershell
# Ejemplo de calibración; 1 millón tampoco es una recomendación final de tamaño.
.\experimentos\lab.ps1 -Perfil Servidor -Accion configurar -Registros 1000000 -Operaciones 100000 -Calentamiento 20000 -Hilos 4
.\experimentos\lab.ps1 -Perfil Servidor -Accion crear-datos -Ejecutar -RecrearDatos
```

`-RecrearDatos` destruye y recrea exclusivamente la base etiquetada de este laboratorio; hay que elegirlo al cambiar `records`. No ejecutar ese ejemplo durante una campaña. Si existe `operations_by_workload`, sus valores prevalecen sobre `-Operaciones`: revisarlos al recalibrar. Cada nuevo tamaño requiere nuevo backup, nueva calibración y nuevos nombres de campañas.

## 5. Primer experimento comprensible: memoria y workload C

```powershell
.\experimentos\lab.ps1 -Perfil Servidor -Accion planificar -Tipo ofat -Workloads C -Repeticiones 3 -Nombre memoria_c
.\experimentos\lab.ps1 -Perfil Servidor -Accion ejecutar -Nombre memoria_c -MinutosSesion 180 -Ejecutar
.\experimentos\lab.ps1 -Perfil Servidor -Accion analizar -Nombre memoria_c
```

El plan contiene la base y cada nivel de memoria distinto, con tres réplicas en bloques de orden aleatorio. Habitualmente son nueve corridas; la cantidad exacta figura al planificar. Solo memoria está activa inicialmente. El objetivo de esta etapa es ver el mecanismo y el ruido, no probar que todos los parámetros ahorran energía.

Antes de agregar genes a `search.active_genes`, registrar evidencia de aplicabilidad: planes con paralelismo para MAXDOP y su umbral; entradas pertinentes de caché para ad hoc; cursores afectados por cursor threshold; topología e IDs reales para afinidad. La afinidad se expresa con clases de CPU de `ALTER SERVER CONFIGURATION`, no con una máscara numérica antigua. La clase inicial es solamente `AUTO`; las clases adicionales deben declarar IDs reales en `affinity_classes`. Las consultas puntuales preparadas de YCSB pueden dejar varios de esos mecanismos inactivos. Los diagnósticos son instantáneas y no prueban por sí solos la ausencia o presencia durante toda la corrida.

## 6. Búsqueda genética y control aleatorio

Después de la caracterización, con rangos y genes pertinentes ya fijados:

```powershell
.\experimentos\lab.ps1 -Perfil Servidor -Accion optimizar -Metodo ga -Nombre ga_s1 -MinutosSesion 180 -Ejecutar
.\experimentos\lab.ps1 -Perfil Servidor -Accion optimizar -Metodo aleatorio -Nombre aleatorio_s1 -MinutosSesion 180 -Ejecutar
.\experimentos\lab.ps1 -Perfil Servidor -Accion confirmar -Nombre confirmacion_s1 -Recomendaciones ga_s1,aleatorio_s1 -Repeticiones 5
.\experimentos\lab.ps1 -Perfil Servidor -Accion ejecutar -Nombre confirmacion_s1 -MinutosSesion 180 -Ejecutar
.\experimentos\lab.ps1 -Perfil Servidor -Accion analizar -Nombre confirmacion_s1
```

Por defecto ambos métodos evalúan A–F y buscan **una configuración global**. El fitness es la media geométrica de los cocientes de J/op respecto de la base de cada workload. Exige throughput de al menos 95 % y p95 por tipo de operación de como máximo 110 % de su referencia, en cada carga. Se prioriza factibilidad. Los umbrales son decisiones del protocolo, no garantías universales de servicio.

El GA propio es discreto y de estado estacionario: ocho propuestas iniciales, selección por torneo entre élites, cruce uniforme, mutación de probabilidad 1/número de genes, 20 % de exploración aleatoria y archivo de configuraciones ya vistas. El presupuesto `population + offspring × generations` es 24 propuestas; `generations` es un multiplicador presupuestario, no una implementación generacional síncrona. Se canoniza el umbral cuando MAXDOP=1. No se implementan aún NSGA-II, SMAC, un modelo sustituto ni selección automática de workloads. Con un solo gen y tres niveles, el espacio se agota pronto: no aporta valor usar GA frente a enumerar los niveles.

La búsqueda usa una observación por configuración y carga; no confirma un ahorro. Cada diez propuestas se repite la base antes de seguir, y se conservan esas corridas para revisar deriva. Esta versión no invalida automáticamente una campaña por deriva. La confirmación vuelve a medir base y candidatos únicos con cinco réplicas independientes por carga. Para comparar algoritmos en la tesis hay que repetir campañas con varias semillas bajo el mismo presupuesto y analizar incertidumbre, no elegir el mejor intento aislado.

## Cómo se mide cada corrida

1. Restaurar el mismo backup, comprobar filas y aplicar las seis opciones efectivas.
2. Esperar la liberación de memoria si se redujo el límite; esto no demuestra estabilidad térmica ni de caché.
3. Ejecutar un calentamiento sin contabilizar su energía.
4. Contar filas tras el calentamiento, iniciar CodeCarbon y lanzar una nueva JVM con N operaciones fijas.
5. Detener CodeCarbon, validar el total de operaciones correctas y guardar métricas, configuración efectiva y diagnósticos.
6. Al terminar o fallar la sesión, intentar restaurar la configuración SQL anterior.

La ventana energética incluye inicio/cierre de JVM y exportación YCSB; throughput principal usa esa misma duración. La latencia p95 es la exportada por YCSB dentro de las llamadas, y no tiene idéntico alcance temporal. El calentamiento prepara SQL, pero no conserva el JIT de otra JVM. Se requiere una duración suficiente para que el arranque no domine. Restauración, carga, warmup y optimizador quedan fuera de J/op; sus tiempos y costos deben contabilizarse aparte para estimar el beneficio neto de tunear.

Las cargas son A: 50 % lectura/50 % actualización; B: 95/5; C: lectura; D: 95 % lectura de datos recientes/5 % inserción; E: 95 % scan/5 % inserción; F: 50 % lectura/50 % read-modify-write. Son proporciones probabilísticas, no conteos exactos por corrida. Un scan cuenta como una operación aunque devuelva varias filas. F cuenta una operación lógica compuesta, sin sumar dos veces sus componentes, y no garantiza atomicidad transaccional: JDBC trabaja con autocommit. `recordcount` se actualiza tras el warmup para que D/E continúen las inserciones sin colisiones; `insertstart` se mantiene en cero para no desplazar el rango de lecturas. [CoreWorkload oficial](https://github.com/brianfrankcooper/YCSB/blob/0.17.0/core/src/main/java/site/ycsb/workloads/CoreWorkload.java).

## Duración y reanudación

Suponiendo **ocho minutos totales por corrida** (medición más restauración, calentamiento y registro), nueve corridas iniciales ocupan unas 1,2 horas. Una búsqueda de 24 configuraciones sobre seis cargas, con controles en 10 y 20, ocupa 156 corridas: unas 20,8 horas. GA y aleatorio serían 41,6 horas. Confirmar base y hasta dos candidatos distintos con cinco réplicas añade 60–90 corridas, ocho a doce horas. Total ilustrativo: 49,6–53,6 horas, antes de instalación, calibración, fallos y varias semillas. No es un cronograma medido del servidor.

El límite por sesión es 180 minutos. Antes de una corrida real nueva se reserva conservadoramente `3 × timeout_seconds + stabilize_seconds_max + 30` segundos; por defecto unos 47 minutos. Puede detenerse con tiempo sin usar. Repetir exactamente el mismo comando para continuar: conserva RNG, propuesta pendiente y resultados completos. Una corrida fallida exige investigar el log y agregar `-ReintentarFallidas`; se preserva el intento anterior. Un cierre forzado, apagón o fallo de restauración puede dejar opciones aplicadas: ejecutar `doctor` y revisar antes de continuar. No hay reversión garantizada frente a un apagón.

Cambiar código, equipo, compilación SQL, sensor, dataset o configuración invalida el contexto de reanudación. Actualizar con `git pull --ff-only` **entre campañas**, nunca durante una. En el servidor usar una carpeta local sin sincronización ni otras tareas pesadas; mantener constantes plan de energía, actualizaciones y temperatura ambiental.

## Calificación y salidas

Inicialmente todo resultado real queda en etapa `calibracion`. Para pasar a `definitivo`, ejecutar `-Accion calificar`, completar en `C:\TesisEnergia\calificacion.json` referencias concretas a evidencias de estabilidad, mecanismos, validación energética y presión del dataset, y marcar `approved=true`. Después cambiar `protocol.stage` en el perfil. El gate comprueba contexto y campos completos; la evaluación científica de las evidencias sigue siendo responsabilidad del investigador. Un cambio de contexto exige nueva calificación.

```text
C:\TesisEnergia\
  .venv\                    entorno Python
  herramientas\             Java, YCSB, JDBC, fuente del parche y recibo de hashes
  descargas\                caché de artefactos verificados
  sql\                      datos, logs, tempdb y backup inicial
  doctor.json / sensor.json  diagnóstico y verificación del backend
  dataset.json               versión, tamaño y hash del estado inicial
  planes\                   tareas ordenadas y contexto congelado
  calibraciones\            propuestas de duración, sin energía
  resultados\               campañas reales y sus intentos
  simulaciones\             datos ficticios, separados
```

Cada intento conserva propiedades YCSB, salida Java, CSV/log de CodeCarbon y resultado JSON o fallo. `analizar` exporta un CSV descriptivo; todavía no calcula intervalos de confianza ni declara significancia. Los binarios, bases, perfiles y resultados locales quedan fuera de Git. Publicar resultados requiere seleccionar y documentar un conjunto de entregables; no copiar la raíz completa al repositorio.

## Alcance de la verificación disponible

En desarrollo pasaron 42 pruebas automatizadas, incluidas la separación entre salidas y herramientas, exportación CSV y contención de rutas. Se verificaron instalación con hashes, consistencia de dependencias, simulación de GA/aleatorio, 60 corridas sintéticas de confirmación y reanudación sin duplicar corridas. También se ejecutaron 1.000 operaciones de cada carga A–F con `BasicDB` (sin base real, con retardo artificial para resolver los percentiles) y se cargaron JDBC y su DLL x64 sin conectar a SQL. Los reportes de esa compatibilidad quedan en la raíz local, bajo `compatibilidad/`.

La validación final del instalador SQL, backup/restauración, permisos, JDBC contra la base y backend energético se realiza en el Windows Server físico. La primera ejecución debe ser la carga pequeña de integración de los pasos 2–4. Ningún resultado sintético respalda una conclusión energética.
