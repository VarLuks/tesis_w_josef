# Traslado del proyecto fuera de OneDrive

Fecha: 25 de noviembre de 2026. Traslado solicitado por el usuario para ejecutar desde una carpeta local del Escritorio.

| Elemento | Ubicación |
| --- | --- |
| Proyecto completo, incluidos Git, documentos, referencias, entregables, scripts y perfiles locales | `C:\Users\lucas\Desktop\Tesis` |
| Entorno, herramientas portables y resultados | `C:\Users\lucas\AppData\Local\TesisEnergia\desarrollo` |
| Simulaciones | Subcarpeta `simulaciones` de la raíz anterior |

El Escritorio visible de Windows está redirigido a `C:\Users\lucas\OneDrive\Desktop`. Se crearon allí los accesos directos **Tesis (local)** y **Resultados tesis (local)**; solo los accesos directos se sincronizan, no los archivos a los que apuntan. No se cambió la configuración de OneDrive ni del Escritorio de Windows.

Se verificaron los 282 archivos previos al traslado mediante SHA-256 en destino. El manifiesto original queda en la raíz local del entorno con el nombre `traslado_proyecto_2026-11-25.json`. La ubicación original `C:\Users\lucas\OneDrive\Documentos\Tesis` conserva únicamente una estructura vacía de directorios: no tiene archivos. El control automático rechazó eliminar esa estructura; no se forzó su retirada.

Se mantuvo la raíz del entorno para conservar las rutas de dependencias, configuraciones y campañas existentes. No se alteraron resultados ni identidades de experimentos. Desde la nueva ubicación funcionaron `doctor`, las 39 pruebas automatizadas y la detección del repositorio Git. No se ejecutaron nuevas simulaciones ni mediciones por este traslado.

Para que el usuario ejecute su primera simulación:

```powershell
Set-Location 'C:\Users\lucas\Desktop\Tesis'
.\experimentos\lab.ps1 -Perfil Desarrollo -Accion simular -Metodo ga -Nombre primera_prueba_lucas
```

Su salida se guardará en `C:\Users\lucas\AppData\Local\TesisEnergia\desarrollo\simulaciones\primera_prueba_lucas`.

## Actualización posterior: carpeta Resultados

El mismo día, por solicitud del usuario, las ocho campañas existentes se trasladaron a `C:\Users\lucas\Desktop\Resultados`, directamente en subcarpetas con sus nombres. Se comprobaron los 4.246 archivos previos mediante SHA-256, conservando los contenidos. El manifiesto se guarda en la raíz del entorno como `traslado_resultados_2026-11-25.json`. Después se añadió el CSV descriptivo de `primera_prueba_lucas`.

El perfil local ahora usa `results_dir` para todas las salidas de campañas. Entorno, herramientas, planes y datos conservan sus rutas. La ubicación antigua `simulaciones` es un enlace de directorio al nuevo destino para mantener legibles las referencias históricas; no es otra copia de los resultados. El acceso directo visible se renombró a **Resultados** y apunta a la carpeta local nueva.

La corrida del usuario es sintética y contiene 156 tareas completas, sin fallos. La rapidez de la simulación no representa la duración de un benchmark real. No se modificaron las identidades históricas para presentar las corridas como generadas con el nuevo código.
