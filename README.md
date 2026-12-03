# Argentina | Historia y pronósticos del FMI

Monitor en español que compara la historia revisada de Argentina con ocho ediciones de los pronósticos que el FMI publicó entre julio de 2018 y mayo de 2026. El histórico cubre 2017–2025 y las proyecciones llegan a 2031.

- [Visor interactivo de Argentina](https://jp1309.github.io/imf-monitor/?pais=argentina) con selección de indicadores y ediciones, tabla de valores, exportaciones CSV y PNG y enlaces que conservan la selección.
- [Base Excel](data/IMF_Argentina_Real_vs_Pronosticos.xlsx) con un tablero de revisión, series históricas, proyecciones, errores y fuentes.
- [Informe PDF](IMF_Argentina_Vintages.pdf) con las curvas y el desempeño histórico por edición.
- [Gráfico de series](charts/IMF_Argentina_Real_vs_Pronosticos.png) y [gráfico de errores](charts/IMF_Argentina_Error_Pronostico.png).

Proyecto hermano del [monitor de Ecuador](https://github.com/jp1309/imf).

Cada pronóstico empieza en el primer año proyectado. La [paleta compartida con Ecuador](data/vintage_palette.json) destaca el informe más reciente en rojo y asigna los colores anteriores por antigüedad relativa.

## Indicadores

| Indicador | Unidad |
| --- | --- |
| PIB real | Variación anual, % |
| Inflación a fin de año | Variación interanual del IPC, % |
| Cuenta corriente | % del PIB |
| Balance primario federal | % del PIB |
| Deuda del gobierno federal | % del PIB |
| Términos de intercambio | Variación anual, % |
| Desempleo | % |
| Reservas internacionales brutas | USD miles de millones |

## Ediciones y fuentes

La fuente principal es la tabla *Argentina: Selected Economic and Financial Indicators*. Los enlaces abren la página correspondiente dentro del PDF oficial.

| Edición | Country Report | Página PDF | Horizonte | Programa o revisión |
| --- | --- | ---: | --- | --- |
| Jul-2018 | [18/219](https://www.imf.org/-/media/files/publications/cr/2018/cr18219.pdf#page=5) | 5–6 | 2018–2023 | Solicitud del stand-by de 2018 |
| Jul-2019 | [19/232](https://www.imf.org/-/media/files/publications/cr/2019/1argea2019004.pdf#page=32) | 32 | 2019–2024 | Cuarta revisión del stand-by |
| Mar-2022 | [22/92](https://www.imf.org/-/media/files/publications/cr/2022/english/1argea2022001.pdf#page=58) | 58 | 2022–2027 | Artículo IV y solicitud del EFF de 2022 |
| Ago-2023 | [23/312](https://www.imf.org/-/media/files/publications/cr/2023/english/1argea2023002.pdf#page=49) | 49 | 2023–2028 | Quinta y sexta revisiones del EFF |
| Jun-2024 | [24/167](https://www.imf.org/-/media/files/publications/cr/2024/english/1argea2024002.pdf#page=46) | 46 | 2024–2029 | Octava revisión del EFF |
| Abr-2025 | [25/95](https://www.imf.org/-/media/files/publications/cr/2025/english/1argea2025002-print-pdf.pdf#page=49) | 49 | 2025–2030 | Solicitud del EFF de 2025 |
| Ago-2025 | [25/219](https://www.imf.org/-/media/files/publications/cr/2025/english/1argea2025003-source-pdf.pdf#page=40) | 40 | 2025–2030 | Primera revisión del EFF de 2025 |
| May-2026 | [26/105](https://www.imf.org/-/media/files/publications/cr/2026/english/1argea2026001.pdf#page=54) | 54 | 2026–2031 | Artículo IV y segunda revisión del EFF |

El [manifiesto de fuentes](data/source_manifest.json) registra los enlaces oficiales, hashes SHA-256, páginas y columnas por edición. Las copias locales para el cotejo se descargan desde el FMI y quedan fuera de Git.

## Metodología

1. Cada edición conserva las columnas de proyección de su informe. Cuando un año aparece repetido, se toma el valor de la columna corriente de esa edición.
2. El histórico toma la cifra histórica o estimada más reciente en las tablas seleccionadas. El CR 22/92 aporta la deuda federal de 2017–2019 (pág. PDF 68) y, para 2019, cuenta corriente, términos de intercambio y reservas (pág. 15) y balance primario (pág. 13). El PIB real, la inflación de fin de año y el desempleo de 2019 provienen del [WEO de octubre de 2026](https://www.imf.org/external/datamapper/profile/ARG). El origen de cada cifra está en `meta.actualSourceByYear` y en la hoja Histórico.
3. Los rangos se guardan con sus dos límites en `vintages[edición].ranges`, en la tabla del visor, en el CSV y en Excel. Las curvas, revisiones y métricas usan el punto medio. Por ejemplo, el informe de agosto de 2025 publicó un rango de 7 a 12 % para la inflación de 2026 y el visor sitúa ese pronóstico en 9,5 %.
4. Los valores de reservas siguen la definición publicada en cada informe. Desde abril de 2025 la tabla excluye la parte no activada del swap chino, y desde mayo de 2026 también excluye el swap del Tesoro estadounidense. El histórico de reservas usa la definición nueva desde 2023. Para las ediciones anteriores a abril de 2025, el cálculo del error de reservas se restringe a los años hasta 2022.
5. El error es el pronóstico menos el histórico revisado. El error absoluto medio (MAE) y los demás indicadores del PDF solo incluyen años con ambas cifras. N señala cuántos años cubre cada cálculo. Las cifras históricas pueden seguir revisándose.

## Ejecución y verificación

El visor es estático. Para abrirlo localmente, ejecuta `python -m http.server 8000` desde la raíz y visita [localhost:8000](http://localhost:8000/). Para reproducir el cotejo y regenerar el PDF y los PNG se requiere Python 3.11 o superior.

```powershell
python -m pip install -r requirements.txt
python scripts/build_data.py --download
python scripts/validate_data.py
python -m unittest discover -s tests -v
python generate_pdf.py
node --check app.js
```

`scripts/build_data.py` lee los informes originales y genera [`forecasts.json`](forecasts.json), que alimenta los tres formatos. La validación reconstruye y compara el conjunto completo de datos, incluidos sus rangos y referencias. Para incorporar otra edición, agrega su PDF, hash, páginas y años al manifiesto y vuelve a ejecutar el generador. Si el FMI cambia el formato de sus filas, actualiza el lector antes de regenerar.

Para regenerar el Excel con el entorno de documentos de Codex, usa Node.js con acceso a `@oai/artifact-tool` y ejecuta:

```powershell
node scripts/generate_xlsx.mjs
python scripts/link_xlsx.py
```

## Atribución

El código se distribuye bajo la [licencia MIT](LICENSE). Los datos proceden del Fondo Monetario Internacional. Este proyecto es independiente del FMI. Consulta sus [términos de uso](https://www.imf.org/en/about/copyright-and-terms).
