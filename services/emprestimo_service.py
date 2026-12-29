"""Serviço de Empréstimos — Core financeiro."""

from datetime import date
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from models.emprestimo import Emprestimo
from repositories.emprestimo_repository import EmprestimoRepository
from repositories.parcela_repository import ParcelaRepository


class EmprestimoService:
    def __init__(self):
        self.emprestimo_repo = EmprestimoRepository()
        self.parcela_repo = ParcelaRepository()

    def simulate_installments(self, valor_principal: float, taxa_juros_percentual: float,
                              data_vencimento: date, modalidade: str = "MENSAL") -> List[Dict[str, Any]]:
        taxa = taxa_juros_percentual / 100.0
        
        juros_total = round(valor_principal * taxa, 2)
        valor_total = round(valor_principal + juros_total, 2)

        parcelas = []
        if modalidade == "SEMANAL":
            qtd_parcelas = 4
            delta_dias = 7
        elif modalidade == "QUINZENAL":
            qtd_parcelas = 2
            delta_dias = 15
        else:
            qtd_parcelas = 1
            delta_dias = 0

        capital_base = round(valor_principal / qtd_parcelas, 2)
        juros_base = round(juros_total / qtd_parcelas, 2)
        
        # Ajuste de centavos na última parcela
        capital_acumulado = 0.0
        juros_acumulado = 0.0

        from datetime import timedelta
        data_atual = data_vencimento
        
        for i in range(1, qtd_parcelas + 1):
            if i == qtd_parcelas:
                cap_parcela = round(valor_principal - capital_acumulado, 2)
                jur_parcela = round(juros_total - juros_acumulado, 2)
            else:
                cap_parcela = capital_base
                jur_parcela = juros_base
            
            capital_acumulado += cap_parcela
            juros_acumulado += jur_parcela
            
            valor_parcela = round(cap_parcela + jur_parcela, 2)

            parcelas.append({
                "numero": i,
                "data_vencimento": data_atual,
                "capital": cap_parcela,
                "juros": jur_parcela,
                "valor_atualizado": valor_parcela,
            })
            
            if delta_dias > 0:
                data_atual += timedelta(days=delta_dias)

        return parcelas

    def create_loan(self, db: Session, cliente_id: int, valor_solicitado: float, 
                    taxa_juros: float, data_vencimento: date, 
                    tipo_garantia: str = "SEM_GARANTIA",
                    garantia_desc: str = "", promissoria_status: str = "NAO_EXIGIDA",
                    fiador: str = "", observacoes: str = "", modalidade: str = "MENSAL",
                    cobrar_juros_diario: bool = False, valor_juros_diario: float = 0.0) -> Emprestimo:
        
        # ── 1. Validações de Segurança e Score ──────────────────
        from services.cliente_service import ClienteService
        cliente_service = ClienteService()
        metrics = cliente_service.get_cliente_metrics(db, cliente_id)

        # Validação 1: Bloqueio de Inadimplente
        if metrics["has_inadimplencia"]:
            qtd = metrics["qtd_parcelas_atrasadas"]
            raise ValueError(
                f"OPERACAO BLOQUEADA! O cliente possui {qtd} parcela(s) em ATRASO.\n"
                f"Regularize as pendências anteriores antes de conceder um novo empréstimo."
            )

        parcelas_simuladas = self.simulate_installments(valor_solicitado, taxa_juros, data_vencimento, modalidade)

        # Gerar número do contrato sequencial (001/2026)
        numero_contrato = self.emprestimo_repo.gerar_numero_contrato(db)

        cobrar_diario = bool(cobrar_juros_diario)
        valor_diario = float(valor_juros_diario or 0.0)
        if cobrar_diario and valor_diario < 0:
            raise ValueError("O valor da diária após vencimento não pode ser negativo.")

        emprestimo_data = {
            "cliente_id": cliente_id,
            "numero_contrato": numero_contrato,
            "valor_emprestado": valor_solicitado,
            "valor_liberado": valor_solicitado,
            "taxa_juros": taxa_juros,
            "data_vencimento": data_vencimento,
            "tipo_garantia": tipo_garantia,
            "garantia": garantia_desc,
            "promissoria_status": promissoria_status,
            "fiador": fiador,
            "observacoes": observacoes,
            "status": "ATIVO",
            "modalidade": modalidade,
            "cobrar_juros_diario": cobrar_diario,
            "valor_juros_diario": round(valor_diario, 2) if cobrar_diario else 0.0
        }

        emprestimo = self.emprestimo_repo.create(db, emprestimo_data)

        for p in parcelas_simuladas:
            parcela_data = {
                "emprestimo_id": emprestimo.id,
                "numero": p["numero"],
                "data_vencimento": p["data_vencimento"],
                "capital": p["capital"],
                "juros": p["juros"],
                "valor_atualizado": p["valor_atualizado"],
                "status": "A VENCER"
            }
            self.parcela_repo.create(db, parcela_data)
            
        return emprestimo

    def get_all(self, db: Session) -> List[Emprestimo]:
        return self.emprestimo_repo.get_all_with_cliente(db)

    def get_by_id(self, db: Session, emprestimo_id: int) -> Emprestimo:
        return db.query(Emprestimo).filter(Emprestimo.id == emprestimo_id).first()

    def update_loan(self, db: Session, emprestimo_id: int, valor: float, taxa_juros: float, data_vencimento: date,
                    cobrar_juros_diario: bool = False, valor_juros_diario: float = 0.0) -> Emprestimo:
        """Atualiza valor, taxa de juros, data de vencimento e diária de um empréstimo e recalcula a parcela."""
        emprestimo = self.get_by_id(db, emprestimo_id)
        if not emprestimo:
            raise ValueError("Empréstimo não encontrado.")
        if emprestimo.status not in ("ATIVO",):
            raise ValueError(f"Não é possível editar um empréstimo com status '{emprestimo.status}'.")

        cobrar_diario = bool(cobrar_juros_diario)
        valor_diario = float(valor_juros_diario or 0.0)
        if cobrar_diario and valor_diario < 0:
            raise ValueError("O valor da diária após vencimento não pode ser negativo.")

        emprestimo.valor_emprestado = valor
        emprestimo.valor_liberado = valor
        emprestimo.taxa_juros = taxa_juros
        emprestimo.data_vencimento = data_vencimento
        emprestimo.cobrar_juros_diario = cobrar_diario
        emprestimo.valor_juros_diario = round(valor_diario, 2) if cobrar_diario else 0.0

        # Recalcula as parcelas em aberto respeitando a modalidade do empréstimo
        modalidade = getattr(emprestimo, "modalidade", "MENSAL") or "MENSAL"
        simuladas = {
            s["numero"]: s
            for s in self.simulate_installments(valor, taxa_juros, data_vencimento, modalidade)
        }
        for p in emprestimo.parcelas:
            if p.status == "A VENCER" and p.numero in simuladas:
                s = simuladas[p.numero]
                p.capital = s["capital"]
                p.juros = s["juros"]
                p.valor_atualizado = s["valor_atualizado"]
                p.data_vencimento = s["data_vencimento"]

        db.commit()
        db.refresh(emprestimo)
        return emprestimo

    def cancel_loan(self, db: Session, emprestimo_id: int) -> Emprestimo:
        """Cancela um empréstimo apagando-o definitivamente do sistema."""
        emprestimo = self.get_by_id(db, emprestimo_id)
        if not emprestimo:
            raise ValueError("Empréstimo não encontrado.")
        if emprestimo.status not in ("ATIVO", "CANCELADO"):
            raise ValueError(f"Não é possível cancelar um empréstimo com status '{emprestimo.status}'.")

        class CanceladoReturn:
            id = emprestimo.id
            numero_contrato = emprestimo.numero_contrato
            status = "DELETADO"

        ret = CanceladoReturn()
        
        db.delete(emprestimo)
        db.commit()
        
        return ret
