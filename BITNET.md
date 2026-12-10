# Bitnet Soporte

Programa de soporte remoto de Bitnet. Es **RustDesk 1.75** con estos cambios, todos generados por `bitnet_patch.py`:

- configuración compilada dentro (`res/bitnet-client.json`): nombre «BitnetSoporte», servidor de Bitnet fijo,
  sin comprobación de actualizaciones y sin ajustes de servidor visibles;
- iconos y metadatos de Windows con la marca Bitnet;
- compilación solo de Windows x64 (`.github/workflows/bitnet-windows.yml`).

RustDesk es software libre bajo la licencia **AGPL-3.0** (ver `LICENCE`); este programa también.
El código fuente completo de cada versión distribuida está en este repositorio.
RustDesk es una marca de Purslane Tech Pte. Ltd.; Bitnet Soporte no es un producto de RustDesk ni está respaldado por ellos.

El servidor no está en el código: se pone en la compilación con los secretos del repositorio
`BITNET_ID_SERVER`, `BITNET_RELAY_SERVER`, `BITNET_API_SERVER` y `BITNET_KEY`.
