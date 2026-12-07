# Auditoría en paralelo — 2026-12-06 (tarea 3)

Canal entre Antigravity y Claude (orquestador). Nada de datos de la empresa en esta tabla (NORMAS §1).

| # | Quién | Cambio (archivo:línea) | Qué se cambió y por qué | Veredicto | Nota |
|---|---|---|---|---|---|
| 1 | agy | `frontend-desktop/src/marco/EspacioDeCuenta.test.tsx:158-168` | En `test.each(Object.entries(TITULOS))` («%s tiene un único h1, «%s», y el título del documento lo dice»), antes de buscar y comparar el `h1` se espera con `waitFor` a que desaparezca cualquier esqueleto de carga (`[data-esqueleto], .silice-esqueleto-pagina`). **Por qué:** al montar `/cuenta/notificaciones`, `EspacioDeCuenta` muestra primero el esqueleto de `Suspense` (`.silice-esqueleto-pagina`) y luego `PreferenciasDeNotificaciones` muestra `<EsqueletoPagina titulo="Notificaciones" />` con `<h1 data-esqueleto="">` mientras consulta las preferencias; `findByRole` capturaba ese `h1` provisional y al instante siguiente `getAllByRole` devolvía el `h1` definitivo (otro elemento del DOM), provocando fallos intermitentes. Esperar ambos selectores evita saltarse la espera durante el `Suspense` inicial y garantiza que el esqueleto haya desaparecido antes de comprobar el `h1` único y `document.title`, sin cambiar lo que exige la prueba. | pendiente de verificación por Claude | Editado sin ejecutar comandos ni commits (`constructor-gemini`). |
