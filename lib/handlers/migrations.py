
import logging
from ..db import run_migrations, get_migration_status

logger = logging.getLogger(__name__)


async def ejecutar_migraciones():
    """Ejecuta migraciones pendientes y devuelve resultado para UI."""
    results = await run_migrations()

    lines = []
    for r in results:
        if r["status"] == "applied":
            lines.append(f"✅ {r['file']}")
        elif r["status"] == "skipped":
            lines.append(f"⏭️  {r['file']} (ya aplicada)")
        else:
            lines.append(f"💥 {r['file']}: {r['error']}")

    filas = await get_migration_status()
    return "\n".join(lines) or "No hay migraciones pendientes.", filas


async def cargar_estado_migraciones():
    """Solo carga el estado sin ejecutar."""
    filas = await get_migration_status()
    pendientes = sum(1 for f in filas if f[1] == "⏳ Pendiente")
    msg = '⚠️ ' + str(pendientes) + ' pendientes' if pendientes else '✅ Todo aplicado'
    return filas, msg