# Bitnet Soporte

Programa de soporte remoto de Bitnet. Es **RustDesk 1.5.5** con estos cambios, todos generados por `bitnet_patch.py`:

- configuración compilada dentro (`res/bitnet-client.json`): nombre «BitnetSoporte», servidor de Bitnet fijo,
  sin comprobación de actualizaciones y sin ajustes de servidor visibles;
- iconos y metadatos de Windows con la marca Bitnet;
- compilación solo de Windows x64 (`.github/workflows/bitnet-windows.yml`).

## Avisos legales

Copyright © Bitnet S.A.C., por sus cambios.
Basado en RustDesk, Copyright © Purslane Tech Pte. Ltd. y colaboradores.

Este programa es software libre: puede redistribuirlo y modificarlo bajo los términos de la
**GNU Affero General Public License, versión 3** (AGPL-3.0), publicada por la Free Software Foundation.
Se distribuye **sin ninguna garantía**, ni siquiera la implícita de comerciabilidad o idoneidad para un
propósito particular. El texto completo de la licencia está en el archivo `LICENCE` de este repositorio
y en https://www.gnu.org/licenses/agpl-3.0.html.
El código fuente completo de cada versión distribuida está en este repositorio.
RustDesk es una marca de Purslane Tech Pte. Ltd.; Bitnet Soporte no es un producto de RustDesk ni está respaldado por ellos.

El servidor no está en el código: se pone en la compilación con los secretos del repositorio
`BITNET_ID_SERVER`, `BITNET_RELAY_SERVER`, `BITNET_API_SERVER` y `BITNET_KEY`.
