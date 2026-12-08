# Índice de la entrega y criterios de calidad

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-ENT · versión 1.0 · 8 de diciembre de 2026

Este documento sirve de punto de partida para revisar la entrega. Relaciona cada entregable de la tabla 7.1 de
la guía con su fichero y comprueba, con la evidencia concreta, las cinco condiciones del apartado 7.2. Todos los
documentos se generan desde la carpeta `docs/` del repositorio, que es la fuente versionada.

## 1. Entregables (tabla 7.1 de la guía)

| N.º | Entregable | Fichero | Fuente en el repositorio | Extensión orientativa | Extensión real |
| --- | --- | --- | --- | --- | --- |
| 1 | Concepto de operación (CONOPS) | `01_CONOPS.pdf` | `docs/01_CONOPS.md` | 6-10 páginas | 9 páginas |
| 2 | Especificación de requisitos | `02_Especificacion_de_requisitos.pdf` | `docs/02_Requisitos.md` | 20-40 requisitos | 45 en vigor (49 identificadores, 2 retirados, 2 de fase 2) |
| 3 | Documento de diseño | `03_Documento_de_diseno.pdf` | `docs/03_Diseno.md` (+ anexo `04_Servicios_e_IHM.md`) | 8-15 páginas | 10 páginas + anexo de servicios e IHM |
| 4 | Especificación de interfaces | `04_Especificacion_de_interfaces.pdf` | `docs/05_Interfaces.md`, `config/tags.json` | 5-10 páginas por interfaz | 7 páginas, con catálogo de 20 tags |
| 5 | Maqueta digital | `05_Maqueta_digital.pdf` y carpeta `Maqueta_digital/` | `docs/06_Maqueta.md`, `config/maqueta.json`, `assets/estacion.glb` | Ficheros + 2 páginas | 3 ficheros + 2,5 páginas |
| 6 | Fichas de modelo | `06_Fichas_de_modelo.pdf` | `docs/07_Fichas_de_modelo.md`, `docs/07_Validacion.md` | 1-2 páginas por modelo | 4 fichas de 1-2 páginas + informe de validación |
| 7 | Código y despliegue | `07_Codigo_y_despliegue.pdf` y `gemelo-sentadilla_repositorio.zip` | Todo el repositorio; `docs/08_Despliegue_y_operacion.md`, `docs/00_Reproducir_el_gemelo.md` | Repositorio | Repositorio: 8 servicios en un único Compose, 54 pruebas automáticas |
| 8 | Matriz de verificación e informe de pruebas | `08_Matriz_de_verificacion_e_informe_de_pruebas.pdf` | `docs/09_Verificacion.md` | 3-6 páginas | 5 páginas |
| 9 | Plan de sostenimiento | `09_Plan_de_sostenimiento.pdf` | `docs/10_Sostenimiento.md` | 1-2 páginas | 2 páginas |
| 10 | Presentación y demostración | Diapositivas en PDF, `10_Guion_de_la_presentacion_y_demostracion.pdf` y demostración en vivo | `docs/12_Guion_de_demostracion.md` | 15 minutos | 15 minutos, con dos anomalías provocadas |

Las extensiones reales no cuentan la portada ni las referencias. En los requisitos supero los 40 orientativos
porque dividí cada requisito compuesto en hojas atómicas, como pide la guía (4.3), y ninguno es redundante.

## 2. Las cinco condiciones del apartado 7.2

| Condición | Se cumple porque | Evidencia |
| --- | --- | --- |
| Flujo de datos real y automático del activo al gemelo, con calidad del dato y marca temporal | Cada repetición de los 46 atletas reales (Jukic et al., 2024) entra sola por el conector edge y el bus MQTT, con marca UTC ISO 8601 en milisegundos y Q y K en cada tag; se guarda en bruto en el lago antes de procesarse | Interfaces, apartados 4 y 5 y anexo B (catálogo); REQ-0014 a REQ-0017 y REQ-0020 a REQ-0024 verificados; 2.601 de 2.601 repeticiones por la cadena completa |
| Al menos un modelo validado contra datos reales con una métrica declarada | MOD-002 calibrado con el día 1 y validado con el día 2 de 23 atletas que no se usaron para diseñar: 64 % de paradas con 1-3 repeticiones en reserva (IC 95 %: 52-74 %) frente al 38 % de la regla habitual; error medio de RIR 1,21. MOD-001: 1RM del día con un 3,1 % de error en los atletas de prueba (3,9 % con los 45). MOD-003: la alarma de repetición lenta salta en el 78 % de las repeticiones a una o ninguna del fallo, con un 8,1 % de falsas alarmas, en los atletas de prueba | Fichas de modelo y su anexo A; REQ-0030, REQ-0032, REQ-0034, REQ-0037 y REQ-0060 |
| Un servicio que entrega valor a un usuario identificado | El atleta recibe tras cada repetición «seguir» o «parar» con su margen de error; el entrenador, la previsión, la propuesta de carga y sus motivos; el administrador, el estado del gemelo y sus incidencias | CONOPS, apartados 5 y 6; Servicios e IHM; contraste con tres personas (anexo B del CONOPS) |
| Despliegue reproducible en otra máquina | Un `docker compose up -d` levanta todo; probado en el PC con Windows del autor, distinto del de desarrollo. Las pruebas no necesitan el conjunto de datos y pasan en GitHub Actions en cada cambio | Código y despliegue; procedimiento de reproducción (anexo A); REQ-0051 y REQ-0055 |
| Decisiones documentadas y trazadas del propósito a las pruebas | Cadena completa de identificadores: necesidad → capacidad (CONOPS, anexo C) → requisito (columna origen) → componente (diseño, apartado 7) → prueba (matriz de verificación). Quince decisiones de diseño con sus alternativas descartadas | Diseño, apartados 3.11 y 7; requisitos, apartado 6; matriz de verificación |

## 3. Ambición sobre las condiciones mínimas

- Madurez: nivel 4, prescriptivo. El consejo de parar es una prescripción validada con atletas y días no vistos (64 % frente a 38 %); la propuesta de carga está implementada y verificada, pero sin validar, porque el estudio fija las cargas. Es un gemelo y no una sombra, porque el lazo de retorno pasa por la persona,
  que decide con la recomendación, y esa decisión queda registrada (CONOPS, 3.5).
- Demostración: de extremo a extremo, con dos anomalías provocadas en directo (caída de la base de datos y fallo
  de sensor con `--fallo`); en ambas el consejo sigue llegando sin perder datos.
- Maqueta: estructura jerárquica con identificadores, glTF 2.0, cada tag vinculado a su elemento y configuración
  as-built. La usan los servicios; por ejemplo, la vista 3D comprueba que la carga se puede formar.
- Modelos: jerarquía de modelos (medida, rendimiento, comportamiento y prescripción) más un modelo de diagnóstico
  ligado a modos de fallo, encapsulados como servicios con API y vigilados en uso (REQ-0067).
- Contraste: el CONOPS y el panel se contrastaron en persona con tres personas de mi casa que no participan en el proyecto, y de sus siete
  comentarios salieron seis cambios.

## 4. Cómo reproducirlo

1. Descomprimir `gemelo-sentadilla_repositorio.zip` e instalar Docker.
2. Descargar `Dataset.xlsx` del conjunto público (OSF 5ejcp) a `data/publico/`. No se incluye porque no tiene
   licencia explícita de redistribución; el gemelo comprueba su SHA-256 al cargarlo.
3. Con Docker Desktop abierto, `docker compose up -d --build` y abrir `http://localhost:8000` con usuario
   `administrador` y contraseña `administrador`. Grafana (`http://localhost:3000`) entra como visor sin
   contraseña; su administrador es `admin` con contraseña `gemelo`.
4. Lanzar un atleta: `docker compose run --build --rm replay --athlete A08 --day 2 --speed 20`.

El procedimiento completo, con la calibración y la demostración, está en el anexo A del entregable 7.
