"""Repositório de Empréstimos."""

from datetime import date
from typing import List
from sqlalchemy.orm import Session, joinedload, subqueryload
from repositories.base_repository import BaseRepository
from models.emprestimo import Emprestimo


class EmprestimoRepository(BaseRepository[Emprestimo]):
    def __init__(self):
        super().__init__(Emprestimo)

    def gerar_numero_contrato(self, db: Session) -> str:
        """Gera o próximo número de contrato no formato 001/2026."""
        ano_atual = date.today().year
        sufixo = f"/{ano_atual}"

        contratos = db.query(Emprestimo.numero_contrato).filter(
            Emprestimo.numero_contrato.like(f"%{sufixo}")
        ).all()

        maior_seq = 0
        for (num,) in contratos:
            if not num:
                continue
            try:
                val = int(num.split("/")[0])
                if val > maior_seq:
                    maior_seq = val
            except (ValueError, IndexError):
                continue

        return f"{maior_seq + 1:03d}/{ano_atual}"

    def get_all_with_cliente(self, db: Session) -> List[Emprestimo]:
        """Retorna todos os empréstimos fazendo eager loading do cliente e garantias."""
        return (
            db.query(Emprestimo)
            .options(joinedload(Emprestimo.cliente), subqueryload(Emprestimo.garantias))
            .all()
        )

    def get_by_cliente(self, db: Session, cliente_id: int) -> List[Emprestimo]:
        """Retorna os empréstimos de um cliente específico."""
        return db.query(Emprestimo).filter(Emprestimo.cliente_id == cliente_id).all()
