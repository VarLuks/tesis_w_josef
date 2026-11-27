# Tesis: eficiencia energética en SQL Server

Repositorio de Lucas Vargas y José Ramirez, Universidad Nacional de Asunción.

En la PC de desarrollo, el proyecto está en `%USERPROFILE%\Desktop\Tesis`, fuera de OneDrive. El Escritorio visible tiene un acceso directo llamado **Tesis (local)**. Las corridas se guardan en `%USERPROFILE%\Desktop\Resultados`, con una subcarpeta por nombre; el acceso **Resultados** abre esa carpeta. El entorno y las herramientas siguen en `%LOCALAPPDATA%\TesisEnergia\desarrollo`. Ver el [registro del traslado](documentos/organizacion/traslado_escritorio_2026-11-25.md).

El proyecto reúne documentación, bibliografía, entregables y scripts de la tesis. El 25 de noviembre de 2026 se reinició la parte práctica por decisión de los autores. La nueva implementación ya tiene entorno de desarrollo, ejecutor y optimizador verificables; la integración y las mediciones reales se harán en el servidor dedicado.

## Estructura

| Carpeta | Contenido |
| --- | --- |
| `referencias/` | Bibliografía externa con nombres descriptivos y catálogo. |
| `documentos/tesis/` | Documento inicial conservado como antecedente. |
| `documentos/tecnica/` | Protocolo vigente de medición, automatización y optimización. |
| `documentos/presentaciones/` | Última versión recibida de la presentación de selección de parámetros. |
| `documentos/fuentes/` | Contenido editable y archivos usados para generar documentos. |
| `documentos/archivo/` | Guías y fuentes de informes anteriores, conservadas como antecedentes. |
| `documentos/organizacion/` | Registro de reorganización y hashes de los archivos conservados. |
| `entregables/documentos/` | Documentos finales generados. |
| `entregables/presentaciones/` | Presentaciones finales en PDF y PowerPoint. |
| `entregables/archivo/` | Informes y presentaciones del laboratorio anterior. |
| `experimentos/` | Preparación reproducible, ejecutor YCSB/CodeCarbon, optimizador, pruebas y guía de uso. |

## Documentos principales

- [Versión actual recibida](documentos/presentaciones/2026-10-16_seleccion_parametros_version_actual.pdf): PDF de nueve diapositivas fechado el 16 de octubre de 2026, recibido el 25 de noviembre. Conserva el contenido enviado por el autor, incluidos los pendientes de revisión.
- [Documento inicial](documentos/tesis/originales/2026-10-14_inicio_tesis.pdf).
- [Documento inicial con tablas corregidas](entregables/documentos/inicio_tesis_tablas_corregidas.pdf).
- [Presentación de fundamento teórico en PowerPoint](entregables/presentaciones/seleccion_parametros_fundamento_teorico.pptx) y [PDF](entregables/presentaciones/seleccion_parametros_fundamento_teorico.pdf): versión alternativa de 16 diapositivas elaborada durante el trabajo previo.
- [Catálogo bibliográfico](referencias/README.md).

## Estado de la parte práctica

Está disponible el [protocolo técnico de experimentación y optimización](documentos/tecnica/protocolo_experimental_ycsb_codecarbon_evolutivo.md), con su [PDF](entregables/documentos/protocolo_experimental_ycsb_codecarbon_evolutivo.pdf), y la [planificación con calculadora de tiempos](experimentos/planificacion/README.md).

El seguimiento del servidor se mantiene en la [bitácora del laboratorio](documentos/tecnica/bitacora_laboratorio.md). La [guía de recopilación de evidencias](documentos/tecnica/guia_recopilacion_evidencias.md) define datos, archivos y observaciones que se necesitan para el documento oficial. Se recibieron el inventario y la preparación satisfactoria del servidor. Su sondeo fue rechazado al detectar `cpu_load` con una referencia genérica de 8 W, y la consulta directa de EMI devolvió lista vacía y lectura no disponible. Se evalúa un medidor externo para conservar ese equipo; la PC de desarrollo tiene una detección EMI preliminar favorable, todavía sin calificar como equipo experimental. La integración SQL sigue pendiente.

La PC actual se usará para desarrollar. La ejecución se hará en otra PC física dedicada con Windows Server y Desktop Experience, mediante el repositorio y preparación local. El inventario reporta Windows Server 2025, AMD A9-9425 con dos CPU lógicas, 7,468 GiB de RAM y HDD. La verificación energética sigue pendiente; sus recursos no se suponen iguales a los de desarrollo.

Las seis variables candidatas son `max degree of parallelism`, `cost threshold for parallelism`, `max server memory (MB)`, `optimize for ad hoc workloads`, `cursor threshold` y `affinity mask`. Su selección es provisional: las pruebas futuras deberán comprobar que la carga active sus mecanismos y determinar sus efectos energéticos.

Los documentos en carpetas `archivo/` pertenecen a etapas anteriores. Sus resultados, configuraciones, versiones y comandos no constituyen la base del nuevo laboratorio. No se conservan corridas, datasets, copias de bases ni instalaciones anteriores en este repositorio.

La [guía operativa de los scripts](experimentos/README.md) contiene los comandos para ambas computadoras. En esta PC se preparó el perfil de desarrollo y se verificaron pruebas y simulaciones. En el servidor ya hay Windows Server con Desktop Experience; falta instalar SQL Server mediante el script de la instancia aislada. El primer paso allí es inventariar, preparar dependencias y comprobar el sensor antes de cargar datos. El GA evalúa configuraciones en el servidor; no requiere entrenar una red en esta PC ni usar Colab.

## Uso con GitHub

El repositorio está organizado para versionar documentos, fuentes y scripts. `.gitignore` excluye credenciales, entornos virtuales, herramientas descargadas, archivos de bases de datos, resultados locales y temporales. Los resultados que se decida publicar deberán pasar explícitamente a una carpeta de entregables documentada.

Repositorio: [VarLuks/tesis_w_josef](https://github.com/VarLuks/tesis_w_josef), rama `main`. El remoto `origin` usa `https://github.com/VarLuks/tesis_w_josef.git`.

En el servidor, con Git instalado, clonar una sola vez en una carpeta local fuera de OneDrive:

```powershell
git clone https://github.com/VarLuks/tesis_w_josef.git C:\Proyectos\Tesis
cd C:\Proyectos\Tesis
.\experimentos\scripts\inventariar_equipo.ps1
```

Después de revisar el inventario, continuar con la [preparación del servidor](experimentos/README.md#2-preparar-el-servidor-donde-falta-sql-server). Clonar obtiene fuentes y documentación; las dependencias, el perfil local y la base se preparan en ese equipo.

Para recibir cambios posteriores, únicamente entre campañas:

```powershell
cd C:\Proyectos\Tesis
git pull --ff-only
```

El registro de los archivos conservados está en [archivos_conservados.csv](documentos/organizacion/archivos_conservados.csv) y el detalle del reinicio en [limpieza_2026-11-25.md](documentos/organizacion/limpieza_2026-11-25.md).
