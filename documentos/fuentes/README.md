# Fuentes de generación documental

- `seleccion_parametros/diapositivas.json`: contenido y notas de la presentación de fundamento teórico de 16 diapositivas.
- `seleccion_parametros/`: scripts de generación, recursos gráficos, tipografías y archivos de la plantilla utilizados durante su elaboración.
- `correccion_tablas/corregir_tablas.py`: script utilizado para reparar las tablas del documento inicial.
- `protocolo_tecnico/renderizar_pdf.py`: genera el PDF de la nueva documentación desde su Markdown, con rutas relativas al repositorio y ReportLab.

Los scripts de selección de parámetros y corrección de tablas se conservan como fuentes históricas: reflejan las rutas y el runtime de la sesión en que se produjeron y requieren adaptación antes de volver a ejecutarlos desde esta nueva estructura. El generador del protocolo nuevo sí resuelve sus rutas desde el repositorio. Ninguno instala ni ejecuta YCSB o CodeCarbon.

Los recursos de la presentación proceden de la plantilla `tudelft-beamer` (https://gitlab.com/novanext/tudelft-beamer), Roboto Slab (https://github.com/googlefonts/robotoslab) y el icono Memory de Google Material Design Icons (https://github.com/google/material-design-icons). Las fuentes LaTeX de informes anteriores están separadas en `documentos/archivo/fuentes_informes/`.
