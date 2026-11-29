"""Rotina de lembretes. Uso: `python -m app.lembretes` (Render Cron ou equivalente)."""
from app.core.db import SessionLocal
from app.lembretes.service import processar


def main() -> None:
    with SessionLocal() as db:
        print(f"Lembretes enviados: {processar(db)}")


if __name__ == "__main__":
    main()
