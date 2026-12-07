# Conjunto de datos público (activo del gemelo)

Coloca aquí `Dataset.xlsx`, descargado de https://osf.io/5ejcp/ (Jukic, Prnjak, Helms y McGuigan, 2024,
*Physiological Reports* 12(5) e15955, https://doi.org/10.14814/phy2.15955).

- El fichero no se incluye en el repositorio porque no declara licencia de redistribución.
- Al cargarlo se comprueba su SHA-256: `262432a7d38ff314c45f7120b02d585093f7c41a19e6ec454f0a7ddd214f880e`.
- Lo necesitan el simulador (`gemelo.replay --athlete`) y la calibración (`gemelo.calibrate`). Los modelos ya
  calibrados están en `data/models/athletes/`, así que el servicio arranca aunque falte.
