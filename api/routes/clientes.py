from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional
from pydantic import BaseModel

from database.connection import get_session
from services.cliente_service import ClienteService, ValidationError
from api.security import get_current_user
from models.cliente import Cliente
from models.emprestimo import Emprestimo
from models.emprestimo_video import EmprestimoVideo

class ClienteCreate(BaseModel):
    nome: str
    cpf: str
    telefone: Optional[str] = ""
    email: Optional[str] = ""
    cep: Optional[str] = ""
    endereco: Optional[str] = ""
    doc_identidade: Optional[str] = ""
    doc_endereco: Optional[str] = ""
    cobrar_juros_diario: Optional[bool] = False
    valor_juros_diario: Optional[float] = 0.0

router = APIRouter(prefix="/clientes", tags=["Clientes"])
cliente_service = ClienteService()

@router.get("/")
def listar_clientes(db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    rows = (
        db.query(
            Cliente.id,
            Cliente.nome,
            Cliente.cpf,
            Cliente.telefone,
            Cliente.cobrar_juros_diario,
            Cliente.valor_juros_diario,
            (func.coalesce(func.length(Cliente.doc_identidade), 0) > 0).label("tem_doc_identidade"),
            (func.coalesce(func.length(Cliente.doc_endereco), 0) > 0).label("tem_doc_endereco"),
        )
        .order_by(Cliente.nome.asc())
        .all()
    )
    clientes_com_video = {
        row[0] for row in db.query(EmprestimoVideo.cliente_id).distinct().all()
    }

    return [
        {
            "id": r.id,
            "nome": r.nome,
            "cpf": r.cpf,
            "telefone": r.telefone,
            "tem_doc_identidade": bool(r.tem_doc_identidade),
            "tem_doc_endereco": bool(r.tem_doc_endereco),
            "tem_video": r.id in clientes_com_video,
            "cobrar_juros_diario": bool(r.cobrar_juros_diario),
            "valor_juros_diario": float(r.valor_juros_diario or 0.0),
        }
        for r in rows
    ]

@router.post("/")
def criar_cliente(cliente: ClienteCreate, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    try:
        novo_cliente = cliente_service.save_cliente(db, cliente.model_dump())
        return {"id": novo_cliente.id, "nome": novo_cliente.nome, "cpf": novo_cliente.cpf}
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{cliente_id}/metrics")
def cliente_metrics(cliente_id: int, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    try:
        metrics = cliente_service.get_cliente_metrics(db, cliente_id)
        return metrics
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/{cliente_id}")
def obter_cliente(cliente_id: int, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    cliente = cliente_service.repo.get(db, cliente_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    return {
        "id": cliente.id,
        "nome": cliente.nome,
        "cpf": cliente.cpf,
        "telefone": cliente.telefone,
        "email": cliente.email,
        "cep": cliente.cep,
        "endereco": cliente.endereco,
        "cidade": cliente.cidade,
        "doc_identidade": cliente.doc_identidade,
        "doc_endereco": cliente.doc_endereco,
        "cobrar_juros_diario": bool(getattr(cliente, "cobrar_juros_diario", False)),
        "valor_juros_diario": float(getattr(cliente, "valor_juros_diario", 0.0) or 0.0),
    }

@router.put("/{cliente_id}")
def atualizar_cliente(cliente_id: int, cliente: ClienteCreate, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    try:
        atualizado = cliente_service.save_cliente(db, cliente.model_dump(), cliente_id)
        return {"id": atualizado.id, "nome": atualizado.nome, "cpf": atualizado.cpf}
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{cliente_id}/videos")
def listar_videos_cliente(cliente_id: int, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    """Lista os empréstimos do cliente com status de vídeo de confirmação."""
    emprestimos = (
        db.query(Emprestimo)
        .filter(Emprestimo.cliente_id == cliente_id)
        .order_by(Emprestimo.criado_em.desc())
        .all()
    )
    videos = (
        db.query(
            EmprestimoVideo.emprestimo_id,
            EmprestimoVideo.filename,
            EmprestimoVideo.total_size,
            EmprestimoVideo.content_type,
            EmprestimoVideo.criado_em,
        )
        .filter(EmprestimoVideo.cliente_id == cliente_id)
        .all()
    )
    video_map = {
        v.emprestimo_id: {
            "filename": v.filename,
            "total_size": v.total_size,
            "content_type": v.content_type,
            "criado_em": v.criado_em.isoformat() if v.criado_em else None,
        }
        for v in videos
    }
    return [
        {
            "emprestimo_id": e.id,
            "numero_contrato": e.numero_contrato,
            "valor_principal": e.valor_emprestado,
            "valor_total": e.valor_emprestado * (1 + (e.taxa_juros / 100)),
            "status": e.status,
            "data_emprestimo": e.criado_em.isoformat() if e.criado_em else None,
            "tem_video": e.id in video_map,
            "video_info": video_map.get(e.id),
        }
        for e in emprestimos
    ]
