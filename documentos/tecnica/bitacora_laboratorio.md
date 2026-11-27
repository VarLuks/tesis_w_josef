# Bitácora del laboratorio de eficiencia energética

Lucas Vargas y José Ramirez — Universidad Nacional de Asunción.

Actualizada el 27 de noviembre de 2026. Esta bitácora registra hechos observados, decisiones propuestas y evidencia pendiente del laboratorio real. Se utiliza junto con el [protocolo experimental](protocolo_experimental_ycsb_codecarbon_evolutivo.md), la [guía operativa](../../experimentos/README.md) y el [registro de datos necesarios](guia_recopilacion_evidencias.md). El informe oficial se redactará a partir de estos registros y sus archivos de evidencia.

## Estado actual

| Hito | Estado | Evidencia y alcance |
| --- | --- | --- |
| Código y documentación iniciales en GitHub | Confirmado | Rama `main`, commit inicial `115cd5dd5342fd1c99e0bc91a96ecd4594237925`. |
| Pruebas del software y simulación en desarrollo | Antecedente de validación del software | Se verificaron 42 pruebas y una simulación A–F. No son mediciones de SQL ni de energía. Las carpetas históricas de simulación no estaban presentes en `Desktop\Resultados` en la revisión actual; no se regeneraron ni se utilizan como evidencia experimental. |
| Inventario del servidor físico SRV01 | Reportado y revisado | E001. JSON generado en el servidor y contenido pegado por el usuario. El archivo original permanece en ese equipo. |
| Preparación de dependencias en SRV01 | Completada según salida reportada | E002, intento 02. Se recibieron los mensajes de instalación, consistencia y finalización. Los archivos originales del perfil y manifiesto siguen pendientes de inspección. |
| Identificación del mecanismo energético de SRV01 | E003 rechazado; consulta EMI directa negativa | La salida reporta CPU `cpu_load` y referencia genérica de 8 W. La consulta posterior devolvió `[]` y `False`; no se encontró una vía EMI utilizable en esa configuración. |
| Instrumento externo | No disponible; compra en evaluación | El usuario respondió que no tiene medidor y después consultó por comprar uno de pared. No se eligió modelo. |
| Alternativa DEV01 | Detección preliminar local favorable | En la PC de desarrollo, la consulta directa de CodeCarbon detectó seis interfaces EMI y lecturas CPU accesibles. Falta comprobar avance, alcance y exactitud; no se cambió el equipo del experimento. |
| Instalación de SQL Server | Pendiente | En E001 no hay instancias ni servicios SQL. |
| Dataset, calibración y mediciones reales | Pendiente | No existen resultados reales recibidos del nuevo servidor. |

## E001 Inventario inicial de SRV01

**Origen:** salida de `inventariar_equipo.ps1` compartida por el usuario el 27 de noviembre de 2026. El script registra `fecha_utc=2026-11-27T20:05:33.3657467Z`. La revisión se hizo a partir de esa transcripción; no se inspeccionó el servidor directamente.

| Dato | Valor reportado |
| --- | --- |
| Equipo | PC física dedicada, identificada como SRV01 en la documentación. |
| Sistema | Microsoft Windows Server 2025 Standard Evaluation, 64 bits. |
| Versión y build del sistema | `10.0.26100`, build `26100`. |
| PowerShell | `5.1.26100.33822`. |
| CPU | AMD A9-9425 RADEON R5, nombre comercial con `2C+3G`. |
| Núcleos / procesadores lógicos reportados | 2 / 2. |
| RAM reportada | 8.018.845.696 bytes, equivalentes a 7,468 GiB. No se interpretan como memoria libre. |
| Disco | WDC WD5000LPCX-24VHAT0, HDD, 500.107.862.016 bytes. |
| Volumen C | NTFS, 498.939.719.680 bytes. |
| Espacio libre de C | 469.755.342.848 bytes al inventariar; aproximadamente 469,76 GB decimales. |
| Instancias y servicios SQL | Listas vacías. |
| Git | Disponible; el inventario registra el commit `115cd5dd5342fd1c99e0bc91a96ecd4594237925`. |
| Python | El comando apunta al alias de `WindowsApps`; no confirma una instalación funcional. |
| Java / sqlcmd | No encontrados en PATH. Esto no comprueba por sí solo toda instalación posible. |
| Mecanismo energético / mapa SMT | Pendientes de verificación. |

Se conserva una **transcripción estructurada** bajo `experimentos/local/evidencias/SRV01/inventario_reportado_2026-11-27.json`, ignorada por Git. Sus metadatos señalan expresamente que no es el archivo original. El nombre exacto y SHA-256 del original están pendientes; un hash calculado sobre la transcripción no demostraría igualdad con el original.

**Incidencia de ejecución:** al invocar directamente el `.ps1` en la terminal SSH no apareció una salida útil. El usuario confirmó que el inventario se guardó tras invocarlo explícitamente con `powershell.exe -File`. Para los próximos comandos se conserva ese formato. Los caracteres extraños de la transcripción se consideran una incidencia de codificación; se deben conservar los JSON originales en UTF-8.

## Decisiones provisionales tras E001

| Propuesta | Justificación | Condición pendiente |
| --- | --- | --- |
| Empezar con una carga pequeña de integración | Comprobar conexión, esquema, errores y restauración antes de una campaña larga. | Preparar dependencias, identificar el mecanismo energético e instalar SQL. |
| Estudiar MAXDOP 1 y 2 | El inventario reporta dos CPU lógicas. | Verificar CPU visibles para SQL y paralelismo de las consultas de interés. |
| Explorar memoria SQL de 1024, 2048 y 3072 MB | Puntos iniciales que dejan recursos para Windows, Java y medición. | No se han aplicado; el preparador actual genera otros niveles automáticamente según RAM. Antes del piloto se revisarán y se fijará una base coherente. |
| Afinidad AUTO inicialmente | Evitar introducir otra variable antes de identificar topología y carga. | Definir clases de CPU únicamente si se justifica estudiar afinidad. |
| Comprobar energía antes de una campaña | El inventario no acredita contadores compatibles. | Sondeo del servidor y validación del alcance; el HDD no queda cubierto como consumo independiente por CodeCarbon. |

Ninguna de estas propuestas prueba un ahorro ni fija todavía el diseño definitivo. El HDD es parte del sistema estudiado: se registrarán sus efectos sobre tiempos y E/S, y se delimitará qué energía puede observarse.

## E002 Preparación del entorno

**Objetivo:** instalar las dependencias fijadas y generar el perfil local del servidor. Este paso no instala SQL Server ni ejecuta benchmarks.

Desde la sesión SSH que mostró un prompt de CMD:

```cmd
powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "C:\Proyectos\Tesis\experimentos\preparar.ps1" -Perfil Servidor -Ejecutar
```

Recopilar la salida final completa, cualquier error y, si es posible, hora de inicio y fin. Si termina bien, conservar en el servidor:

- `C:\Proyectos\Tesis\experimentos\local\servidor.json`.
- `C:\TesisEnergia\python.freeze.txt`.
- `C:\TesisEnergia\herramientas\instalacion.json` y las fuentes del parche JDBC allí guardadas.
- El commit del proyecto realmente utilizado en ese momento.

El mensaje esperado es `Perfil preparado. Configuracion local: ...\servidor.json`. Ese mensaje se contrastará con los archivos; no constituye una validación de energía ni de SQL. Si el proceso ya está ejecutándose, se conserva esa ejecución y su salida; no se lanza una segunda preparación en paralelo.

### Primer intento y corrección de compatibilidad

El 27 de noviembre de 2026 el usuario reportó que la comprobación de versión falló en la línea 59 del preparador con `SyntaxError`. El código recibido por Python había perdido las comillas de `"|"` y `"P"`; por eso el mensaje posterior sobre la versión requerida no demostraba una versión incorrecta. La hora exacta y el commit ejecutado de ese intento no se recibieron.

Se reprodujo el error ejecutando el preparador real, perfil Desarrollo, con Windows PowerShell 5.1 en la PC de desarrollo: salida 1 y el mismo código sin comillas. La corrección envía las consultas Python por entrada estándar en lugar de argumentos `-c`, conserva el chequeo exacto de versión/x64 y distingue un fallo de consulta de una versión no admitida. Además reutiliza el Python ubicado en la raíz administrada si ya existe.

La misma preparación de desarrollo, con las dependencias ya instaladas, terminó después con salida 0, `Python confirmado: 3.14.6|64`, `No broken requirements found` y `Perfil preparado`. No se instaló SQL ni se midió energía. Esta validación confirmó la corrección del intercambio PowerShell/Python en desarrollo; el reintento del servidor se registra a continuación.

Se indicó obtener la corrección con `git pull --ff-only` desde `C:\Proyectos\Tesis` y repetir el comando anterior, conservando raíz y descargas. La transcripción local del fallo está bajo `experimentos/local/evidencias/SRV01/E002_error_python_ps51_2026-11-27.json`.

### Segundo intento reportado como preparado

El usuario compartió la salida final satisfactoria el 27 de noviembre de 2026. La lista reporta 40 paquetes instalados y coincide, normalizando los nombres, con las versiones de `requirements.win.lock.txt`. Incluye CodeCarbon 3.3.3 y pyodbc 5.5.0. Se recibió `No broken requirements found.`, que informa consistencia de dependencias; no valida el sensor ni la conexión SQL.

La salida también reporta los cinco artefactos verificados: Temurin 21.0.13.1+2, YCSB JDBC 0.17.0, driver JDBC 13.6.2, archivo de autenticación nativa y fuente `JdbcDBClient.java`. La compilación del parche terminó con cuatro advertencias relativas a `-source 8`/`-target 8` y bootstrap classpath; el instalador continuó hasta generar el recibo. No se interpretan como errores de compilación.

| Evidencia reportada | Resultado |
| --- | --- |
| Dependencias Python | Instaladas, comprobación de consistencia sin problemas reportados. |
| Herramientas portables | Instaladas; manifiesto en `C:\TesisEnergia\herramientas\instalacion.json`. |
| Perfil del servidor | Preparado en `C:\Proyectos\Tesis\experimentos\local\servidor.json`. |
| Estado de E002 | Preparación completada según la salida compartida. |
| Evidencia pendiente | Originales de manifiesto, perfil y freeze; hora de inicio/fin y commit efectivo de este intento. La corrección de referencia es `a794fe1`, pero el commit del servidor no se recibió de nuevo. |

Se conservan por separado `E002_intento_02_salida_reportada_2026-11-27.txt` y `E002_intento_02_preparado_2026-11-27.json` bajo la carpeta local de evidencias de SRV01, excluida de Git. Son registros del mensaje, no copias verificadas de los archivos originales del servidor.

## E003 Identificación del mecanismo energético

**Objetivo:** identificar el backend de CPU que CodeCarbon logra utilizar en SRV01 y comprobar una lectura preliminar. Este paso es independiente de la instalación SQL, por lo que se hace antes de descargar e instalar el motor.

Desde la misma sesión SSH:

```cmd
powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "C:\Proyectos\Tesis\experimentos\lab.ps1" -Perfil Servidor -Accion sensor -Ejecutar
```

El sondeo espera como mínimo 15 segundos una vez iniciado el tracker; la inicialización puede agregar tiempo. Mantener el equipo sin otras tareas pesadas durante este paso y conservar toda la salida, incluidos avisos. El perfil inicial exige contador hardware de CPU: si se detecta `cpu_load` o `constant`, se detiene y se registra ese diagnóstico para decidir cómo medir. No se cambia el requisito para presentar estimaciones como mediciones hardware.

Si termina bien, conservar `C:\TesisEnergia\sensor.json` y la carpeta recién creada bajo `C:\TesisEnergia\sensores`, con `codecarbon.log` y `emissions.csv`. Revisar backend, `hardware_cpu`, duración, energía CPU/RAM/GPU, energía total, intervalo y coincidencia de equipo/código. Si falla, conservar el log de la carpeta del sondeo y el error final aunque no exista `sensor.json`.

Una lectura positiva y un backend reconocido no certifican exactitud ni consumo en el enchufe. Después se revisarán comportamiento bajo carga, repetibilidad, alcance y referencia externa si se dispone.

### Resultado reportado del primer sondeo de SRV01

El usuario compartió una ejecución que terminó con código 2 y `LabError: Backend cpu_load`. La carpeta reportada es `C:\TesisEnergia\sensores\20261128_001042`; la consola muestra inicialización entre 00:10:43 y 00:10:56, sin zona horaria. La fecha del cliente es 27 de noviembre de 2026 y la carpeta indica día 28; la consulta posterior de zona horaria se registra más abajo.

| Observación de la salida | Interpretación |
| --- | --- |
| Python 3.14.6 y CodeCarbon 3.3.3 | Versiones reportadas por el tracker. |
| CPU no reconocida en su catálogo | CodeCarbon eligió la referencia de 4 W por hilo: 8 W para los dos hilos reportados. |
| CPU Tracking Method: `cpu_load` | Método final estimado a partir de actividad; los 8 W no son consumo medido ni potencia instantánea observada. |
| RAM power estimation model | Energía de RAM modelada. |
| No GPU found / GPU count 0 | El tracker no detectó GPU para medir; no demuestra ausencia física de gráficos. |
| `require_hardware=true` y salida 2 | El ejecutor rechazó el método estimado durante setup, antes de `energy.start()`. No se recibió una medición energética válida. |
| Aviso `save_to_*` obsoleto | Advertencia de API futura; no causó este rechazo. |
| Anuncio de ruta `emissions.csv` | La ruta anunciada no acredita que exista un CSV con medición válida. |

Se conservan una transcripción normalizada y metadatos bajo `experimentos/local/evidencias/SRV01/E003_20261128_001042_*`, excluidos de Git. El log original y su hash siguen en el servidor y no se recibieron como archivos. Este resultado no constituye un ahorro ni una evaluación de configuraciones SQL.

Se mantiene el criterio hardware. Cambiarlo o introducir manualmente un TDP no convertiría el modelo en una medición. La documentación de [CodeCarbon](https://docs.codecarbon.io/latest/explanation/accuracy/) distingue esos alcances; los errores observados allí en otras CPU no cuantifican el error del A9-9425.

### Comprobaciones siguientes y alternativas

La salida demuestra que el sondeo automático de SRV01 no consiguió un backend hardware. No basta para atribuir la causa exclusivamente al sistema operativo o concluir que instalar Windows 11 resolvería el problema. La implementación de [EMI en CodeCarbon 3.3.3](https://github.com/mlco2/codecarbon/blob/v3.3.3/codecarbon/core/windows_emi.py) permite consultar interfaces y lectura directamente.

Desde la misma terminal CMD por SSH, con el Python preparado:

```cmd
"C:\TesisEnergia\.venv\Scripts\python.exe" -c "from codecarbon.core.windows_emi import list_emi_device_paths, is_emi_available; print('Dispositivos EMI:', list_emi_device_paths()); print('Lectura CPU disponible:', is_emi_available())"
```

Guardar también fecha con offset y zona:

```cmd
powershell.exe -NoLogo -NoProfile -NonInteractive -Command "Get-Date -Format o; Get-TimeZone | Select-Object -ExpandProperty Id"
```

Una lista vacía junto con `False` indica que esta consulta tampoco consigue interfaces/lecturas utilizables en la configuración actual. Una lista con `False` exige examinar canales y acceso; `True` requiere un sondeo con avance de contador antes de darlo por validado.

### Resultado de la consulta directa y zona horaria

El usuario compartió `Dispositivos EMI: []` y `Lectura CPU disponible: False`. Se confirma la ausencia de interfaces/lecturas EMI utilizables para esa consulta en la configuración actual de SRV01. No se interpreta como imposibilidad universal del procesador bajo cualquier sistema ni como una medición de energía.

La consulta de fecha devolvió `2026-11-28T00:20:45.2709602+01:00` y `Romance Standard Time`. Ese instante corresponde al 27 de noviembre a las 23:20:45 UTC y a las 20:20:45 en Asunción. La diferencia de fecha se explica por la zona configurada, sin demostrar un desajuste del reloj. La sincronización efectiva del reloj sigue sin verificarse; no se cambió la zona del servidor.

Se conservan los valores originales y su conversión bajo `experimentos/local/evidencias/SRV01/E003_consulta_emi_y_zona_reportada.json`, excluido de Git. El estado energético permanece sin calificar y `require_hardware` no se desactivó.

El usuario informó que **no tiene medidor externo**. Quedan como alternativas instrumentar el equipo con una referencia externa adecuada si se consigue, utilizar otro equipo que exponga contadores comprobables, o trabajar con estimaciones claramente etiquetadas. Sin validación independiente, la última opción no acredita por sí sola ahorro eléctrico real y no se activó automáticamente. Un medidor externo requeriría definir su resolución, registro temporal y frontera, y adaptar el ejecutor: su integración todavía no está implementada.

### Alcance de las estimaciones y distinción entre fases

Ante la consulta del usuario sobre si la estimación puede servir, se precisa que el rechazo corresponde al criterio hardware de este perfil, no a inutilidad general de CodeCarbon. Una fase con SQL/YCSB reales y energía modelada puede servir para integración, caracterización preliminar y optimización del indicador estimado. Se diferencia de la simulación inicial, que produjo resultados ficticios sin ejecutar SQL.

En SRV01 el modelo usa actividad CPU, tiempo y una referencia genérica de 8 W; la RAM también está modelada y el HDD no se mide por separado. El error no tiene por qué ser constante entre configuraciones: una opción puede cambiar actividad CPU, duración y E/S. Comparar en el mismo equipo ayuda a controlar condiciones, pero no demuestra que el ranking estimado coincida con el eléctrico. [Modelo de CodeCarbon 3.3](https://docs.codecarbon.io/3.3/explanation/methodology/) y [evaluación de exactitud](https://docs.codecarbon.io/latest/explanation/accuracy/).

Se propone distinguir dos alcances: (1) piloto y búsqueda con resultados explícitos de energía estimada, manteniendo modelo, versiones y condiciones, y analizando sensibilidad a sus supuestos; (2) validación energética con un instrumento o contador de alcance definido, contrastando los candidatos frente a la base. Un estudio centrado en un modelo debe formular sus conclusiones en términos de ese modelo. No se reportará una reducción del indicador como igual reducción comprobada de electricidad del servidor.

La estimación puede documentarse en el informe oficial junto con supuestos y limitaciones. La compra de un medidor no es requisito para continuar una fase exploratoria. No se cambió el perfil remoto ni se iniciaron corridas estimadas mediante esta aclaración; la elección de fase y cualquier cambio se registrarán explícitamente.

### Evaluación de un medidor enchufable

El usuario consultó por comprar un medidor de pared. Es una vía para conservar SRV01 y medir energía en la entrada del equipo, con una frontera distinta de los componentes de CodeCarbon. El instrumento concreto todavía debe evaluarse; no se acredita exactitud por ser externo ni por mostrar muchos decimales.

| Criterio a revisar en el modelo y variante | Motivo |
| --- | --- |
| Potencia activa en W y energía acumulada en Wh/kWh | Permitir integrar energía de cada evaluación y evitar confundirla con potencia aparente o costo monetario. |
| Exactitud declarada, rango y resolución en la carga de interés | Determinar qué diferencias pueden distinguirse y qué incertidumbre reportar. |
| Cadencia efectiva y datos con marcas de tiempo | Alinear el inicio y fin de YCSB y detectar huecos o lecturas atrasadas. |
| Lectura programática por API local/USB o exportación suficientemente detallada | Automatizar muchas evaluaciones; una gráfica diaria u horaria no prueba que haya datos por corrida. |
| Energía acumulada con resolución suficiente o serie de potencia adecuada | Una lectura cada varios segundos y un total redondeado son capacidades distintas; consultar más rápido no garantiza mediciones nuevas. |
| Compatibilidad eléctrica y de conexión con el equipo | Elegir la variante apropiada para su alimentación y enchufe. |

Ejemplo aritmético ilustrativo: 50 W constantes durante cinco minutos equivalen a 4,17 Wh. Un contador con pasos de 0,01 kWh (10 Wh) no permite resolver bien esa evaluación. El ejemplo no representa el consumo observado del servidor. Se podrá ajustar duración o método de registro después de conocer resolución y exactitud del instrumento.

Como referencia de conectividad, Shelly documenta medición de potencia en el [Plug S Gen3](https://shelly-api-docs.shelly.cloud/gen2/Devices/Gen3/ShellyPlugSG3/) y campos de potencia/energía en el componente [Switch](https://shelly-api-docs.shelly.cloud/gen2/ComponentsAndServices/Switch/). Esto no valida su exactitud en SRV01, frecuencia efectiva ni variante eléctrica, ni constituye una selección de compra. La [guía de Yokogawa](https://tmi.yokogawa.com/library/resources/application-notes/choosing-the-right-instrument-for-power-quality-and-energy-efficiency/) distingue potencia activa y energía integrada; no se propone comprar un analizador industrial.

Si se elige un medidor, la frontera será solamente el servidor y los periféricos explícitamente incluidos. En caso de notebook, registrar y controlar la carga de batería, porque modifica la energía tomada de la red. Se conservarán modelo, firmware, especificaciones, montaje, lecturas originales, tiempos y verificaciones previas. Hará falta incorporar la lectura al ejecutor y definir `J/op` en el enchufe; CodeCarbon puede conservarse como estimación complementaria, con su alcance identificado. Esa integración no se ha realizado.

### Detección preliminar en la PC de desarrollo DEV01

Se consultó el inventario local existente del 25 de noviembre: Windows 11 Pro, build 26200, AMD Ryzen 5 5600X, seis núcleos y doce CPU lógicas, RAM reportada 34.283.065.344 bytes. En una consulta local posterior a E003 con CodeCarbon 3.3.3, `list_emi_device_paths()` devolvió seis interfaces e `is_emi_available()` resultó `True`.

Esta consulta fue ejecutada por el asistente en DEV01, no en SRV01. No se modificaron SQL Server ni sus instancias. Se guarda como `experimentos/local/evidencias/DEV01/deteccion_emi_preliminar_2026-11-27.json`. El número de interfaces no equivale a seis medidas independientes de energía. Faltan sondeo de avance, caracterización, alcance y exactitud; no se ha ejecutado un benchmark ni decidido trasladar las mediciones.

DEV01 es una alternativa concreta a evaluar, conservando las instancias SQL existentes y preparando, si se elige, un entorno aislado. El instalador actual de la instancia SQL está limitado a Windows Server; usar Windows 11 para ejecución requeriría adaptar y verificar ese paso antes de instalar. No se presenta como un cambio de rol ya realizado.

## Forma de actualizar cada hito

| Campo | Contenido |
| --- | --- |
| Identificador | E002, E003 y siguientes, en orden de registro. |
| Fecha | Inicio y fin, indicando UTC u offset conocido. |
| Equipo y versión | Alias de equipo, commit y cambios de código o perfil. |
| Objetivo y comando | Qué se quería comprobar y la invocación ejecutada. |
| Resultado | Mensaje, código de salida si se dispone, métricas y archivos producidos. |
| Evidencia | Archivo original, ubicación y SHA-256 cuando sea posible. |
| Revisión | Qué se observó directamente, qué informó el usuario y qué sigue pendiente. |
| Decisión | Cambio elegido, motivo y condiciones que deben verificarse después. |

Los errores y los intentos fallidos se conservan. Una corrección agrega un registro con la explicación; no transforma un fallo anterior en una corrida correcta. Los archivos crudos permanecen locales hasta seleccionar un conjunto para publicación.
