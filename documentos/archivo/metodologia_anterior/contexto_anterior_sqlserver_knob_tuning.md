# CONTEXTO DE TESIS — SQL Server Knob Tuning, Rendimiento y Energía

## 1. Identificación del proyecto

**Tema general:** optimización de configuraciones de Microsoft SQL Server considerando rendimiento y consumo energético.

**Estado actual:** Fase 1 — identificación, clasificación y reducción del espacio de parámetros configurables (*knobs*).

**Objetivo a largo plazo:** construir una metodología que permita identificar qué parámetros configurables de SQL Server impactan realmente en el rendimiento bajo cargas controladas y, posteriormente, utilizar un algoritmo de optimización —preferentemente evolutivo y multiobjetivo— para encontrar configuraciones eficientes en términos de:

- mayor rendimiento;
- menor consumo energético;
- menor latencia;
- mejor equilibrio energía/rendimiento.

La tesis NO debe partir asumiendo que ciertos knobs son los correctos. Primero se debe identificar el universo de configuraciones y demostrar experimentalmente cuáles son relevantes.

---

# 2. Idea central de la investigación

El problema puede representarse conceptualmente como:

```text
Todos los knobs disponibles en SQL Server
            ↓
Filtro técnico / semántico
            ↓
Knobs que pueden influir durante el workload
            ↓
Screening / ranking experimental
            ↓
Knobs realmente relevantes
            ↓
Reducción del espacio de búsqueda
            ↓
Optimización multiobjetivo
            ↓
Configuraciones Pareto-eficientes
            ↓
Rendimiento + Energía
```

La investigación se divide, por tanto, en tres grandes fases.

## Fase 1 — Identificación y selección de knobs

Objetivo:

- identificar qué parámetros configurables existen;
- obtener sus dominios técnicos;
- clasificarlos según CPU, RAM, I/O, concurrencia, paralelismo, red, etc.;
- excluir parámetros irrelevantes para el workload;
- aplicar técnicas de screening/ranking;
- obtener un subconjunto reducido de knobs relevantes.

Resultado esperado:

```text
K_SQLServer
    ↓
K_candidates
    ↓
K_relevant
```

donde:

```text
|K_relevant| << |K_SQLServer|
```

## Fase 2 — Caracterización rendimiento/energía

Para cada configuración relevante se medirán variables como:

- throughput;
- latencia;
- utilización de CPU;
- utilización de memoria;
- I/O;
- tiempo de ejecución;
- energía consumida;
- eventualmente CO2 estimado.

La relación de interés es:

```text
Configuración
     ↓
CPU / RAM / I/O / paralelismo
     ↓
Throughput / Latencia
     ↓
Consumo energético
```

## Fase 3 — Optimización

Se evaluará un algoritmo de optimización, posiblemente evolutivo y multiobjetivo.

Una configuración sería un individuo:

```text
C = [k1, k2, ..., kn]
```

Los objetivos principales podrían ser:

```text
max Throughput(C)
min Energy(C)
```

y eventualmente:

```text
min Latency(C)
```

La salida esperada no necesariamente será una sola configuración óptima, sino un conjunto de soluciones Pareto-eficientes.

---

# 3. Alcance actual de los knobs

Para mantener una frontera experimental clara, el alcance inicial debe concentrarse en:

```text
Server-level configuration knobs
```

es decir, configuraciones a nivel de instancia expuestas por SQL Server mediante:

```sql
sys.configurations
```

y gestionables principalmente mediante:

```sql
sp_configure
```

No incluir inicialmente:

- índices;
- query hints;
- trace flags;
- configuración del sistema operativo;
- parámetros de hardware;
- Resource Governor;
- opciones de conexión;
- configuraciones específicas de base de datos;
- ALTER DATABASE SCOPED CONFIGURATION;
- cambios físicos de diseño;
- particionamiento;
- cambios de esquema.

Estos elementos pueden investigarse después, pero no forman parte del universo inicial.

---

# 4. Inventario oficial de parámetros

La fuente primaria debe ser el propio SQL Server.

Consulta base:

```sql
SELECT
    configuration_id,
    name,
    CAST(minimum AS BIGINT) AS min_value,
    CAST(maximum AS BIGINT) AS max_value,
    CAST(value AS BIGINT) AS configured_value,
    CAST(value_in_use AS BIGINT) AS current_value,
    is_dynamic,
    is_advanced,
    description
FROM sys.configurations
ORDER BY name;
```

Información importante de cada knob:

- nombre;
- identificador;
- mínimo;
- máximo;
- valor configurado;
- valor efectivo;
- si es dinámico;
- si es avanzado;
- descripción.

La vista `sys.configurations` debe utilizarse como fuente reproducible del universo real de parámetros de la versión exacta de SQL Server utilizada.

---

# 5. Tres conceptos de dominio

Para cada knob hay que distinguir tres dominios.

## 5.1 Dominio técnico

Valores aceptados formalmente por SQL Server.

Ejemplo:

```text
MAXDOP ∈ [0, 32767]
```

## 5.2 Dominio razonable

Subconjunto técnicamente razonable según:

- hardware;
- NUMA;
- memoria;
- workload;
- documentación oficial;
- antecedentes académicos.

## 5.3 Dominio experimental

Valores concretos que serán probados.

Ejemplo preliminar:

```text
MAXDOP_exp = {1, 2, 4, 8}
```

IMPORTANTE:

No presentar estos subconjuntos experimentales como recomendaciones oficiales de Microsoft.

---

# 6. Principio metodológico clave

NO seleccionar knobs solo porque existen.

El pipeline correcto debe ser:

```text
sys.configurations
        ↓
Filtro semántico
        ↓
Screening experimental
        ↓
Ranking de importancia
        ↓
Validación
        ↓
Knobs finales
```

Pregunta para cada knob:

> ¿Este parámetro puede influir realmente durante la región medida del workload?

Ejemplo:

`index create memory` probablemente no sea relevante si durante la medición no se crean ni reconstruyen índices.

`optimize for ad hoc workloads` puede ser irrelevante si YCSB utiliza consultas parametrizadas/reutilizables y no genera muchos planes ad-hoc descartables.

---

# 7. Literatura central sobre DBMS knob tuning

## 7.1 Automatic Database Knob Tuning: A Survey

**Autores:** Zhao, X.; Zhou, X.; Li, G.  
**Año:** 2023  
**Publicación:** IEEE Transactions on Knowledge and Data Engineering.

Importancia:

- presenta el tuning de knobs como una línea formal de investigación;
- organiza el problema en selección de knobs, optimización y transferencia de conocimiento;
- sirve como referencia general de estado del arte.

Uso en tesis:

- justificar por qué la selección de knobs es una fase propia;
- estructurar marco teórico;
- comparar métodos existentes.

---

## 7.2 Facilitating Database Tuning with Hyper-Parameter Optimization

**Título completo:** *Facilitating Database Tuning with Hyper-Parameter Optimization: A Comprehensive Experimental Evaluation*  
**Autores:** Zhang et al.  
**Año:** 2022  
**Publicación:** PVLDB 15(9).  
**DOI:** 10.14778/3538598.3538604

Importancia:

estructura el tuning automático como:

```text
Knob Selection
      ↓
Configuration Optimization
      ↓
Knowledge Transfer
```

Evalúa distintas técnicas para determinar importancia de knobs:

- Lasso;
- Gini importance;
- fANOVA;
- Ablation;
- SHAP.

Conclusiones relevantes:

- no todos los knobs importan por igual;
- relaciones entre knobs y rendimiento suelen ser no lineales;
- distintos métodos pueden producir rankings diferentes;
- SHAP obtuvo muy buen desempeño general;
- Gini fue eficiente con pocas muestras;
- Lasso puede sufrir con relaciones no lineales.

Uso en tesis:

- justificar la etapa de ranking;
- comparar técnicas de feature importance;
- evitar depender de un único método.

---

## 7.3 SARD

**Título:** *SARD: A Statistical Approach for Ranking Database Tuning Parameters*  
**Autores:** Debnath, Lilja, Mokbel  
**Año:** 2008  
**Evento:** IEEE ICDE Workshops  
**DOI:** 10.1109/ICDEW.2008.4498279

Importancia:

SARD propone rankear parámetros de tuning mediante un enfoque estadístico.

Utiliza diseño experimental tipo:

```text
Plackett–Burman
```

Ventaja:

permite evaluar efectos principales de muchos factores con un número de experimentos mucho menor que un factorial completo.

Uso en tesis:

puede ser una excelente primera técnica de screening.

Pipeline posible:

```text
Knobs candidatos
     ↓
Plackett–Burman
     ↓
Ranking preliminar
     ↓
Top-N knobs
```

---

## 7.4 Too Many Knobs to Tune?

**Título:** *Too Many Knobs to Tune? Towards Faster Database Tuning by Pre-selecting Important Knobs*  
**Autores:** Kanellis, Alagappan, Venkataraman  
**Año:** 2020  
**Evento:** USENIX HotStorage.

Importancia:

plantea directamente:

> ¿cuántos knobs realmente hacen falta para alcanzar buen rendimiento?

Resultados relevantes:

- en algunos escenarios una pequeña cantidad de knobs captura casi todo el potencial de tuning;
- usa YCSB-A y YCSB-B;
- demuestra que los knobs importantes dependen del workload.

Advertencia:

NO interpretar que siempre deben elegirse cinco knobs.

La conclusión correcta es:

```text
Pocos knobs pueden dominar el rendimiento,
pero cuáles son depende del workload.
```

Uso en tesis:

- justificar reducción dimensional;
- justificar análisis por workload;
- conectar directamente con YCSB.

---

## 7.5 LlamaTune

**Título:** *LlamaTune: Sample-Efficient DBMS Configuration Tuning*  
**Autores:** Kanellis et al.  
**Año:** 2022  
**Publicación:** PVLDB  
**DOI:** 10.14778/3551793.3551844

Importancia:

aborda el problema de espacios enormes de configuración.

Técnicas:

- reducción dimensional;
- bucketization de dominios;
- tratamiento especial de valores particulares;
- sample-efficient tuning;
- integración con optimizadores existentes.

Resultados relevantes:

- hasta 11× menos ejecuciones del workload en algunos escenarios;
- hasta 21 % más throughput frente a ciertos baselines evaluados.

Hallazgo especialmente importante:

Los knobs importantes para un workload no necesariamente funcionan igual en otro.

Ejemplo reportado:

```text
YCSB-A knobs importantes
            ≠
TPC-C knobs importantes
```

También muestra que un ranking automático puede no coincidir con el conjunto realmente más útil.

Uso en tesis:

- justificar validación posterior al ranking;
- justificar reducción del número de evaluaciones;
- justificar que los knobs dependen del workload.

---

## 7.6 OtterTune

**Título:** *OtterTune: Automatic DBMS Tuning Through Large-scale Machine Learning*  
**Autores:** Van Aken et al.  
**Año:** 2017  
**Evento:** SIGMOD  
**DOI:** 10.1145/3035918.3064029

Importancia:

antecedente clásico del tuning automático moderno.

Utiliza ML para:

- seleccionar métricas relevantes;
- transferir conocimiento entre workloads;
- recomendar configuraciones;
- reducir intervención humana.

Uso en tesis:

- antecedente central de tuning automático;
- base conceptual para la fase futura de optimización.

---

# 8. Literatura específica de SQL Server

## 8.1 Automated Tuning of Query Degree of Parallelism via Machine Learning

**Autores:** Fan, Sen, Koutris, Albarghouthi  
**Año:** 2020  
**DOI:** 10.1145/3401071.3401656

Objeto:

tuning del Degree of Parallelism (DOP) en Microsoft SQL Server.

Importancia:

es actualmente el antecedente académico directo más fuerte identificado para un parámetro relacionado con configuración de SQL Server.

Demuestra que:

- diferentes DOP producen distintos resultados;
- el DOP óptimo depende de la consulta y del contexto;
- ML puede predecir un DOP adecuado.

Distinción importante:

```text
DOP != MAXDOP
```

DOP:

grado de paralelismo utilizado por una ejecución concreta.

MAXDOP:

knob que limita el máximo grado de paralelismo permitido.

Uso en tesis:

MAXDOP debe ser considerado knob de prioridad muy alta para screening.

---

## 8.2 Characterizing Resource Sensitivity of Database Workloads

**Autores:** Sen & Ramachandra  
**Año:** 2018  
**Evento:** HPCA  
**Contexto:** Microsoft Research / SQL Server sobre Linux.

Analiza sensibilidad a:

- cores;
- cache;
- main memory;
- storage.

Hallazgo central:

la sensibilidad a recursos cambia significativamente según el workload.

Uso en tesis:

apoya que:

```text
Resource configuration
        ↓
SQL Server performance
```

y que el análisis debe hacerse para cada workload.

También sirve como respaldo para investigar knobs ligados a:

- CPU;
- memoria;
- almacenamiento.

---

## 8.3 A method for evaluating the impact of software configuration parameters on e-commerce sites

**Autores:** Sopitkamol & Menascé  
**Año:** 2005  
**Evento:** ACM WOSP  
**DOI:** 10.1145/1071021.1071027

Importancia:

analiza experimentalmente parámetros de software en un sistema multicapa e incluye configuraciones de SQL Server.

Knob explícitamente mencionado:

```text
Max Worker Threads
```

Uso en tesis:

- antecedente histórico de tratar knobs SQL Server como factores experimentales;
- evidencia para considerar Max Worker Threads en screening.

Limitación:

es un estudio antiguo y no debe extrapolarse directamente a versiones modernas de SQL Server.

---

# 9. Literatura específica de tuning en Microsoft

## 9.1 MLOS

**Título:** *MLOS: An Infrastructure for Automated Software Performance Engineering*  
**Autores:** Curino et al.  
**Año:** 2020  
**DOI:** 10.1145/3399579.3399927

Importancia:

MLOS fue desarrollado dentro de Microsoft para optimización de sistemas y se relaciona explícitamente con SQL Server.

Idea central:

```text
Optimal configuration
    = f(Hardware, Software, Workload)
```

Rechaza implícitamente una estrategia:

```text
one-size-fits-all
```

Uso en tesis:

justifica que los knobs deben estudiarse en:

- hardware concreto;
- versión concreta de SQL Server;
- workload concreto.

---

# 10. Literatura energía/rendimiento

Aunque la tesis todavía está en Fase 1, estas referencias sirven para justificar la dirección futura.

## 10.1 Exploring Power-Performance Tradeoffs in Database Systems

**Autores:** Xu, Tu, Wang  
**Año:** 2010  
**Evento:** IEEE ICDE.

Objeto:

estudiar compromisos entre:

```text
Power
vs
Performance
```

en sistemas de bases de datos.

Uso futuro:

fundamentar la función multiobjetivo energía/rendimiento.

---

## 10.2 Power-Aware DBMS: Potential and Challenges

**Autores:** Tu, Wang, Xu  
**Año:** 2011  
**Evento/Publicación:** SSDBM / Springer.

Idea relevante:

un DBMS power-aware debería poder ajustar configuraciones de forma dinámica para satisfacer objetivos simultáneos de:

- energía;
- rendimiento.

Uso futuro:

conecta directamente con la futura optimización multiobjetivo.

---

## 10.3 Energy-Efficient Database Systems: A Systematic Survey

**Autores:** Guo et al.  
**Publicación:** ACM Computing Surveys  
**DOI:** 10.1145/3538225

Uso:

- marco teórico sobre energía en DBMS;
- identificación de técnicas de eficiencia energética;
- respaldo de la importancia del problema.

---

# 11. Knobs SQL Server identificados hasta ahora

IMPORTANTE:

Esta lista NO representa todavía los knobs finales.

Representa candidatos que merecen llegar a la fase de screening.

## 11.1 MAXDOP

Nombre:

```text
max degree of parallelism
```

Área:

- CPU;
- paralelismo;
- worker threads.

Prioridad:

```text
MUY ALTA
```

Motivos:

- evidencia académica directa sobre DOP;
- documentación oficial extensa;
- relación clara con utilización de CPU;
- altamente relevante para energía y rendimiento.

---

## 11.2 Cost Threshold for Parallelism

Nombre:

```text
cost threshold for parallelism
```

Área:

- CPU;
- optimizador;
- paralelismo.

Prioridad:

```text
ALTA
```

Función:

controla cuándo el optimizador comienza a considerar un plan paralelo.

Interacción conceptual:

```text
Cost Threshold
       ↓
¿considerar paralelismo?
       ↓
MAXDOP
       ↓
¿cuánto paralelismo permitir?
```

Importante:

Microsoft establece que el default 5 es un punto de partida, no una recomendación universal.

---

## 11.3 Max Server Memory

Nombre:

```text
max server memory (MB)
```

Área:

- RAM;
- buffer pool;
- cache;
- I/O indirecto.

Prioridad:

```text
ALTA
```

Motivos:

- puede alterar presión de memoria;
- puede modificar actividad de disco;
- relevante para throughput;
- potencialmente relevante para energía.

---

## 11.4 Min Server Memory

Nombre:

```text
min server memory (MB)
```

Área:

- RAM.

Prioridad:

```text
MEDIA
```

Debe llegar al screening si existe razón técnica para pensar que el comportamiento de memoria mínima puede afectar el workload.

---

## 11.5 Min Memory per Query

Nombre:

```text
min memory per query (KB)
```

Área:

- memoria por consulta;
- sorts;
- hashes;
- concurrencia.

Prioridad:

```text
MEDIA
```

Microsoft indica que aumentarlo puede beneficiar algunas consultas pero también aumentar competencia por memoria.

---

## 11.6 Max Worker Threads

Nombre:

```text
max worker threads
```

Área:

- CPU;
- concurrencia;
- scheduling;
- workers.

Prioridad:

```text
MEDIA
```

Antecedente académico:

Sopitkamol & Menascé (2005).

Importante:

default 0 implica administración automática.

---

## 11.7 Optimize for Ad Hoc Workloads

Nombre:

```text
optimize for ad hoc workloads
```

Área:

- plan cache;
- memoria;
- compilación.

Prioridad:

```text
CONDICIONAL
```

Puede ser relevante solo si el workload produce muchos planes ad-hoc de un solo uso.

Si YCSB reutiliza consultas parametrizadas:

```text
probablemente relevancia baja
```

---

## 11.8 Network Packet Size

Nombre:

```text
network packet size (B)
```

Área:

- red;
- CPU;
- transferencia.

Prioridad:

```text
BAJA / CONDICIONAL
```

Puede descartarse si:

- cliente y SQL Server corren localmente;
- red no es bottleneck;
- operaciones son pequeñas.

---

## 11.9 Recovery Interval

Nombre:

```text
recovery interval (min)
```

Área:

- checkpoints;
- I/O;
- recovery.

Prioridad:

```text
BAJA / CONDICIONAL
```

Solo interesa si checkpoints afectan claramente el workload.

---

## 11.10 Index Create Memory

Nombre:

```text
index create memory (KB)
```

Área:

- memoria;
- creación/reconstrucción de índices.

Prioridad:

```text
EXCLUIR INICIALMENTE
```

Motivo:

si la región medida no crea/reconstruye índices, este knob no participa en el workload.

---

# 12. Tabla preliminar de prioridad

| Knob | CPU | RAM | I/O | Paralelismo | Evidencia académica SQL Server | Prioridad |
|---|---:|---:|---:|---:|---|---|
| MAXDOP | Sí | No | Indirecto | Sí | Directa | Muy alta |
| Cost Threshold | Sí | No | Indirecto | Sí | Indirecta vía DOP | Alta |
| Max Server Memory | Indirecto | Sí | Sí | No | Resource sensitivity | Alta |
| Min Memory per Query | Indirecto | Sí | Indirecto | No | No directa | Media |
| Max Worker Threads | Sí | Indirecto | No | Sí | Sí, antigua | Media |
| Min Server Memory | No | Sí | Indirecto | No | No directa | Media |
| Optimize for Ad Hoc | Sí | Sí | No | No | No directa | Condicional |
| Network Packet Size | Sí | No | No | No | No directa | Baja |
| Recovery Interval | Sí | No | Sí | No | No directa | Baja |
| Index Create Memory | No | Sí | Sí | No | No relevante | Excluir |

---

# 13. Screening experimental propuesto

Todavía no decidido definitivamente, pero la literatura sugiere un enfoque en varias etapas.

## Paso A — Inventario

Obtener todos los knobs desde:

```sql
sys.configurations
```

## Paso B — Filtro semántico

Clasificar cada knob según:

- mecanismo;
- recurso;
- posibilidad real de afectar el workload;
- dependencia de eventos no presentes;
- necesidad de reinicio;
- riesgo operacional.

Resultado:

```text
K_candidates
```

## Paso C — Diseño de screening barato

Candidato principal:

```text
Plackett–Burman
```

inspirado en SARD.

Objetivo:

estimar efectos principales de muchos parámetros utilizando pocas ejecuciones.

Resultado:

```text
ranking_preliminar
```

## Paso D — Modelo no lineal

Con las observaciones generadas:

- Random Forest;
- Gini importance;
- fANOVA;
- SHAP.

Objetivo:

capturar relaciones no lineales.

## Paso E — Validación

Probar conjuntos:

```text
Top-3
Top-5
Top-8
...
```

y medir cuánto rendimiento potencial se pierde respecto de un conjunto mayor.

No asumir que N=5 es universal.

---

# 14. YCSB

YCSB será el generador principal de workloads.

Motivos:

- literatura previa lo utiliza para tuning;
- permite workloads reproducibles;
- configurable;
- produce throughput y latencias;
- permite separar patrones de acceso.

Posible estrategia:

```text
YCSB-A → ranking_A
YCSB-B → ranking_B
YCSB-C → ranking_C
...
```

Luego analizar:

```text
K_A ∩ K_B ∩ K_C
```

para identificar knobs robustamente importantes.

También:

```text
K_A - K_B
```

para detectar knobs específicos del workload.

---

# 15. Métricas de rendimiento previstas

Primarias:

- throughput;
- average latency;
- p95 latency;
- p99 latency;
- tiempo total.

Secundarias:

- CPU%;
- RAM;
- logical reads;
- physical reads;
- writes;
- waits;
- worker utilization;
- I/O;
- cache behavior.

Fuentes posibles:

- YCSB;
- SQL Server DMVs;
- Performance Monitor;
- Extended Events;
- First Responder Kit como apoyo diagnóstico.

---

# 16. First Responder Kit

Proyecto:

```text
Brent Ozar Unlimited — SQL Server First Responder Kit
```

Utilidades principales:

```text
sp_Blitz
sp_BlitzCache
sp_BlitzFirst
sp_BlitzIndex
```

Rol correcto:

```text
diagnóstico complementario
```

NO utilizarlo como fuente primaria para:

- dominios oficiales;
- definición formal de parámetros;
- recomendaciones académicas.

La fuente primaria para configuración debe seguir siendo:

```text
Microsoft Learn
+
sys.configurations
```

---

# 17. Consideraciones de reproducibilidad

Cada ejecución debe registrar:

- versión exacta de SQL Server;
- edición;
- sistema operativo;
- CPU;
- cantidad de cores/logical processors;
- RAM;
- storage;
- configuración NUMA;
- versión de YCSB;
- workload;
- dataset;
- concurrencia;
- duración;
- warm-up;
- configuración exacta de knobs;
- valores efectivos (`value_in_use`);
- métricas;
- energía;
- timestamp;
- semilla aleatoria cuando aplique.

---

# 18. Control experimental

Debe evitarse que variables externas contaminen resultados.

Posibles controles:

- cerrar procesos innecesarios;
- estabilizar temperatura;
- evitar tareas del sistema;
- controlar power plan;
- mantener misma máquina;
- misma versión;
- mismo dataset;
- mismo workload;
- mismo orden o randomizar orden de experimentos;
- warm-up consistente;
- varias repeticiones.

---

# 19. Problema del tamaño del espacio

Si tenemos:

```text
6 knobs
```

con:

```text
5 valores cada uno
```

entonces:

```text
5^6 = 15,625 configuraciones
```

Esto hace inviable una búsqueda exhaustiva.

De ahí la necesidad de:

```text
screening
+
reducción dimensional
+
optimización inteligente
```

---

# 20. Futura optimización multiobjetivo

No implementar todavía.

Cuando `K_relevant` esté definido:

```text
C = [k1, k2, ..., kn]
```

Objetivos:

```text
f1(C) = maximize throughput
f2(C) = minimize energy
```

Opcional:

```text
f3(C) = minimize latency
```

Salida:

```text
Pareto Front
```

Ejemplo conceptual:

| Config | Throughput | Energy |
|---|---:|---:|
| A | 10000 ops/s | 900 J |
| B | 9800 ops/s | 700 J |
| C | 9200 ops/s | 550 J |

B puede ser preferible a A aunque tenga 2 % menos rendimiento si reduce energía alrededor de 22 %.

---

# 21. Algoritmos futuros candidatos

NO elegir todavía.

Investigar más adelante:

- NSGA-II;
- NSGA-III;
- SPEA2;
- MOEA/D;
- Bayesian Optimization multiobjetivo;
- Genetic Algorithms;
- Differential Evolution;
- CMA-ES;
- Reinforcement Learning.

NSGA-II parece conceptualmente adecuado por tratar problemas multiobjetivo y producir un Pareto front, pero debe compararse con otras alternativas antes de adoptarlo.

---

# 22. Preguntas de investigación preliminares

## RQ1

¿Qué parámetros configurables de Microsoft SQL Server presentan mayor influencia sobre el rendimiento bajo workloads controlados?

## RQ2

¿La importancia relativa de los knobs cambia según el tipo de workload?

## RQ3

¿Cómo afectan las configuraciones de los knobs relevantes al rendimiento y al consumo energético?

## RQ4

¿Puede un algoritmo de optimización multiobjetivo encontrar configuraciones Pareto-eficientes utilizando significativamente menos evaluaciones que una búsqueda exhaustiva?

---

# 23. Hipótesis posibles

## H1

Un subconjunto reducido de knobs explica la mayor parte de la variabilidad del rendimiento para un workload dado.

## H2

El conjunto de knobs más importante depende del workload.

## H3

Existen configuraciones que sacrifican una pequeña cantidad de rendimiento a cambio de reducciones importantes de energía.

## H4

Un algoritmo multiobjetivo puede aproximar el frente de Pareto con muchas menos evaluaciones que una búsqueda exhaustiva.

---

# 24. Research gap potencial

Todavía NO afirmar formalmente como gap definitivo.

Hasta ahora se observa:

```text
Muchísima literatura:
DBMS tuning → performance

Literatura existente:
DBMS → energy

Menos evidencia encontrada:
SQL Server server-level knobs
+
knob selection
+
performance
+
energy
+
multiobjective optimization
```

La posible contribución podría encontrarse en esa intersección.

Antes de declararlo formalmente debe hacerse revisión sistemática más rigurosa.

---

# 25. Bibliografía núcleo

## DBMS tuning / knob selection

1. Zhao, X.; Zhou, X.; Li, G.  
   *Automatic Database Knob Tuning: A Survey*.  
   IEEE TKDE, 2023.

2. Zhang et al.  
   *Facilitating Database Tuning with Hyper-Parameter Optimization: A Comprehensive Experimental Evaluation*.  
   PVLDB, 2022.  
   DOI: 10.14778/3538598.3538604.

3. Debnath, Lilja, Mokbel.  
   *SARD: A Statistical Approach for Ranking Database Tuning Parameters*.  
   IEEE ICDE Workshops, 2008.  
   DOI: 10.1109/ICDEW.2008.4498279.

4. Kanellis, Alagappan, Venkataraman.  
   *Too Many Knobs to Tune? Towards Faster Database Tuning by Pre-selecting Important Knobs*.  
   USENIX HotStorage, 2020.

5. Kanellis et al.  
   *LlamaTune: Sample-Efficient DBMS Configuration Tuning*.  
   PVLDB, 2022.  
   DOI: 10.14778/3551793.3551844.

6. Van Aken et al.  
   *OtterTune: Automatic DBMS Tuning Through Large-scale Machine Learning*.  
   SIGMOD, 2017.  
   DOI: 10.1145/3035918.3064029.

## SQL Server

7. Fan, Sen, Koutris, Albarghouthi.  
   *Automated Tuning of Query Degree of Parallelism via Machine Learning*.  
   2020.  
   DOI: 10.1145/3401071.3401656.

8. Sen, Ramachandra.  
   *Characterizing Resource Sensitivity of Database Workloads*.  
   HPCA, 2018.

9. Sopitkamol, Menascé.  
   *A method for evaluating the impact of software configuration parameters on e-commerce sites*.  
   ACM WOSP, 2005.  
   DOI: 10.1145/1071021.1071027.

10. Curino et al.  
    *MLOS: An Infrastructure for Automated Software Performance Engineering*.  
    2020.  
    DOI: 10.1145/3399579.3399927.

## Energía

11. Xu, Tu, Wang.  
    *Exploring Power-Performance Tradeoffs in Database Systems*.  
    IEEE ICDE, 2010.

12. Tu, Wang, Xu.  
    *Power-Aware DBMS: Potential and Challenges*.  
    SSDBM, 2011.

13. Guo et al.  
    *Energy-Efficient Database Systems: A Systematic Survey*.  
    ACM Computing Surveys.  
    DOI: 10.1145/3538225.

---

# 26. Fuentes oficiales Microsoft relevantes

Consultar y citar siempre la documentación oficial para comportamiento y dominios.

## Configuración general

- `sys.configurations`
- `sp_configure`
- Server Configuration Options

## Knobs importantes

- max degree of parallelism (MAXDOP)
- cost threshold for parallelism
- max server memory
- min server memory
- min memory per query
- max worker threads
- optimize for ad hoc workloads
- network packet size
- recovery interval
- index create memory

No tratar un blog o First Responder Kit como sustituto de Microsoft Learn para definir formalmente estos parámetros.

---

# 27. Tareas inmediatas para Codex

## Tarea 1 — Inventariar knobs

Crear script SQL que exporte `sys.configurations`.

Salida ideal CSV/JSON:

```text
configuration_id
name
minimum
maximum
configured_value
current_value
is_dynamic
is_advanced
description
```

## Tarea 2 — Clasificación

Crear archivo estructurado:

```json
{
  "name": "max degree of parallelism",
  "category": ["cpu", "parallelism"],
  "priority": "very_high",
  "reboot_required": false,
  "experimental_candidate": true
}
```

## Tarea 3 — Filtro semántico

Agregar reglas para marcar knobs como:

```text
include
conditional
exclude
```

y registrar justificación.

## Tarea 4 — Runner experimental

Preparar arquitectura que pueda:

1. aplicar una configuración;
2. verificar `value_in_use`;
3. ejecutar YCSB;
4. recopilar métricas;
5. guardar resultado;
6. restaurar configuración base;
7. repetir.

## Tarea 5 — Dataset experimental

Cada ejecución debería producir algo tipo:

```json
{
  "experiment_id": "...",
  "workload": "workloada",
  "knobs": {
    "max degree of parallelism": 4,
    "cost threshold for parallelism": 50
  },
  "metrics": {
    "throughput": 0,
    "avg_latency": 0,
    "p95_latency": 0,
    "p99_latency": 0,
    "energy_j": 0,
    "cpu_avg": 0,
    "ram_avg": 0
  }
}
```

## Tarea 6 — Screening

Implementar inicialmente soporte para:

- Plackett–Burman;
- Random Forest;
- Gini importance;
- SHAP;
- fANOVA.

No decidir todavía cuál será el método final.

---

# 28. Principios que NO deben romperse

1. No elegir knobs arbitrariamente.
2. No afirmar que un valor experimental es una recomendación oficial.
3. No asumir que los knobs importantes para un workload sirven para otro.
4. No confundir DOP con MAXDOP.
5. No mezclar todavía índices/query tuning con server configuration tuning.
6. No buscar la combinación óptima antes de reducir el espacio.
7. No usar First Responder Kit como fuente oficial.
8. Siempre registrar `value_in_use`.
9. Siempre documentar hardware, workload y versión.
10. Toda conclusión sobre impacto debe salir de mediciones reproducibles.

---

# 29. Estado actual resumido

Actualmente la tesis está en:

```text
FASE 1 — IDENTIFICAR Y ACOTAR KNOBS
```

Lo que ya se sabe:

- SQL Server expone oficialmente los knobs mediante `sys.configurations`.
- La literatura demuestra que no todos los knobs afectan rendimiento por igual.
- El conjunto relevante depende del workload.
- Debe hacerse screening antes de optimizar.
- MAXDOP tiene evidencia académica directa fuerte.
- Cost Threshold y memoria tienen fundamento técnico fuerte.
- Max Worker Threads tiene antecedente experimental histórico.
- YCSB es adecuado para caracterizar diferencias entre workloads.
- SARD/Plackett–Burman es un buen candidato para screening barato.
- SHAP/Gini/fANOVA pueden complementar el ranking.
- La fase futura será energía/rendimiento multiobjetivo.

La prioridad inmediata NO es crear un algoritmo evolutivo.

La prioridad inmediata es:

```text
1. extraer todos los knobs;
2. clasificarlos;
3. filtrar los irrelevantes;
4. diseñar screening;
5. ejecutar YCSB;
6. determinar K_relevant.
```

Solo después:

```text
K_relevant
    ↓
multiobjective optimization
    ↓
Pareto front
```

---

# 30. Frase guía del proyecto

> No se busca asumir cuáles parámetros de SQL Server son importantes, sino identificar experimentalmente, a partir del espacio oficial de configuración y bajo workloads controlados, qué subconjunto de knobs explica la mayor parte de la variación del rendimiento, para posteriormente optimizar el compromiso entre rendimiento y consumo energético.

