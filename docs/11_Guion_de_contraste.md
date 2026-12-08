# Guion de contraste con un usuario

Documento GD-SQ-USR · versión 0.2 · 7 de diciembre de 2026

Este guion sirve para rellenar el anexo B del CONOPS y el apartado 3 de `09_Verificacion.md`. Una persona ajena
al proyecto ve el gemelo funcionando y dice si le sería útil. La sesión dura de 10 a 15 minutos, en persona o por
videollamada con la pantalla compartida.

**A quién.** Preferiblemente a un entrenador y, si no, a alguien que entrene fuerza con regularidad. Con una
persona basta, aunque con tres es mucho mejor. Anota el nombre de pila o el rol, nunca datos de salud.

## 1. Preparación (2 minutos)

```bash
docker compose up -d
```

Abre <http://localhost:8000> y elige el atleta A08. Ten preparada la terminal con:

```bash
docker compose run --rm replay --athlete A08 --day 2 --speed 20
```

## 2. Explicación (1 minuto, en estas palabras o parecidas)

«Esto es un gemelo digital de un atleta haciendo sentadilla. Usa series reales de un estudio científico. Tras
cada repetición estima cuántas repeticiones le quedan antes del fallo y le dice si seguir o parar para dejar dos
en reserva. Al acabar la serie te enseña cuántas le quedaban de verdad. Mira la primera serie y dime qué harías.»

## 3. Demostración (3 minutos)

Lanza el simulador. Cuando acabe la primera serie, haz una pausa y deja que la persona lea la pantalla sin
ayudarla. Apunta en qué se fija y qué no entiende.

## 4. Preguntas cerradas (escala de 1 a 5)

| N.º | Pregunta | 1 = nada · 5 = mucho |
| --- | --- | --- |
| P1 | ¿Entiendes qué te está diciendo la pantalla sin que te lo explique? | |
| P2 | ¿Te fiarías del consejo de parar para dejar 2 en reserva? | |
| P3 | ¿Te sería útil durante tus series reales? | |
| P4 | ¿Te parece razonable la propuesta de carga para la serie siguiente? | |
| P5 | ¿Pagarías o dedicarías 5 minutos por sesión a montar esto con tu móvil? | |

## 5. Preguntas abiertas

- A1. ¿Qué cambiarías o quitarías de la pantalla?
- A2. ¿En qué situación real lo usarías y en cuál no?

## 6. Registro (copiar al anexo B del CONOPS)

| Fecha | Persona (rol) | P1–P5 | Comentarios | Cambios que propone |
| --- | --- | --- | --- | --- |
| | | | | |

## 7. Cómo interpretarlo

Si P1 < 3, el panel no se entiende solo y hay que simplificarlo antes de la defensa. Si P2 < 3, conviene
preguntar qué le daría confianza: ¿ver el acierto histórico?, ¿ver la velocidad? Todo comentario que lleve a un
cambio se registra con su commit en la columna «Cambios realizados» del anexo B.

## Anexo. Revisión interna previa (asistente de IA, no sustituye el contraste con usuarios)

El 7-12-2026, el asistente de IA que me ayudó a construir el gemelo hizo una revisión crítica del panel a partir
de capturas de la demostración con A08 y A12. La registro aquí para distinguir qué cambié por revisión interna y
qué por los usuarios reales.

| N.º | Observación | Decisión |
| --- | --- | --- |
| R1 | Para la demostración hace falta una terminal: el usuario no puede lanzar un atleta desde el panel | Cambiado: botón «Simular» en el panel |
| R2 | En series que llegan al fallo, MOD-003 lanza una alarma por repetición lenta y la columna de alertas se llena de rojo; tapa lo importante | Cambiado: una sola línea por serie y modo de fallo (se actualiza con la última repetición) y como mucho 6 líneas |
| R3 | La previsión de antes de la serie y el consejo en vivo podían contradecirse en una repetición | Cambiado (commit 0c9f011) |
| R4 | La propuesta de carga parecía validada y no lo está | Cambiado: rotulada como orientativa |
| R5 | El punto «sensor» se pone rojo al terminar la simulación y puede parecer un fallo | Se mantiene: es el comportamiento correcto (MON-01); se explica en la demostración |
| R6 | La tarjeta «¿Cuánto acierta?» es lo que más credibilidad da y está abajo a la derecha | Pendiente de lo que digan los usuarios |

## Estado (2026-12-07)

El contraste se hizo con tres personas reales (anexo B del CONOPS) y apliqué los cambios que salieron de él: el error medio junto al consejo, el texto en lenguaje llano, el aviso por voz, la comparación con la repetición en la que el usuario habría parado (REQ-0064, REQ-0065) y la carga siguiente como rango orientativo. Me queda repetir el contraste con la versión nueva.
