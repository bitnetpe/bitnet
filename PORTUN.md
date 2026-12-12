# Portun

**Tus llaves. Tus servidores. Tu control.** — https://portun.net

Portun es el programa de escritorio remoto de BITNET S.A.C.. Es **RustDesk 1.5.5** con cambios,
todos generados por `bitnet_patch.py` (en este repositorio): nombre e iconos de Portun, servidor fijo
dentro del programa, migración desde el nombre anterior («Bitnet Soporte»), «Acerca de» con los avisos legales,
y compilación solo de Windows x64 (`.github/workflows/bitnet-windows.yml`).

## Avisos legales

Copyright © BITNET S.A.C., por sus cambios. Originally forked from RustDesk.
RustDesk: Copyright © Purslane Tech Pte. Ltd. y colaboradores. Los avisos de copyright de cada archivo se conservan.

Este programa es software libre: puede redistribuirlo y modificarlo bajo los términos de la
**GNU Affero General Public License, versión 3** (AGPL-3.0), publicada por la Free Software Foundation.
Se distribuye **sin ninguna garantía**, ni siquiera la implícita de comerciabilidad o idoneidad para un
propósito particular. El texto completo de la licencia está en el archivo `LICENCE` de este repositorio
y en https://www.gnu.org/licenses/agpl-3.0.html.

Código fuente: https://portun.net/source (este repositorio; cada versión publicada indica el commit exacto del que se compiló).
RustDesk es una marca de Purslane Tech Pte. Ltd.; Portun no es un producto de RustDesk ni está respaldado por ellos.

El servidor no está en el código: se pone en la compilación con los secretos del repositorio
`BITNET_ID_SERVER`, `BITNET_RELAY_SERVER`, `BITNET_API_SERVER` y `BITNET_KEY`.
