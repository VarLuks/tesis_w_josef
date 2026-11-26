# Protocolo técnico de experimentación y optimización energética de SQL Server

Lucas Vargas y José Ramirez  
Universidad Nacional de Asunción  
Versión 1.0 del 25 de noviembre de 2026

## 1 Propósito y decisiones principales

Buscamos comprobar si ajustar la configuración de SQL Server permite reducir la energía por trabajo útil y, después, si un algoritmo evolutivo encuentra configuraciones mejores que una búsqueda aleatoria y un optimizador bayesiano con el mismo presupuesto experimental. La cobertura principal comprende los workloads A, B, C, D, E y F de YCSB y seis parámetros candidatos. Una configuración es un conjunto de valores de esos parámetros; no existen solamente seis combinaciones.

La estrategia combina tres etapas. Primero verificamos qué mecanismos activa cada carga. Después variamos un parámetro por vez para entender efectos locales y hacemos pequeños diseños conjuntos para estudiar interacciones. Finalmente buscamos configuraciones completas con un optimizador y confirmamos los finalistas mediante nuevas corridas independientes. Un parámetro sin efecto observable en una carga puede fijarse durante esa búsqueda; conservar seis genes artificialmente no mejora el experimento.

Conviene automatizar el procedimiento completo mediante scripts, con configuraciones declarativas, registros y reanudación. Desarrollaremos en la PC actual y ejecutaremos en otra PC física dedicada con Windows Server y Desktop Experience, elegida por el autor. El algoritmo evolutivo también puede ejecutarse en ese servidor: elegir seis números o categorías requiere poco cómputo comparado con ejecutar cientos de benchmarks. Colab resulta útil para analizar datos y compartir cuadernos; no reemplaza al equipo donde se medirá SQL Server.

El costo principal será el tiempo de evaluación. Con un supuesto de ocho minutos por corrida completa, una demostración con 30 configuraciones por método, dos métodos y validación final demanda unas 70,4 horas de máquina. Una comparación más amplia puede superar las 490 horas. Estas cifras se derivan del número de corridas; no son mediciones ni promesas de duración en este equipo. La sección 13 permite recalcularlas.

Este protocolo define la nueva etapa después de descartar el laboratorio anterior. Sus tamaños, versiones y resultados no se reutilizan. Se distingue entre hechos respaldados por fuentes, inferencias que debemos contrastar y elecciones iniciales del protocolo, como presupuestos, niveles y tolerancias.

## 2 Preguntas de investigación

**P1 Aplicabilidad.** ¿Cuáles de los seis parámetros modifican efectivamente la ejecución de los workloads A–F con el binding JDBC elegido?

**P2 Sensibilidad.** ¿Cómo cambian la energía por operación correcta, el throughput y las latencias al variar un parámetro, manteniendo los demás constantes?

**P3 Interacciones.** ¿Cambia el efecto de un parámetro al cambiar otro, especialmente en MAXDOP con el umbral de paralelismo, memoria con caché de planes y afinidad con MAXDOP?

**P4 Optimización.** ¿El evolutivo obtiene mejores configuraciones bajo un presupuesto igual de evaluaciones y de tiempo que la búsqueda aleatoria y una alternativa bayesiana?

**P5 Robustez.** ¿La mejora se mantiene en nuevas corridas, bloques temporales y semillas de la búsqueda, y respeta límites de rendimiento para cada workload?

La hipótesis de trabajo es que existen configuraciones que reducen energía por operación sin una degradación de servicio inaceptable. Su rechazo es un resultado válido. No se presupone que los seis parámetros ahorren energía ni que un evolutivo supere a todos los métodos.

### Configuración global o configuración por workload

Son problemas distintos. Una configuración global intenta funcionar bien en A–F sin cambiar los parámetros al pasar de una carga a otra. Se evalúa cada candidato en las seis cargas y se agregan resultados normalizados. Una política por workload mantiene seis configuraciones especializadas y exige identificar la carga y gestionar las transiciones.

La primera implementación buscará una configuración global. Reportará también el resultado individual de cada workload, para no ocultar una regresión detrás del promedio. La optimización especializada queda como extensión y necesita contabilizar sus seis búsquedas y el costo de cambiar de configuración. Si se usan A–F durante la búsqueda, validarlas de nuevo con otras corridas demuestra repetibilidad dentro de esa familia, no generalización a aplicaciones empresariales desconocidas.

## 3 Qué aprendemos de otros tuners

Los tuners de otros motores aportan arquitecturas y estrategias de búsqueda. No permiten copiar sus configuraciones a SQL Server ni convertir mejoras de throughput en ahorros energéticos. La adaptación propuesta cambia la función objetivo e incorpora la incertidumbre de la energía observada.

| Sistema | Motor o ámbito estudiado | Enfoque | Qué adoptamos |
| --- | --- | --- | --- |
| OtterTune 2017 | MySQL, PostgreSQL y Vector | Selección de parámetros, transferencia de experiencia y modelos gaussianos | Separar controlador, métricas y búsqueda; reutilizar conocimiento solo cuando exista evidencia comparable. |
| BestConfig 2017 | MySQL, Cassandra y otros sistemas | Muestreo divide-and-diverge y búsqueda con presupuesto | Presupuestar las evaluaciones y definir el espacio válido antes de buscar. |
| CDBTune 2019 | Bases de datos de nube | Aprendizaje por refuerzo con DDPG | Representar estado, acción y recompensa; reconocer el costo de obtener experiencia. |
| LlamaTune 2022 | PostgreSQL y varias cargas | Transformaciones del espacio para mejorar eficiencia muestral | Tratar valores especiales y discretizar rangos con criterio. |
| DB-BERT 2022 | Ajuste guiado por documentación | Lenguaje natural y aprendizaje por refuerzo | Usar el manual para interpretar parámetros, sin reemplazar mediciones. |
| GPTuner 2024 | PostgreSQL y MySQL | Conocimiento extraído con LLM y optimización bayesiana | Construir un espacio pequeño y semánticamente válido. |
| K2vTune 2022 | RocksDB, preprint | Modelo predictivo y algoritmo genético | Distinguir fitness predicho de evaluación real del motor. |
| DOT 2026 | Ajuste automático, preprint consultado | Selección dinámica y optimización bayesiana | Reconsiderar dimensiones poco informativas conforme se obtienen datos. |

OtterTune demuestra una arquitectura donde se seleccionan parámetros y se recomienda la siguiente configuración a partir de observaciones. En sus experimentos OLTP se usaron ventanas de cinco minutos; la preparación entre evaluaciones también consumía tiempo. Ese antecedente justifica presupuestar ambos componentes, sin imponer que cinco minutos sean suficientes aquí. [S01]

BestConfig trata explícitamente el ajuste bajo un límite de recursos. CDBTune explora decisiones secuenciales con recompensa. Para seis variables y sin historial propio, proponemos comenzar con búsqueda aleatoria, un genético pequeño y un método bayesiano; construir una red profunda antes de tener mediciones añadiría complejidad y un costo de entrenamiento que habría que justificar. Esta elección es una inferencia para nuestro caso, no una conclusión de esos autores sobre SQL Server. [S02, S03]

LlamaTune destaca que los valores especiales y los rangos muy amplios dificultan la búsqueda. Aquí eso importa para MAXDOP=0, cursor threshold=-1 o 0 y afinidad automática. Como solo tenemos seis candidatos, inicialmente aplicaremos esa semántica sin añadir una proyección de reducción dimensional. [S04]

DB-BERT y GPTuner utilizan documentación para orientar la exploración. Nuestra selección manual cumple una función semejante de conocimiento del dominio, pero no constituye una implementación de esos sistemas. Los LLM pueden ayudar a revisar propuestas; sus recomendaciones no se aceptarán como configuraciones ya validadas. [S05, S06]

K2vTune es un antecedente evolutivo sobre otro motor: su resumen describe un modelo predictivo utilizado como fitness del genético. Un sustituto de ese tipo podría abaratar propuestas futuras, pero sus predicciones deben verificarse con ejecuciones reales y con separación de datos de entrenamiento y validación. Se cita como preprint, sin trasladar sus resultados a nuestra tesis. [S07]

DOT refuerza la conveniencia de revisar qué dimensiones son informativas. Su referencia a eliminar una fase de warm-up del tuner no autoriza a eliminar el calentamiento de caché o la estabilización del servidor en nuestro benchmark. También es relevante la evaluación comparativa de técnicas de optimización de hiperparámetros de Zhang y colaboradores: no basta con comparar un tuner contra la configuración inicial. [S08, S09]

Estos antecedentes sustentan decisiones de método. No demuestran que los seis parámetros elegidos ahorren Joules. No se plantea reproducir todas sus implementaciones: se comparan principios y se construye un evaluador común para nuestros métodos.

## 4 Workloads y unidades de comparación

YCSB define seis cargas principales. Sus proporciones son probabilidades configuradas; cada corrida debe guardar los conteos efectivos y los errores. La siguiente tabla se basa en los archivos de la versión 0.17.0, utilizados como referencia concreta para estudiar el binding. La versión que finalmente instalemos deberá quedar congelada con su hash. [S10, S11]

| Workload | Mezcla | Accesos | Qué permite observar |
| --- | --- | --- | --- |
| A | 50 % lectura y 50 % actualización | Zipfian | Caché, escrituras, log y contención. |
| B | 95 % lectura y 5 % actualización | Zipfian | Predominio lector con escritura ocasional. |
| C | 100 % lectura | Zipfian | Residencia de datos, lecturas físicas y latencia. |
| D | 95 % lectura y 5 % inserción | Latest | Localidad hacia registros recientes y crecimiento. |
| E | 95 % scan y 5 % inserción | Inicio Zipfian y longitud de scan uniforme | Recorridos de rango y costo de devolver varias filas. |
| F | 50 % lectura y 50 % read-modify-write | Zipfian | Lectura seguida de actualización y su costo combinado. |

En E, el archivo consultado fija una longitud máxima de scan de 100. Un scan cuenta como una operación YCSB aunque devuelva varias filas; debe registrarse también cuántas filas recupera. F no equivale a una mezcla de 50 % SELECT y 50 % UPDATE independientes: la mitad de las operaciones realiza lectura seguida de actualización. El número de llamadas SQL puede ser mayor que el de operaciones lógicas. [S11, S12]

El JDBC consultado utiliza sentencias preparadas y conexiones con autocommit por defecto. Por ello no se supondrá que read-modify-write es una transacción atómica que agrupa sus dos llamadas. Cada operación se considerará correcta solo si cumple el resultado esperado del binding, sin ignorar lecturas fallidas o filas ausentes. [S12]

No compararemos directamente J/op de E con J/op de C como si sus operaciones hicieran el mismo trabajo. Compararemos cada configuración con su propia base dentro del mismo workload. Tampoco llamaremos carga analítica a E por contener scans; habrá que inspeccionar los planes antes de atribuirle paralelismo.

### Control de la carga

Se fijarán esquema, índices, campos, tamaño de valores, número de clientes, distribución de accesos y política de transacciones. La concurrencia del cliente será una condición del experimento, no un séptimo gen que cambie accidentalmente durante la búsqueda. Una segunda concurrencia quedará para validación de robustez.

La semilla del optimizador y la repetición del benchmark son conceptos diferentes. Cuando el generador permita fijar semillas, se guardarán; de lo contrario se documentará esa limitación. Una semilla no garantiza la misma intercalación de operaciones entre hilos. No inventaremos una propiedad de YCSB para prometer determinismo que el cliente elegido no ofrezca.

## 5 Aplicabilidad de los seis parámetros

La prueba de aplicabilidad precede a la búsqueda. Clasificaremos cada combinación parámetro-carga como mecanismo presente, no observado o todavía indeterminado. Un resultado plano puede deberse a falta de mecanismo, a un rango insuficiente o a ruido; por sí solo no demuestra irrelevancia universal.

### MAXDOP

Limita el grado de paralelismo de la ejecución de planes paralelos. No fija el total de consultas simultáneas de la instancia. Debemos guardar planes y DOP efectivos para determinar si una variación cambia la ejecución. Muchas búsquedas por clave pueden permanecer seriales, aunque haya varios clientes concurrentes. El efecto energético es una hipótesis condicionada por la reducción de tiempo y el costo de coordinación. [S13]

### Cost threshold for parallelism

Es un umbral de costo relativo del optimizador, no segundos reales. Superarlo permite considerar alternativas paralelas, sin obligar a elegirlas. Se estudiará con MAXDOP mayor que uno y después de controlar la compilación de planes. Su interacción con MAXDOP exige un diseño conjunto; probarlo solo con MAXDOP=1 no permite evaluar su mecanismo. [S14]

### Max server memory

Controla un límite de memoria dentro del alcance de esa opción, no toda la memoria del proceso ni una reserva inmediata. Verificaremos memoria efectiva, lecturas físicas, presión y paginación. Para que la prueba sea informativa, el conjunto de páginas realmente accedido debe ejercer una presión diferente entre los límites elegidos. El valor enorme de configuración no prueba que la instancia haya tomado toda la RAM. [S15]

### Optimize for ad hoc workloads

Su mecanismo afecta a lotes ad hoc de un solo uso: en la primera compilación puede quedar un stub y en una ejecución posterior un plan completo. No elimina la compilación inicial ni convierte retroactivamente toda la caché. El JDBC consultado reutiliza PreparedStatement; por eso esperamos sensibilidad limitada si no aparecen suficientes planes ad hoc de un uso, pero debemos comprobarla mediante los tipos, cantidades y tamaños de planes. [S12, S16]

### Cursor threshold

Aplica a la población asíncrona de cursores API de servidor compatibles. No es un control general sobre cualquier iteración fila por fila. Un ResultSet JDBC no demuestra que exista uno de esos cursores. Antes de atribuirle efecto, verificaremos el modo del driver y el cursor efectivo. SQL Server no admite esta población asíncrona para cursores T-SQL estáticos o keyset. No se asumirá que el modo síncrono mantiene siempre la CPU a máxima frecuencia. [S17]

### Affinity mask

Expresa afinidad sobre procesadores lógicos. No equivale a apagar núcleos físicos y no garantiza estados de reposo. La topología SMT debe observarse: seis identificadores lógicos no significan necesariamente seis núcleos físicos. Microsoft anuncia la retirada futura de affinity mask y remite a ALTER SERVER CONFIGURATION con PROCESS AFFINITY. Mantendremos el concepto original de afinidad, pero utilizaremos la interfaz actual si la versión elegida la admite. [S18, S19]

### Evidencia necesaria y pruebas complementarias

| Candidato | Evidencia del mecanismo | Si falta en A–F |
| --- | --- | --- |
| MAXDOP y umbral | Plan paralelo y cambio de DOP o elección de plan | Consulta controlada de agregación o join con plan verificable. |
| Memoria máxima | Diferencia de residencia, lecturas o presión entre límites | Variante uniforme o mayor conjunto activo, nombrada como carga diferente. |
| Ad hoc | Planes de un uso y diferencia entre stub y plan completo | Lotes ad hoc controlados con reutilización baja. |
| Cursor threshold | Cursor API compatible y población observable | Cliente específico de cursores API, midiendo apertura, recorrido y cierre. |
| Afinidad | Schedulers efectivos y correspondencia con topología | Carga con concurrencia suficiente, conservando el mismo número de clientes. |

Las pruebas complementarias permiten estudiar los seis mecanismos, pero sus resultados no se mezclarán con los del YCSB estándar. Si solo dos o tres parámetros tienen mecanismo observable en A–F, ese será el espacio activo del evolutivo principal. Se publicará la razón de cada fijación, con una pequeña comprobación conjunta antes de descartar definitivamente una dimensión que pueda tener interacciones.

## 6 Medición energética y alcance

La magnitud principal será energía por operación YCSB correcta dentro de cada carga. Guardaremos por separado la energía de CPU, RAM y GPU que reporte la herramienta. La energía de carga del dataset, restauración y preparación queda fuera de la ventana de servicio, pero se contabilizará aparte como costo del experimento.

```
E_J = E_kWh × 3 600 000
e = E_J / N_correctas                    [J/operación]
throughput = N_correctas / T             [operaciones/s]
EDP = E_J × T                           [J·s]
```

Las operaciones erróneas no producen un ahorro aceptable por reducir el trabajo. Una corrida con fallos se marcará inválida o inviable y se conservará con el motivo. EDP será una métrica secundaria para trabajo comparable; no reemplaza a J/op ni se agregará sin normalización entre workloads.

### Qué puede medir CodeCarbon

La documentación actual distingue contadores de energía y estimaciones por carga/TDP. En Windows 11 contempla EMI cuando el hardware lo expone. Verificaremos el backend real de la versión instalada en sus logs y con lecturas que cambien durante una prueba; no se supondrá que el Ryzen garantiza disponibilidad. RAM puede seguir siendo modelada aunque CPU use contadores. Discos, red, monitor y fuente no quedan medidos por separado. [S20, S22]

Usaremos alcance machine porque SQL Server es un servicio externo al proceso Python que lanza Java. Ese alcance incorpora actividad ajena en los componentes seguidos; no es aislamiento de SQL Server ni energía eléctrica completa del equipo. PUE=1 evita añadir un multiplicador de infraestructura para esta PC. La frecuencia de muestreo se calibrará, por ejemplo entre uno y cinco segundos, observando su costo. [S21]

Si solo hay una estimación CPU-load, los resultados se describirán como energía estimada bajo ese modelo. El algoritmo podría optimizar una aproximación al consumo, especialmente al cambiar afinidad. No se podrá afirmar un ahorro eléctrico pequeño y físico basándose únicamente en ese estimador. Para una tesis que deba demostrar consumo del equipo completo, conviene incorporar un medidor externo con lectura temporal y contrastarlo con CodeCarbon. [S22]

El CO2 estimado depende también del factor de carbono y no será el fitness. Ubicación, factores y versión se registrarán si se reportan emisiones. Los CSV y logs originales permiten interpretar qué componentes y métodos intervinieron. No sumaremos dos veces un dominio DRAM incluido en CPU y una estimación RAM que represente el mismo consumo. [S21, S23]

### Comprobación previa

Antes de una campaña, repetiremos una condición de reposo, una carga CPU y una carga de base de datos. Comprobaremos duraciones, unidades, energía positiva, componentes y estabilidad del backend. Un sensor congelado o un cambio silencioso de backend impide combinar esas corridas como si fueran homogéneas. Tampoco se espera que todas las lecturas sean idénticas: la variación real debe cuantificarse.

La primera validación comparará al menos tres corridas iguales. Tres sirven para diagnosticar y planificar; no garantizan potencia estadística. La confirmación comenzará con cinco repeticiones independientes y se ampliará si la incertidumbre supera el efecto mínimo que nos interese detectar.

## 7 Equipo y tamaño del dataset

La consulta de inventario del 25 de noviembre de 2026 identificó en la PC de desarrollo Windows 11 Pro, AMD Ryzen 5 5600X, seis núcleos físicos, doce procesadores lógicos y aproximadamente 31,93 GiB de RAM. Su unidad C es un SSD Kingston de alrededor de 1 TB, con unos 394,54 GiB libres. Hay otras dos instancias SQL Server en ejecución, ajenas al laboratorio. Estos datos describen desarrollo; no son el inventario del servidor experimental.

La ejecución definitiva se realizará en otra PC física dedicada con Windows Server y Desktop Experience. Primero registraremos CPU, RAM, almacenamiento, versión del sistema, topología y backend energético de ese equipo. Los valores de memoria, tamaños y tiempos que siguen son ejemplos de planificación para un equipo de recursos semejantes, sujetos a recalibración en el destino. Las mediciones de ambas máquinas no se mezclarán como réplicas equivalentes.

Una base grande no garantiza por sí sola una medición fiable. Importan datos e índices utilizados, localidad, conjunto activo, memoria del motor y memoria libre del sistema. Una distribución Zipfian puede mantener caliente una pequeña parte de una base grande. El tamaño del archivo preasignado tampoco equivale al espacio utilizado por la tabla y sus índices.

Proponemos calibrar primero unas 100.000 filas con el esquema de diez campos de 100 bytes y una clave indexada. Mediremos espacio utilizado y velocidad de carga; después estimaremos las filas necesarias para un dataset principal de aproximadamente 6–8 GiB utilizados. Es una propuesta inicial ajustable, no un mínimo de la literatura ni una reutilización de la base borrada.

El primer contraste de memoria podría utilizar límites de 4, 8 y 12 GiB si el inventario de memoria lo permite. Un punto de 16 GiB se incorporaría solo después de reservar memoria para Windows, Java, otras instancias, asignaciones fuera del límite y un margen. No se aplicará un porcentaje fijo de toda la RAM ignorando estos consumidores.

### Calibración del tamaño y del tiempo

1. Crear esquema e índices definitivos y cargar la muestra pequeña.
2. Medir bytes utilizados por filas e índices, no solo tamaño de MDF y log.
3. Estimar filas del dataset objetivo y tiempo de carga; dejar margen por variación de crecimiento e índices.
4. Cargar la base definitiva y comprobar nuevamente sus medidas.
5. Verificar que el conjunto accedido produce diferencias de caché al cambiar memoria.
6. Si no hay presión suficiente, estudiar una variante uniforme separada o ampliar el conjunto activo antes de aumentar filas indiscriminadamente.

Se conservará una imagen inicial identificada mediante hash y metadatos. D y E insertan; A, B y F actualizan. Cada candidato debe comenzar desde un estado lógico equivalente. Restaurar es una solución reproducible cuyo costo debe medirse; no supondremos que copiar backups y restaurar 8 GiB siempre lleva un minuto.

Los datos activos, herramientas y logs de medición deberían ubicarse fuera de OneDrive, por ejemplo bajo un directorio local elegido para el laboratorio. El repositorio puede seguir sincronizado, pero .gitignore no desactiva OneDrive. Sincronización, indexación y respaldos durante una corrida pueden alterar los resultados. No se detendrán las instancias ajenas automáticamente: habrá que mantener su actividad controlada o acordar una ventana dedicada.

## 8 Un parámetro por vez y diseños conjuntos

El enfoque de un factor por vez ayuda a explicar mecanismos cerca de una base. No identifica por sí solo la mejor combinación ni separa todas las interacciones. Los diseños factoriales y de superficie de respuesta ofrecen formas de estudiar cambios conjuntos; su elección debe respetar categorías y valores especiales. [S24, S26]

La caracterización utilizará una base válida y dos alternativas por parámetro cuando existan tres niveles; ad hoc es binario y solo tiene una alternativa. Los niveles concretos se congelarán después de observar el equipo y los mecanismos.

| Parámetro | Ejemplo didáctico de niveles | Condición |
| --- | --- | --- |
| MAXDOP | 1, 6, 12 | CPU disponibles y plan paralelo comprobado. |
| Umbral | 5, 25, 50 | MAXDOP fijo mayor que uno y compilación controlada. |
| Memoria | 4096, 8192, 12288 MB | Reserva del sistema y conjunto activo suficientes. |
| Ad hoc | 0, 1 | Presencia de lotes ad hoc de un uso. |
| Cursor | -1, 0, 500 | Cursores API compatibles y estimaciones de filas observables. |
| Afinidad | Automática y dos clases de topología | Identificadores obtenidos del inventario, no máscaras inventadas. |

No son valores óptimos recomendados ni una configuración ya aplicada. El supuesto de tres niveles para cinco parámetros y dos para ad hoc da:

```
configuraciones OFAT = 1 + suma_j(niveles_j - 1)
                      = 1 + 5 × 2 + 1 = 12
corridas = 12 × 6 workloads × 3 repeticiones = 216
```

Las 216 corridas son un techo didáctico si probáramos todo en todo; la base compartida ya está incluida. Las pruebas de aplicabilidad pueden reducirlo. Las corridas base intercaladas para controlar deriva y las pruebas complementarias se presupuestan aparte.

### Interacciones prioritarias

Una vez observado paralelismo, probaremos una pequeña matriz MAXDOP por umbral. Si hay planes ad hoc, contrastaremos memoria por ad hoc. Para afinidad compararemos su relación con el grado de paralelismo. No confundiremos dos cambios simultáneos con el efecto individual de uno.

Un diseño fraccional puede reducir evaluaciones, pero requiere conocer qué efectos quedan confundidos y respetar las restricciones. No aplicaremos automáticamente una matriz a los seis candidatos antes de comprobar mecanismos. Cambiar categorías como afinidad o modo síncrono no equivale a interpolar una variable continua. [S24]

## 9 Protocolo de una corrida

La unidad experimental será la corrida independiente. Millones de operaciones de una misma ejecución no son millones de réplicas independientes. Cada corrida tendrá un identificador y un registro de su estado; una falla no se sustituirá silenciosamente por un resultado favorable.

### Preparación fuera de la ventana medida

1. Adquirir un bloqueo exclusivo del laboratorio y verificar que no exista otra corrida activa.
2. Confirmar nombre e identidad de la instancia permitida, versión, configuración, espacio y backend energético.
3. Restaurar o preparar el estado lógico definido, con las mismas estadísticas e índices.
4. Aplicar la configuración candidata y guardar tanto valores solicitados como efectivos.
5. Esperar la adaptación de memoria y verificar schedulers y afinidad. Si no converge dentro del límite definido, registrar fallo de preparación.
6. Aplicar la política de planes y caché elegida únicamente en la instancia aislada. Las opciones dinámicas no significan que todos los planes y consumidores cambien instantáneamente.
7. Calentar la base con una fase separada y comprobar estabilidad de throughput, memoria e I/O según un criterio registrado.

No mezclaremos caché fría con caliente en una misma comparación. Si queremos ambas, serán dos protocolos distintos. La limpieza global de caché de otras instancias no forma parte de este trabajo.

En cargas con escrituras o inserciones, el calentamiento tendrá un volumen de operaciones fijado y se registrarán sus efectos sobre filas y datos. Un calentamiento de duración fija puede insertar más registros con una configuración rápida y cambiar el estado inicial de la medición. La estabilidad se comprobará en la calibración y el volumen elegido se mantendrá después; si el estado resultante no cumple los criterios de equivalencia, se revisará la preparación antes de comparar.

### Ventana medida y cierre

8. Iniciar el registro energético y el reloj monotónico; lanzar YCSB con número de operaciones, concurrencia y mezcla congelados.
9. Completar N operaciones objetivo, registrar las correctas por tipo y conservar latencias y estados. Un timeout explícito limita configuraciones inviables.
10. Detener el tracker de manera controlada aunque falle Java; guardar logs, contadores y tiempos reales de inicio y fin.
11. Verificar integridad del resultado, calcular métricas y etiquetar la corrida como completa, fallida o inviable.
12. Guardar configuración, estado del optimizador y datos antes de liberar el bloqueo. Restaurar la configuración base al terminar la sesión.

Para la implementación inicial, la ventana puede abarcar el proceso Java completo, incluido su arranque, después del calentamiento de la base. Es una definición reproducible de energía por ejecución, pero no una ventana de JVM ya caliente: un calentamiento en otro proceso no conserva JIT ni estado de Java. Si se implementa una ventana estable dentro del mismo proceso, habrá que añadir señales de fase y contar energía y operaciones exactamente en ese intervalo. Se documentará como una revisión del protocolo.

El modo principal completará un número fijo de operaciones por workload, elegido para durar varios minutos en la base. Configuraciones más rápidas podrán terminar antes; eso es parte de la comparación. Un modo de tiempo fijo puede servir para estudiar capacidad y J/op, siempre que no se mezcle con conclusiones de trabajo fijo y se controle el crecimiento de D y E.

### Lo que se comprobará en el binding

El código JDBC 0.17.0 divide jdbc.url usando punto y coma. Las URL de SQL Server también usan ese separador para propiedades. Antes de instalar se validará una conexión con las opciones necesarias; si hace falta adaptar el binding, el parche será mínimo, versionado y comprobado con su hash. La versión publicada, una variante parcheada y una carga complementaria deben quedar identificadas de manera distinta. [S12]

## 10 Objetivo y restricciones del optimizador

Para cada workload w y configuración x calcularemos e_w(x), la energía por operación correcta. La base x0 proporciona e_w(x0). El resultado agregado normaliza cada carga antes de combinarla:

```
r_w(x) = e_w(x) / e_w(x0)
F(x) = exp(suma_w [peso_w × ln(r_w(x))])
suma_w(peso_w) = 1
```

Con pesos iguales de 1/6, F menor que uno indica menor media geométrica relativa. Los pesos se fijan antes de buscar; no se cambian para favorecer al ganador. Primero se resumen las repeticiones de cada celda configuración-workload y después se agregan sus razones. Si la base es incierta, esa incertidumbre debe propagarse al resultado final.

La mejora media no basta. Proponemos exigir para cada carga throughput al menos 95 % del de la base y p95 de las operaciones pertinentes no superior a 110 % de su base. Son tolerancias iniciales negociables, no estándares universales. También puede fijarse una regresión energética máxima por carga, por ejemplo 5 %, si se necesita una configuración global sin perjudicar casos concretos.

Los percentiles se compararán por tipo de operación: no se obtiene un p95 global promediando p95 de lectura, actualización y scan. En F se registrará la operación compuesta cuando el exportador la ofrezca y se conservarán sus conteos. Una celda con errores, un contador inválido o un estado no equivalente no recibe un fitness atractivo.

### Genético con restricciones o NSGA-II

La primera opción es un genético de variables mixtas que minimice F y priorice candidatos factibles. Así respondemos una pregunta clara: reducir energía respetando servicio. Si queremos mostrar el compromiso completo, NSGA-II puede mantener una frontera de soluciones no dominadas entre energía y tiempo o latencia normalizados. La frontera no elige por sí sola una configuración final; hará falta una regla de selección. [S27, S28]

Con seis variables, no necesitamos una GPU para selección, cruce y mutación. La implementación candidata es MixedVariableGA de pymoo, cuya documentación contempla variables binarias, enteras y categóricas. NSGA-II con variables mixtas necesita operadores compatibles; no se aplicarán operadores continuos sin adaptación a las máscaras o categorías. La elección de librería se congelará tras una prueba de integración. [S27, S28]

## 11 Representación y ciclo evolutivo

Cada individuo representa una configuración válida. El cromosoma conservará la interpretación de los seis candidatos, aunque algunas posiciones queden fijas por no ser aplicables a una carga. Afinidad se codificará como clase de topología, traducida a identificadores efectivos, y no como un entero aleatorio entre los límites legales de una máscara.

| Gen | Representación propuesta | Restricción principal |
| --- | --- | --- |
| MAXDOP | Entero permitido o categoría automática | No superar el conjunto útil de CPU permitido; tratar 0 por su semántica. |
| Umbral | Entero de un rango acotado | Fijar o canonicalizar cuando MAXDOP=1 y no haya otro mecanismo relevante. |
| Memoria MB | Entero discretizado en pasos documentados | No superar la reserva calculada para el equipo. |
| Ad hoc | Booleano | Fijo si el mecanismo queda ausente en la carga principal. |
| Cursor | Modo especial o umbral positivo | Fijo salvo cursores API compatibles. |
| Afinidad | Categoría con CPU concretas | Respetar SMT, topología y disponibilidad observada. |

Como ejemplo de espacio antes de restricciones: seis opciones de MAXDOP, cuatro umbrales, cuatro límites de memoria, dos opciones ad hoc, cuatro modos de cursor y tres clases de afinidad producen 2.304 combinaciones. No adoptamos esa malla como espacio definitivo: el filtrado y las restricciones deben reducirla.

### Primer presupuesto evolutivo

Un ensayo puede comenzar con 12 individuos iniciales, incluidos la base y candidatos válidos diversos. Se generan ocho descendientes nuevos por ronda durante seis rondas posteriores: 12 + 6 × 8 = 60 configuraciones propuestas para evaluación completa. El elitismo conserva buenos individuos sin volver a medirlos automáticamente en cada generación. El número real de evaluaciones debe contarse, porque reparación y duplicados pueden cambiarlo.

Selección por torneo, cruce entre valores compatibles y mutación por gen son un punto de partida. Una probabilidad de mutación cercana a 1/d, con d genes activos, es una elección inicial para revisar, no una ley óptima. Cada candidato pasa por validación y reparación antes de tocar SQL Server. Se usa una clave canónica para evitar evaluar repetidamente la misma configuración efectiva.

El flujo es proponer, validar, aplicar, ejecutar cargas, agregar resultados y actualizar la población. Las métricas internas ayudan a explicar el comportamiento; el fitness principal utiliza energía y restricciones de servicio. Se guardan población, historial, semillas y resultados después de cada evaluación terminada.

### Ruido y fidelidad

Una sola corrida por candidato puede servir para explorar, pero no confirma una mejora. Los finalistas se reevaluarán; si la clasificación cambia mucho, se asignarán réplicas adicionales antes de continuar. Los datos usados para elegir y los usados para confirmar se mantendrán separados.

Una búsqueda con evaluaciones cortas, un subconjunto de cargas o un modelo sustituto puede ahorrar tiempo. Para usarla será necesario comprobar que conserva razonablemente el orden de candidatos frente al protocolo completo. Sus resultados no se presentarán como si todos hubieran sido medidos en A–F con la misma fidelidad. El caché de evaluaciones incluirá versión, dataset, carga, concurrencia, backend y protocolo; no reutilizará resultados de otro contexto.

## 12 Arquitectura de automatización y papel de Colab

Sí conviene tener el proceso scripteado. La separación importante es entre el evaluador que sabe ejecutar una corrida y el optimizador que decide el siguiente candidato. Ambos deben compartir el mismo contrato de métricas y errores.

| Componente | Responsabilidad | Resultado persistente |
| --- | --- | --- |
| Inventario | Hardware, software, topología y sensores | Manifiesto del entorno. |
| Preparador | Base, índices, datos y restauración | Identidad y hash del estado inicial. |
| Adaptador SQL | Validar instancia, aplicar y leer parámetros | Configuración solicitada y efectiva. |
| Ejecutor YCSB | Lanzar Java, detectar fin y timeout | Salida original y conteos. |
| Monitor | Energía, tiempos y contadores | Series y registro del backend. |
| Evaluador | Validar corrida y calcular métricas | Registro normalizado con estado. |
| Optimizador | Proponer configuraciones | Población o historial de búsqueda. |
| Analizador | Incertidumbre, comparaciones y gráficos | Tablas y entregables reproducibles. |

Python puede coordinar procesos y optimización; PowerShell puede encargarse de tareas específicas de Windows; SQL queda en archivos revisables. Las configuraciones comunes irán en YAML o JSON sin credenciales. Instalación, carga, búsqueda y análisis serán comandos separados para no regenerar una base por accidente al reanudar.

Cada operación tendrá modo de planificación y un modo explícito de ejecución. Una corrida completada no se sobrescribe al reanudar. Se conservarán fallos y motivos. Un límite de sesión detendrá la cola antes de iniciar un trabajo que probablemente exceda el tiempo disponible. No se lanzarán dos benchmarks simultáneos en esta misma máquina: la ejecución concurrente introduciría competencia en la energía y el rendimiento observados.

### Local frente a Colab

La propuesta acordada es ejecutar SQL Server, YCSB, CodeCarbon y el controlador en el servidor físico dedicado, secuencialmente. Mediremos los componentes observados de ese servidor, incluyendo la actividad de Java dentro del alcance machine. La PC de desarrollo preparará código y analizará resultados. Si posteriormente se separa el cliente YCSB hacia otra máquina, se definirá una nueva frontera energética y no se mezclarán automáticamente los resultados de las dos arquitecturas.

Colab puede recibir tablas exportadas sin secretos para gráficos, estadística y análisis de la búsqueda. Sus recursos y duración no están garantizados; por eso no será la única ubicación del estado de una campaña. Un runtime remoto mide sus propios recursos, no automáticamente el servicio SQL Server de nuestra PC. Un runtime local de Colab vuelve a ejecutar sobre nuestro equipo; aporta una interfaz, no cómputo remoto adicional. [S29, S30]

Un notebook local o en Colab será un consumidor de los datos y de funciones del repositorio, no una copia independiente del protocolo. Si en el futuro entrenamos un modelo sustituto grande, Colab podría ayudar en ese entrenamiento; todas las recomendaciones volverían a verificarse localmente. GitHub Actions puede verificar formato y lógica sin hardware, pero sus runners no sustituirán mediciones energéticas de esta PC.

### Windows Server con escritorio o Server Core

El autor eligió instalar Windows Server con Desktop Experience en otra PC física dedicada. Esa opción permite inspección gráfica local mientras toda la campaña se controla por PowerShell y Python. Server Core es una alternativa válida para administración remota y tiene menos componentes; SQL Server admite Core con restricciones de herramientas y características. El entorno gráfico facilita esta etapa de aprendizaje, sin sustituir los controles experimentales. [S32, S33]

No cambiaremos entre Core y Desktop Experience durante la campaña: Microsoft indica que el cambio requiere una instalación limpia. Tampoco trataremos la ausencia de escritorio como prueba de ahorro o garantía de menor variabilidad. Si quisiéramos comparar ambas opciones, el sistema operativo pasaría a ser un factor adicional, con nuevas calibraciones y un presupuesto propio. [S32]

El ejecutor puede desarrollarse en el Windows 11 actual con una edición de SQL Server compatible. Antes de medir definitivamente se congelará el sistema elegido. El soporte de SQL Server en Windows Server no demuestra que CodeCarbon pueda leer los mismos sensores: la documentación consultada de EMI se refiere a Windows 11, por lo que en Server verificaremos el backend real antes de aceptar esa plataforma para energía. Una VM puede servir para comprobar instalación y lógica, pero no reemplaza automáticamente las mediciones del hardware físico. [S20, S34]

### Desarrollo aquí y despliegue por Git en el servidor

Git transportará el código y los documentos, no el laboratorio completo. Después de crear el remoto, el servidor hará un clone inicial; en actualizaciones posteriores, un pull controlado. Una campaña registrará el hash del commit ejecutado y no actualizará código mientras esté activa. Para una versión definitiva se podrá fijar una etiqueta o un commit concreto.

La primera preparación del servidor tendrá tres tareas distintas: instalar dependencias desde un manifiesto de versiones y hashes, crear localmente credenciales y rutas, y preparar la base y su imagen inicial. Los binarios, .venv, MDF, backups, logs y resultados no viajan por git pull. Los datasets se generarán una vez en el servidor nuevo; las restauraciones entre candidatos no implican regenerarlos.

Los scripts usarán rutas relativas al repositorio y un archivo local para la ubicación de datos, por ejemplo en una unidad fuera de sincronización. No dependerán del nombre lucas, de las rutas del runtime de esta aplicación o de carpetas del laboratorio eliminado. El ejecutor y el instalador tendrán comprobaciones idempotentes: una actualización del código no debe reinstalar SQL Server ni recargar datos de forma implícita.

| Entorno | Trabajo | Datos que conserva |
| --- | --- | --- |
| PC actual | Editar, revisar y probar lógica sin hardware experimental | Repositorio y documentación. |
| Windows Server físico | Preparar, ejecutar y medir de forma exclusiva | Dependencias, datos, corridas, checkpoints y manifiestos. |
| Notebook local o Colab | Analizar exportaciones y producir figuras | Copias identificadas de resultados, sin credenciales. |

El primer paso después del clone será obtener el inventario del destino y verificar energía antes de una carga grande. Esto evita fijar límites de memoria con datos de otra PC o descubrir al final que el backend energético no permite sostener la conclusión prevista. El estado actual del repositorio es documentación y planificación: el instalador y el ejecutor de benchmarks se implementarán después de cerrar estas decisiones.

## 13 Estimación de tiempo y costo experimental

La duración se calcula a partir de corridas reales, no de cuántas generaciones aparenta tener el algoritmo. Una configuración global se evalúa en seis cargas. Repeticiones, métodos y semillas multiplican el costo.

```
B = configuraciones × workloads × repeticiones × métodos × semillas
controles = techo(fracción_controles × B)
tiempo_horas = (B + controles) × minutos_por_corrida / 60
minutos_por_corrida = preparación + calentamiento + medición + cierre
```

Para los siguientes ejemplos se supone un promedio de ocho minutos por corrida: cinco de medición, dos de calentamiento y uno de preparación, restauración y cierre. Es una división ilustrativa del total; el orden operativo es el de la sección 9. Una restauración lenta, una ejecución con N fijo más larga o memoria que tarda en estabilizarse pueden elevarlo. No se han medido estos tiempos en el nuevo laboratorio.

### Cuánto cuesta explorar combinaciones

Un factorial completo de dos niveles para seis parámetros contiene 64 configuraciones. A–F con tres repeticiones implican 1.152 corridas y 153,6 horas a ocho minutos, sin controles ni instalación. Para el ejemplo de 2.304 combinaciones de la sección 11, el mismo cálculo sube a 41.472 corridas y 5.529,6 horas. Ese crecimiento justifica una búsqueda con presupuesto y filtros de aplicabilidad.

| Actividad | Corridas base | Controles adicionales | Horas a 8 min |
| --- | --- | --- | --- |
| Primera prueba C con tres límites de memoria y tres réplicas | 9 | 0 | 1,2 |
| Caracterización OFAT máxima de la sección 8 | 216 | 22 | 31,7 |
| Búsqueda de 30 configuraciones, un método y una semilla en A–F | 180 | 18 | 26,4 |
| Búsqueda de 60 configuraciones, un método y una semilla en A–F | 360 | 36 | 52,8 |
| Confirmar base y tres finalistas en A–F, cinco réplicas | 120 | 12 | 17,6 |

Los controles del ejemplo son corridas de referencia equivalentes al 10 % de las corridas base, redondeadas hacia arriba. La base incluida en una población no sustituye necesariamente a controles temporales intercalados. No se presume una mejora significativa a partir de una sola réplica de búsqueda.

### Tres alcances posibles

| Alcance | Búsqueda y confirmación | Horas de máquina | Sesiones de 3 h |
| --- | --- | --- | --- |
| Demostración de funcionamiento | GA y aleatorio, 30 configuraciones cada uno, una semilla; confirmación común | 70,4 | 24 |
| Comparación intermedia | GA, aleatorio y bayesiano, 60 configuraciones cada uno, una semilla; confirmación común | 176,0 | 59 |
| Comparación con repetición de búsqueda | Los tres métodos, 60 configuraciones y tres semillas por método; confirmación común | 492,8 | 165 |

Una demostración con una semilla no permite afirmar superioridad general del algoritmo. La confirmación común supone un conjunto máximo de tres finalistas seleccionados y la base. Si se confirma un finalista diferente por cada semilla, aumenta el número de configuraciones finales y se debe recalcular el presupuesto. No elegiremos solo la mejor semilla para ocultar búsquedas peores.

Los escenarios no incluyen instalación, calibración, caracterización OFAT, pruebas complementarias ni fallos. Agregar 25 % de contingencia lleva las cifras principales a 88, 220 y 616 horas, respectivamente. A tres horas disponibles por día y cinco días por semana, solo esas reservas equivalen aproximadamente a 5,9, 14,7 y 41,1 semanas. No es necesario comprometer desde el inicio la campaña mayor.

Al usar otra PC física dedicada, tres horas dejan de ser necesariamente el límite diario de ejecución: el controlador puede continuar sin interacción una vez validado. Con ocho horas por día y cinco días por semana, las mismas reservas corresponden a unas 2,2, 5,5 y 15,4 semanas. Una máquina dedicada reduce la espera de calendario, no las horas de benchmark. La instalación, el desarrollo y las pruebas iniciales siguen requiriendo atención; no se habilitará una campaña larga antes de comprobar parada y reanudación.

Los tiempos escalan: a cinco minutos por corrida se multiplican por 5/8; a doce, por 12/8. La búsqueda más amplia sería 308 horas con cinco minutos o 739,2 con doce, antes de contingencia. El primer piloto debe medir preparación y duración real por workload para reemplazar este promedio por una suma específica de A–F.

### Tiempo humano y camino recomendado

Como reserva de planificación, separaríamos entre 4 y 8 horas de trabajo para instalación e inventario, 8 a 16 para construir y revisar el ejecutor, y 4 a 8 para calibración y pruebas de integración, más la carga de datos. Son estimaciones de trabajo, no plazos certificados. La disponibilidad y compatibilidad del backend energético pueden cambiar la primera etapa.

Recomendamos empezar con instalación, sensor y nueve corridas C de memoria, después cubrir A–F y revisar aplicabilidad. Solo con esos resultados se elige un presupuesto de búsqueda. Se puede trabajar por sesiones de tres horas porque el estado queda persistido; una campaña rigurosa completa no cabe en una tarde.

### Energía invertida en encontrar el ahorro

El costo del tuning también importa. Si la configuración ahorra delta_e Joules por operación y la campaña consume E_busqueda Joules, el punto de equilibrio simplificado es N_equilibrio = E_busqueda / delta_e, con delta_e positiva y fronteras de medición compatibles. Se registrarán energía de búsqueda, preparación y validación; no se atribuirá rentabilidad energética sin considerar cuántas operaciones futuras aprovecharán la mejora.

## 14 Estadística y comparación justa

Se bloqueará por sesión o día, manteniendo dentro de cada bloque condiciones comparables y aleatorizando el orden cuando el diseño lo permita. Durante una búsqueda adaptativa el algoritmo decide el siguiente candidato; para controlar deriva se intercalarán referencias y se alternará el orden de métodos entre semillas o sesiones. Un bloque completo de confirmación comparará base y finalistas bajo el mismo contexto. [S25]

Se presentarán puntos por corrida, media o mediana elegida de antemano, dispersión e intervalos de confianza de los cambios respecto a la base. Las latencias se tratarán según su distribución y por tipo de operación. No se informará solo el mejor valor. Las fallas no se eliminarán como outliers por resultar incómodas; se aplicarán criterios de invalidez definidos antes de comparar.

Las cinco réplicas iniciales de confirmación no son un número mágico. Con la variabilidad del piloto se definirá un efecto mínimo de interés y se ajustará el número de réplicas. Intervalos amplios, deriva o diferencias del mismo orden que la incertidumbre del sensor impiden declarar un ahorro pequeño. Puede hacerse bootstrap por bloques o un análisis pareado cuando el diseño soporte esos pares; no se remuestrearán operaciones como si fueran réplicas de máquinas.

El análisis de seis cargas y varios candidatos genera múltiples comparaciones. Una prueba primaria agregada y comparaciones secundarias por carga se definirán antes de analizar; si se aplican pruebas de hipótesis múltiples, se indicará su ajuste. La selección del ganador y su confirmación usarán datos diferentes para reducir el sesgo de escoger el mínimo observado.

### Baselines del algoritmo

La configuración base será válida para el equipo y quedará documentada; no se forzará una configuración deliberadamente mala ni se llamará valor de fábrica a uno tomado de una instancia antigua. Todos los métodos compartirán límites, reparación, métricas, datasets, número de clientes y criterios de fallo.

El genético se comparará como mínimo con búsqueda aleatoria dentro del mismo espacio; la comparación más completa añadirá SMAC o una alternativa bayesiana verificada. SMAC proporciona optimización con historial, presupuestos y continuidad; no se afirmará haber implementado OtterTune por usar un modelo bayesiano. [S31]

Se reportarán mejor resultado encontrado frente a evaluaciones, frente a minutos de máquina y, si es posible, frente a energía invertida. Un método con más pruebas o más datos previos no tiene el mismo presupuesto. Si varios métodos comparten un conjunto inicial medido, ese conocimiento y su costo deben declararse. Las configuraciones duplicadas y la reparación cuentan como parte del funcionamiento del método, aunque no requieran una nueva corrida.

## 15 Especificación de los registros

El repositorio alojará protocolo, configuración pública, scripts y análisis. Los datos locales seguirán fuera del historial hasta seleccionar una publicación documentada. Los resultados brutos se conservarán localmente con identidad e integridad; estar ignorados por Git no significa que puedan borrarse durante una campaña.

Cada corrida conservará como mínimo:

- Identidad: run_id, session_id, método, semilla de búsqueda, repetición, fecha y estado.
- Entorno: versión de SO, SQL Server, Java, JDBC, YCSB, CodeCarbon, código y protocolo; hash de los artefactos y del estado de datos.
- Carga: workload, número de clientes, operaciones objetivo, campos, distribución, longitud de scan y opciones de transacción.
- Configuración: valores solicitados, valores efectivos, afinidad traducida y mecanismos observados.
- Resultado: duración, energía total y por componente, backend, operaciones correctas y fallidas por tipo, throughput y latencias.
- Explicación: lecturas físicas y lógicas, escrituras, consumo de memoria, compilaciones, planes, DOP y contadores de actividad relevantes.
- Incidencias: timeout, desconexión, sensor inválido, cambio de estado, actividad externa y motivo de exclusión.

Los contadores acumulativos se guardarán como instantáneas antes y después y se interpretarán como diferencias dentro del intervalo, cuando corresponda. Los planes y las trazas costosas se recogerán con una política fija: instrumentar más a un candidato que a otro puede cambiar la comparación. Una fase diagnóstica separada puede ser preferible para el análisis detallado de mecanismos.

### Estructura propuesta para implementar

```
experimentos/
  README.md
  planificacion/       # presupuestos sin ejecutar benchmarks
  configuracion/      # espacios, protocolos y cargas sin secretos
  scripts/            # instalar, preparar, ejecutar y reanudar
  sql/                # esquema, inventario y aplicación de opciones
  optimizacion/       # GA, aleatorio y alternativa bayesiana
  analisis/           # funciones compartidas y notebooks
```

Los nombres anteriores describen módulos futuros; su presencia en esta especificación no significa que ya estén implementados. Los binarios y datos de trabajo se ubicarán en la ruta local fuera de sincronización que se elija. Un manifiesto relacionará esa ruta con el experimento sin almacenar contraseñas.

## 16 Etapas y criterios de avance

| Etapa | Trabajo | Criterio para avanzar |
| --- | --- | --- |
| 0 Diseño | Acordar objetivo, cobertura, tolerancias y presupuesto | Protocolo versionado y preguntas de investigación claras. |
| 1 Instalación | Entorno aislado y dependencias congeladas | Conexión y operaciones JDBC básicas correctas. |
| 2 Energía | Verificar sensor, alcance y variación | Backend identificado y lecturas interpretables. |
| 3 Datos | Calibrar tamaño y restauración | Estado inicial reproducible y costo medido. |
| 4 Primera sensibilidad | C con memoria y tres réplicas por condición | Flujo completo comprendido y datos válidos. |
| 5 Cobertura | A–F y pruebas de aplicabilidad | Matriz de mecanismos y decisión sobre genes activos. |
| 6 Interacciones | Diseños conjuntos pequeños | Restricciones y dependencias incorporadas al espacio. |
| 7 Búsqueda | GA y comparadores bajo presupuesto | Historial completo y finalistas seleccionados. |
| 8 Confirmación | Corridas independientes y análisis | Efecto con incertidumbre y restricciones por carga. |
| 9 Publicación | Código, datos elegidos y reporte | Procedimiento trazable sin secretos ni dependencias opacas. |

Para la primera sesión práctica se instalarán y verificarán herramientas; no se lanzará automáticamente una campaña completa al terminar. Cada etapa produce un resultado revisable: manifiesto, lectura de sensor, dataset, corrida, tabla comparativa o análisis. Eso permite explicar qué cambió y por qué antes de aumentar la escala.

## 17 Decisiones pendientes antes de implementar

Primero hay que decidir si la tesis pretende demostrar energía eléctrica total mediante un medidor externo o energía de componentes observada o estimada con CodeCarbon. Esa frontera determina qué conclusiones son defendibles, en particular sobre SSD y RAM.

Después se fijarán tolerancias de servicio, tamaño inicial y número de clientes a partir de la calibración, no de las cifras del laboratorio descartado. También se decidirá qué variantes complementarias son necesarias para ad hoc, cursores y paralelismo. La búsqueda principal mantendrá A–F identificados por separado.

Finalmente se elegirá un presupuesto progresivo. La recomendación inicial es completar el evaluador y la caracterización antes de comprometer una comparación de muchas semillas. Si el resultado de aplicabilidad reduce dimensiones, podremos emplear el tiempo ahorrado en mejores repeticiones y confirmación, en vez de sostener un espacio artificialmente grande.

El resultado esperado es un procedimiento reproducible que permita encontrar y evaluar mejoras, y también explicar cuándo no aparecen. La documentación se actualizará con versiones reales, criterios calibrados y resultados a medida que cada etapa concluya.

## 18 Referencias técnicas y académicas

Consultadas el 25 de noviembre de 2026. Los identificadores S corresponden a las citas del texto. Las páginas latest son mutables; la instalación posterior registrará la versión concreta del software y del código que se ejecute.

- **S01** Van Aken, D., Pavlo, A., Gordon, G. J. y Zhang, B. (2017). Automatic Database Management System Tuning Through Large-scale Machine Learning. SIGMOD. DOI 10.1145/3035918.3064029. [Artículo de los autores](https://db.cs.cmu.edu/papers/2017/tuning-sigmod2017.pdf).
- **S02** Zhu, Y. y colaboradores (2017). BestConfig: Tapping the Performance Potential of Systems via Automatic Configuration Tuning. SoCC. [Preprint de los autores](https://arxiv.org/abs/1710.03439).
- **S03** Zhang, J. y colaboradores (2019). An End-to-End Automatic Cloud Database Tuning System Using Deep Reinforcement Learning. SIGMOD. DOI 10.1145/3299869.3300085. [Artículo](https://dbgroup.cs.tsinghua.edu.cn/ligl/papers/sigmod19-cdbtune.pdf).
- **S04** Kanellis, K. y colaboradores (2022). LlamaTune: Sample-Efficient DBMS Configuration Tuning. PVLDB 15(11), 2953–2965. DOI 10.14778/3551793.3551844. [Artículo](https://www.vldb.org/pvldb/vol15/p2953-kanellis.pdf).
- **S05** Trummer, I. (2022). DB-BERT: a Database Tuning Tool that Reads the Manual. [Proyecto del autor y publicaciones](https://itrummer.github.io/dbbert/).
- **S06** Lao, J. y colaboradores (2024). GPTuner: A Manual-Reading Database Tuning System via GPT-Guided Bayesian Optimization. PVLDB 17(8), 1939–1952. [Artículo](https://www.vldb.org/pvldb/vol17/p1939-tang.pdf).
- **S07** Lee, J., Choi, J., Seo, S. y Park, S. (2022). K2vTune: Automatic Database Tuning with Knob Vector Representation. Preprint SSRN 4225456. [Ficha y resumen de los autores](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4225456). Se utiliza la descripción del método del resumen, no resultados cuantitativos del texto completo.
- **S08** Wang, Y., Basu, D., Bourhis, P., Rouvoy, R. y Royer, P. (2026). DOT: Dynamic Knob Selection and Online Sampling for Automated Database Tuning. Preprint arXiv:2603.15540. [Versión consultada](https://arxiv.org/abs/2603.15540).
- **S09** Zhang, X. y colaboradores (2022, revisión del preprint). Facilitating Database Tuning with Hyper-Parameter Optimization: A Comprehensive Experimental Evaluation. [arXiv:2110.12654v4](https://arxiv.org/abs/2110.12654).
- **S10** YCSB. [Core Workloads](https://github.com/brianfrankcooper/YCSB/wiki/Core-Workloads).
- **S11** YCSB 0.17.0. Archivos de referencia de las cargas [A](https://raw.githubusercontent.com/brianfrankcooper/YCSB/0.17.0/workloads/workloada), [B](https://raw.githubusercontent.com/brianfrankcooper/YCSB/0.17.0/workloads/workloadb), [C](https://raw.githubusercontent.com/brianfrankcooper/YCSB/0.17.0/workloads/workloadc), [D](https://raw.githubusercontent.com/brianfrankcooper/YCSB/0.17.0/workloads/workloadd), [E](https://raw.githubusercontent.com/brianfrankcooper/YCSB/0.17.0/workloads/workloade) y [F](https://raw.githubusercontent.com/brianfrankcooper/YCSB/0.17.0/workloads/workloadf).
- **S12** YCSB 0.17.0. [Código JdbcDBClient.java](https://raw.githubusercontent.com/brianfrankcooper/YCSB/0.17.0/jdbc/src/main/java/site/ycsb/db/JdbcDBClient.java).
- **S13** Microsoft Learn. [max degree of parallelism](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/configure-the-max-degree-of-parallelism-server-configuration-option?view=sql-server-ver17).
- **S14** Microsoft Learn. [cost threshold for parallelism](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/configure-the-cost-threshold-for-parallelism-server-configuration-option?view=sql-server-ver17).
- **S15** Microsoft Learn. [Server memory configuration options](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/server-memory-server-configuration-options?view=sql-server-ver17).
- **S16** Microsoft Learn. [optimize for ad hoc workloads](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/optimize-for-ad-hoc-workloads-server-configuration-option?view=sql-server-ver17).
- **S17** Microsoft Learn. [cursor threshold](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/configure-the-cursor-threshold-server-configuration-option?view=sql-server-ver17).
- **S18** Microsoft Learn. [affinity mask](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/affinity-mask-server-configuration-option?view=sql-server-ver17).
- **S19** Microsoft Learn. [ALTER SERVER CONFIGURATION](https://learn.microsoft.com/en-us/sql/t-sql/statements/alter-server-configuration-transact-sql?view=sql-server-ver17).
- **S20** CodeCarbon. [Methodology](https://docs.codecarbon.io/latest/explanation/methodology/).
- **S21** CodeCarbon. [Configure CodeCarbon](https://docs.codecarbon.io/latest/how-to/configuration/).
- **S22** CodeCarbon. [Accuracy and Validation](https://docs.codecarbon.io/latest/explanation/accuracy/).
- **S23** CodeCarbon. [Output Formats](https://docs.codecarbon.io/latest/reference/output/).
- **S24** NIST Engineering Statistics Handbook. [Fractional factorial designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri334.htm).
- **S25** NIST Engineering Statistics Handbook. [Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm).
- **S26** NIST Engineering Statistics Handbook. [Response surface designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri336.htm).
- **S27** pymoo. [Mixed Variable Problem y MixedVariableGA](https://pymoo.org/customization/mixed.html).
- **S28** Deb, K., Pratap, A., Agarwal, S. y Meyarivan, T. (2002). A Fast and Elitist Multiobjective Genetic Algorithm: NSGA-II. IEEE Transactions on Evolutionary Computation 6(2), 182–197. DOI 10.1109/4235.996017. [Artículo](https://web.njit.edu/~horacio/Math451H/download/2002-6-2-DEB-NSGA-II.pdf) e [implementación pymoo](https://pymoo.org/algorithms/moo/nsga2.html).
- **S29** Google Colaboratory. [Preguntas frecuentes y límites](https://research.google.com/colaboratory/faq.html).
- **S30** Google Colaboratory. [Local runtimes](https://research.google.com/colaboratory/local-runtimes.html).
- **S31** SMAC3. [Documentación oficial](https://automl.github.io/SMAC3/latest/).
- **S32** Microsoft Learn. [Server Core y Server with Desktop Experience](https://learn.microsoft.com/en-us/windows-server/get-started/install-options-server-core-desktop-experience).
- **S33** Microsoft Learn. [Install SQL Server on Server Core](https://learn.microsoft.com/en-us/sql/database-engine/install-windows/install-sql-server-on-server-core?view=sql-server-ver17).
- **S34** Microsoft Learn. [SQL Server 2025 hardware and software requirements](https://learn.microsoft.com/en-us/sql/sql-server/install/hardware-and-software-requirements-for-installing-sql-server-2025?view=sql-server-ver17).
