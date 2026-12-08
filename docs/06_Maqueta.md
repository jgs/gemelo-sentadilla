# Maqueta digital

Documento GD-SQ-MAQ · versión 0.3 · 8 de diciembre de 2026

## 1. Objeto

La maqueta es la estructura del activo: qué elementos tiene, cómo se llaman, qué atributos los describen, qué
señales (tags) produce cada uno, qué modelos los representan y qué geometría los dibuja (guía, 4.6). Es la fuente
única de identificadores: el catálogo de tags, la geometría y los modelos usan los mismos nombres.

| Fichero | Contenido |
| --- | --- |
| `config/maqueta.json` | Jerarquía de la estación, atributos y tags de cada elemento |
| `config/tags.json` | Catálogo de tags: tipo, unidad, rango físico, disparo, origen y consumidores (código K de coherencia) |
| `assets/estacion.glb` | Geometría glTF 2.0 de la barra y los discos, con un nodo por elemento, generada de la maqueta por `scripts/generar_glb.py` |
| `data/models/athletes/<ID>.json` | Instancia de cada atleta: sus atributos y sus modelos calibrados |

## 2. Jerarquía

```mermaid
flowchart TB
  EST1["EST1 · Estación de sentadilla"]
  EST1 --> ATL1["EST1.ATL1 · Atleta<br/>(una instancia por atleta)"]
  EST1 --> BAR1["EST1.BAR1 · Barra olímpica 20 kg"]
  EST1 --> DSC["EST1.DSC · Juego de discos"]
  DSC --> D["D25 · D20 · D15 · D10 · D5 · D2_5 · D1_25"]
  EST1 --> RACK1["EST1.RACK1 · Rack"]
  EST1 --> CAM1["EST1.CAM1 · Sensor de posición<br/>(simulador; fase 2: cámara)"]
  EST1 --> MRK1["EST1.MRK1 · Marcador (fase 2)"]
```

*Figura 1. Estructura jerárquica de la maqueta. Fuente: `config/maqueta.json`.*

| Elemento | Atributos | Tags | Modelos |
| --- | --- | --- | --- |
| EST1.ATL1 | ID del estudio, sexo, masa corporal, 1RM del día de calibración | `ATL1.set.pain`, `ATL1.set.decision` | MOD-001, MOD-002 (instancia propia) |
| EST1.BAR1 | Masa nominal y medida, longitud, diámetro de manga | 9 de medida (`BAR1.*`) y 5 escritos por el gemelo (`GD.BAR1.*`) | MOD-001, MOD-002, MOD-003 |
| EST1.DSC.Dxx | Masa nominal, diámetro, unidades, masa medida | — (la carga se publica en `BAR1.set.load`) | — |
| EST1.CAM1 | En fase 2: modelo, aplicación, resolución, fps, distancia | `CAM1.status.on`, `CAM1.fps` (latido) | — |

## 3. Nomenclatura

`EQUIPO.magnitud.cualificador`, donde `EQUIPO` es el último segmento del identificador de la maqueta. Los tags
que escribe el gemelo empiezan por `GD.` y están en una lista blanca (guía, 4.5.1). Ejemplos: `BAR1.rep.vmean`
(velocidad media concéntrica de una repetición), `GD.BAR1.rir.estimate` (RIR estimado por MOD-002).

## 4. Configuración as-built

La guía distingue tres estados de la configuración (4.6): **as-designed** (lo diseñado), **as-built** (lo que
realmente hay) y **as-maintained** (lo que hay en cada momento). En esta fase el activo físico se representa
con datos medidos, así que cada elemento declara en qué estado está y de dónde sale su valor.

| Elemento | Estado | Atributo de configuración | Valor en esta entrega | Fuente |
| --- | --- | --- | --- | --- |
| EST1 (activo) | As-built | Identificación del conjunto de datos (equivale al número de serie del activo) | `Dataset.xlsx`, SHA-256 `262432a7…214f880e`, 46 atletas, 2 días | Jukic et al. (2024), OSF 5ejcp; comprobada al cargar |
| EST1.ATL1 | As-built | Instancia por atleta: 1RM, masa corporal, sexo, cargas de cada serie | 46 instancias en `data/models/athletes/` | Día 1 del estudio |
| EST1.ATL1 | As-built | Calibración de la instancia (fecha y versión de modelos) | 2026-12-07, MOD-001 v0.2 y MOD-002 (w = 0,5, margen 1); A04 sin MOD-001 por datos insuficientes | Campo `calibrated` de cada JSON; `07_Validacion.md` |
| EST1.CAM1 | As-built | Sensor en servicio y su versión (equivale al firmware) | Simulador `gemelo.replay` + `gemelo.sim`, 60 muestras/s, versión = commit o etiqueta del repositorio | `src/gemelo/replay.py`, `sim.py` |
| EST1.CAM1 | As-designed (fase 2) | Modelo, aplicación y versión, distancia, altura, calibración de escala | Por rellenar al montar la cámara (`null` en la maqueta) | `config/maqueta.json` |
| EST1.BAR1 | As-designed | Masa, longitud, diámetro de manga | 20 kg, 2,2 m, 50 mm (nominales); `masa_medida_kg` vacía | Norma de barra olímpica; en fase 2 se pesa |
| EST1.DSC.Dxx | As-designed | Masa, diámetro y unidades de cada pareja | 25 a 1,25 kg, 2 unidades de cada; masas medidas vacías | Norma de discos olímpicos; en fase 2 se pesan |
| EST1.RACK1 | As-designed | Altura de soportes y de seguridades | Por medir en la sala (fase 2) | — |
| EST1.MRK1 | As-designed (fase 2) | Color, diámetro y rango HSV del marcador | Verde fluorescente, 50 mm | `config/maqueta.json` |

**Cambios de configuración y discrepancias.** La maqueta se versiona en Git: cada cambio (un disco nuevo, una
cámara distinta, una recalibración) queda registrado como un commit con su motivo, que es el registro
as-maintained. El gemelo detecta dos tipos de discrepancia entre la configuración documentada y la real: si la
carga de una serie no se puede formar con el inventario de discos de la maqueta, el panel lo avisa en lugar de
dibujar una barra imposible; y la prueba `tests/test_config.py` falla si un tag del catálogo o un nodo de la
geometría no corresponde a un elemento de la maqueta.

**Instancias.** Hay una instancia de la maqueta por atleta (misma estructura, distinta configuración), como pide
la guía para varias unidades del mismo activo. Hoy hay una única instancia del gemelo, con los entornos de
desarrollo y de operación separados (`08_Despliegue_y_operacion.md`, apartado 9).

## 5. Geometría

`assets/estacion.glb` tiene 15 nodos: la barra (`BAR1`) y una pareja de cada disco (`D25`, `D25_izq`…), con los
diámetros de la maqueta y colores de competición. Se regenera con `python scripts/generar_glb.py` cuando cambia la
maqueta. La prueba `tests/test_config.py` comprueba que cada nodo de geometría citado en la maqueta existe en el
fichero y que cada tag del catálogo pertenece a un elemento de la maqueta.

Vista 3D en el panel (REQ-0048): la tarjeta «Barra en 3D» lee la maqueta (`GET /maqueta`), reparte la carga de
la serie en discos por lado con el inventario configurado (`unidades` de cada pareja) y dibuja la barra con esos
discos, con sus diámetros y colores, a la altura que mide el sensor (`BAR1.position.vertical`, 10 Hz). Se dibuja
en un `canvas` con una proyección propia, sin librerías, para que el panel funcione sin Internet (DD-11); por
eso no lee el `.glb`, sino los mismos datos de la maqueta con los que se genera. Si la carga no se puede formar
con el inventario, lo dice: es la maqueta comprobando la configuración, no solo dibujándola.

Vista del gemelo (`/gemelo`): recorre la jerarquía de la maqueta como un explorador y dibuja la estación completa
(rack, atleta, barra, discos, marcador y sensor). Seleccionar un elemento en el árbol lo resalta en la escena y
muestra sus atributos y tags vinculados; así se ve que cada dato del gemelo cuelga de un elemento de la maqueta.
