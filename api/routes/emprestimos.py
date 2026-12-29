from fastapi import APIRouter, Depends, HTTPException, Header, Query, Request, Response
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional
from datetime import date
from pydantic import BaseModel
from database.connection import get_session
from services.emprestimo_service import EmprestimoService
from api.security import get_current_user, get_current_user_media
from models.emprestimo_video import EmprestimoVideo, EmprestimoVideoChunk

class EmprestimoCreate(BaseModel):
    cliente_id: int
    valor_solicitado: float
    taxa_juros: float
    data_vencimento: date
    tipo_garantia: Optional[str] = "SEM_GARANTIA"
    garantia_desc: Optional[str] = ""
    promissoria_status: Optional[str] = "NAO_EXIGIDA"
    fiador: Optional[str] = ""
    observacoes: Optional[str] = ""
    modalidade: Optional[str] = "MENSAL"
    cobrar_juros_diario: Optional[bool] = False
    valor_juros_diario: Optional[float] = 0.0

router = APIRouter(prefix="/emprestimos", tags=["Empréstimos"])
emprestimo_service = EmprestimoService()

@router.get("/")
def listar_emprestimos(db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    emprestimos = emprestimo_service.get_all(db)
    videos = db.query(
        EmprestimoVideo.emprestimo_id,
        EmprestimoVideo.filename,
        EmprestimoVideo.total_size,
        EmprestimoVideo.content_type,
        EmprestimoVideo.criado_em,
    ).all()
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
            "id": e.id,
            "numero_contrato": e.numero_contrato,
            "cliente_id": e.cliente_id,
            "cliente_nome": e.cliente.nome if e.cliente else "N/A",
            "valor_principal": e.valor_emprestado,
            "valor_total": e.valor_emprestado * (1 + (e.taxa_juros/100)),
            "taxa_juros": e.taxa_juros,
            "data_vencimento": e.data_vencimento.isoformat() if e.data_vencimento else None,
            "status": e.status,
            "modalidade": e.modalidade if hasattr(e, 'modalidade') else "MENSAL",
            "data_emprestimo": e.criado_em.isoformat() if e.criado_em else None,
            "qtd_garantias": len(e.garantias) if e.garantias else 0,
            "tem_video": e.id in video_map,
            "video_info": video_map.get(e.id),
            "cobrar_juros_diario": bool(getattr(e, "cobrar_juros_diario", False)),
            "valor_juros_diario": float(getattr(e, "valor_juros_diario", 0.0) or 0.0),
        }
        for e in emprestimos
    ]

@router.post("/")
def criar_emprestimo(emprestimo: EmprestimoCreate, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    try:
        novo = emprestimo_service.create_loan(
            db=db,
            cliente_id=emprestimo.cliente_id,
            valor_solicitado=emprestimo.valor_solicitado,
            taxa_juros=emprestimo.taxa_juros,
            data_vencimento=emprestimo.data_vencimento,
            tipo_garantia=emprestimo.tipo_garantia,
            garantia_desc=emprestimo.garantia_desc,
            promissoria_status=emprestimo.promissoria_status,
            fiador=emprestimo.fiador,
            observacoes=emprestimo.observacoes,
            modalidade=emprestimo.modalidade,
            cobrar_juros_diario=bool(emprestimo.cobrar_juros_diario),
            valor_juros_diario=float(emprestimo.valor_juros_diario or 0.0),
        )
        return {"id": novo.id, "numero_contrato": novo.numero_contrato, "status": novo.status}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{emprestimo_id}/parcelas")
def listar_parcelas(emprestimo_id: int, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    try:
        emprestimo = emprestimo_service.get_by_id(db, emprestimo_id)
        if not emprestimo:
            raise HTTPException(status_code=404, detail="Empréstimo não encontrado.")
        return [
            {
                "id": p.id,
                "numero_parcela": p.numero_parcela,
                "data_vencimento": p.data_vencimento.isoformat() if p.data_vencimento else None,
                "capital": p.capital,
                "juros": p.juros,
                "valor_atualizado": p.valor_atualizado,
                "status": p.status
            }
            for p in emprestimo.parcelas
        ]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

class EmprestimoUpdate(BaseModel):
    valor_solicitado: float
    taxa_juros: float
    data_vencimento: date
    cobrar_juros_diario: Optional[bool] = False
    valor_juros_diario: Optional[float] = 0.0

@router.put("/{emprestimo_id}")
def atualizar_emprestimo(emprestimo_id: int, dados: EmprestimoUpdate, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    try:
        atualizado = emprestimo_service.update_loan(
            db=db,
            emprestimo_id=emprestimo_id,
            valor=dados.valor_solicitado,
            taxa_juros=dados.taxa_juros,
            data_vencimento=dados.data_vencimento,
            cobrar_juros_diario=bool(dados.cobrar_juros_diario),
            valor_juros_diario=float(dados.valor_juros_diario or 0.0),
        )
        return {"id": atualizado.id, "numero_contrato": atualizado.numero_contrato, "status": atualizado.status}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/{emprestimo_id}/cancelar")
def cancelar_emprestimo(emprestimo_id: int, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    try:
        cancelado = emprestimo_service.cancel_loan(db, emprestimo_id)
        return {"id": cancelado.id, "numero_contrato": cancelado.numero_contrato, "status": cancelado.status}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Garantias ──────────────────────────────────────────────────

from repositories.garantia_repository import GarantiaRepository

garantia_repo = GarantiaRepository()

class GarantiaCreate(BaseModel):
    tipo: str  # VEICULO, IMOVEL, EQUIPAMENTO, JOIA, OUTRO
    descricao: str
    valor_estimado: Optional[float] = None
    observacoes: Optional[str] = ""
    status: Optional[str] = "RETIDO"

class GarantiaUpdate(BaseModel):
    tipo: Optional[str] = None
    descricao: Optional[str] = None
    valor_estimado: Optional[float] = None
    observacoes: Optional[str] = None
    status: Optional[str] = None

@router.get("/{emprestimo_id}/garantias")
def listar_garantias(emprestimo_id: int, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    garantias = garantia_repo.get_by_emprestimo(db, emprestimo_id)
    return [
        {
            "id": g.id,
            "emprestimo_id": g.emprestimo_id,
            "tipo": g.tipo,
            "descricao": g.descricao,
            "valor_estimado": g.valor_estimado,
            "observacoes": g.observacoes,
            "status": g.status,
            "criado_em": g.criado_em.isoformat() if g.criado_em else None
        }
        for g in garantias
    ]

@router.post("/{emprestimo_id}/garantias")
def criar_garantia(emprestimo_id: int, garantia: GarantiaCreate, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    # Verifica se o empréstimo existe
    emprestimo = emprestimo_service.get_by_id(db, emprestimo_id)
    if not emprestimo:
        raise HTTPException(status_code=404, detail="Empréstimo não encontrado.")
    try:
        nova = garantia_repo.create(db, {
            "emprestimo_id": emprestimo_id,
            "tipo": garantia.tipo,
            "descricao": garantia.descricao,
            "valor_estimado": garantia.valor_estimado,
            "observacoes": garantia.observacoes,
            "status": garantia.status or "RETIDO"
        })
        return {"id": nova.id, "tipo": nova.tipo, "descricao": nova.descricao}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/{emprestimo_id}/garantias/{garantia_id}")
def atualizar_garantia(emprestimo_id: int, garantia_id: int, dados: GarantiaUpdate, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    garantia = garantia_repo.get(db, garantia_id)
    if not garantia or garantia.emprestimo_id != emprestimo_id:
        raise HTTPException(status_code=404, detail="Garantia não encontrada.")
    update_data = {k: v for k, v in dados.dict().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="Nenhum dado para atualizar.")
    atualizada = garantia_repo.update(db, garantia, update_data)
    return {"id": atualizada.id, "tipo": atualizada.tipo, "descricao": atualizada.descricao, "status": atualizada.status}

@router.delete("/{emprestimo_id}/garantias/{garantia_id}")
def remover_garantia(emprestimo_id: int, garantia_id: int, db: Session = Depends(get_session), _user: dict = Depends(get_current_user)):
    garantia = garantia_repo.get(db, garantia_id)
    if not garantia or garantia.emprestimo_id != emprestimo_id:
        raise HTTPException(status_code=404, detail="Garantia não encontrada.")
    garantia_repo.delete(db, garantia_id)
    return {"ok": True, "message": "Garantia removida com sucesso."}


# ── Vídeo de Confirmação do Empréstimo ─────────────────────────

MAX_STREAM_BYTES = 1536 * 1024  # 1.5 MB por resposta (compatível com limite da Vercel)


class VideoInitRequest(BaseModel):
    filename: str
    content_type: Optional[str] = "video/mp4"
    total_size: int
    total_chunks: int


@router.post("/{emprestimo_id}/video/init")
def iniciar_upload_video(
    emprestimo_id: int,
    dados: VideoInitRequest,
    db: Session = Depends(get_session),
    _user: dict = Depends(get_current_user),
):
    emprestimo = emprestimo_service.get_by_id(db, emprestimo_id)
    if not emprestimo:
        raise HTTPException(status_code=404, detail="Empréstimo não encontrado.")
    if dados.total_size <= 0 or dados.total_chunks <= 0:
        raise HTTPException(status_code=400, detail="Arquivo de vídeo inválido.")

    existente = db.query(EmprestimoVideo).filter(EmprestimoVideo.emprestimo_id == emprestimo_id).first()
    if existente:
        db.delete(existente)
        db.commit()

    video = EmprestimoVideo(
        emprestimo_id=emprestimo_id,
        cliente_id=emprestimo.cliente_id,
        filename=dados.filename[:255],
        content_type=dados.content_type or "video/mp4",
        total_size=dados.total_size,
        total_chunks=dados.total_chunks,
    )
    db.add(video)
    db.commit()
    db.refresh(video)
    return {"video_id": video.id}


@router.post("/{emprestimo_id}/video/chunk")
async def enviar_chunk_video(
    emprestimo_id: int,
    request: Request,
    video_id: int = Query(...),
    chunk_index: int = Query(...),
    db: Session = Depends(get_session),
    _user: dict = Depends(get_current_user),
):
    video = db.query(EmprestimoVideo).filter(
        EmprestimoVideo.id == video_id,
        EmprestimoVideo.emprestimo_id == emprestimo_id,
    ).first()
    if not video:
        raise HTTPException(status_code=404, detail="Sessão de upload de vídeo não encontrada.")

    raw_bytes = await request.body()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Parte do vídeo vazia.")

    chunk = EmprestimoVideoChunk(
        video_id=video.id,
        chunk_index=chunk_index,
        data=raw_bytes,
    )
    db.add(chunk)
    db.commit()
    return {"ok": True, "chunk_index": chunk_index}


@router.get("/{emprestimo_id}/video/info")
def info_video(
    emprestimo_id: int,
    db: Session = Depends(get_session),
    _user: dict = Depends(get_current_user),
):
    video = db.query(EmprestimoVideo).filter(EmprestimoVideo.emprestimo_id == emprestimo_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado.")
    return {
        "id": video.id,
        "emprestimo_id": video.emprestimo_id,
        "cliente_id": video.cliente_id,
        "filename": video.filename,
        "content_type": video.content_type,
        "total_size": video.total_size,
        "total_chunks": video.total_chunks,
        "criado_em": video.criado_em.isoformat() if video.criado_em else None,
    }


@router.get("/{emprestimo_id}/video/chunk/{chunk_index}")
def baixar_chunk_video(
    emprestimo_id: int,
    chunk_index: int,
    db: Session = Depends(get_session),
    _user: dict = Depends(get_current_user),
):
    video = db.query(EmprestimoVideo).filter(EmprestimoVideo.emprestimo_id == emprestimo_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado.")
    chunk = db.query(EmprestimoVideoChunk).filter(
        EmprestimoVideoChunk.video_id == video.id,
        EmprestimoVideoChunk.chunk_index == chunk_index,
    ).first()
    if not chunk:
        raise HTTPException(status_code=404, detail="Parte do vídeo não encontrada.")
    return Response(content=chunk.data, media_type="application/octet-stream")


@router.get("/{emprestimo_id}/video/stream")
def stream_video(
    emprestimo_id: int,
    range_header: Optional[str] = Header(None, alias="Range"),
    db: Session = Depends(get_session),
    _user: dict = Depends(get_current_user_media),
):
    video = db.query(EmprestimoVideo).filter(EmprestimoVideo.emprestimo_id == emprestimo_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado.")

    chunk_meta = (
        db.query(EmprestimoVideoChunk.chunk_index, func.length(EmprestimoVideoChunk.data).label("size"))
        .filter(EmprestimoVideoChunk.video_id == video.id)
        .order_by(EmprestimoVideoChunk.chunk_index)
        .all()
    )
    if not chunk_meta:
        raise HTTPException(status_code=404, detail="Dados do vídeo não encontrados.")

    total_size = sum(m.size for m in chunk_meta)
    start = 0
    end = min(total_size - 1, MAX_STREAM_BYTES - 1)

    if range_header and range_header.startswith("bytes="):
        spec = range_header.replace("bytes=", "", 1).split(",")[0].strip()
        parts = spec.split("-")
        if parts[0]:
            start = int(parts[0])
            end = int(parts[1]) if len(parts) > 1 and parts[1] else min(total_size - 1, start + MAX_STREAM_BYTES - 1)
        elif len(parts) > 1 and parts[1]:
            suffix = int(parts[1])
            start = max(0, total_size - suffix)
            end = total_size - 1

    if start >= total_size or start < 0:
        raise HTTPException(status_code=416, detail="Range inválido.")

    end = min(end, total_size - 1, start + MAX_STREAM_BYTES - 1)

    needed_indices = []
    offset = 0
    chunk_ranges = {}
    for m in chunk_meta:
        c_start = offset
        c_end = offset + m.size - 1
        if c_end >= start and c_start <= end:
            needed_indices.append(m.chunk_index)
            chunk_ranges[m.chunk_index] = (c_start, c_end)
        offset += m.size

    chunks = (
        db.query(EmprestimoVideoChunk)
        .filter(
            EmprestimoVideoChunk.video_id == video.id,
            EmprestimoVideoChunk.chunk_index.in_(needed_indices),
        )
        .order_by(EmprestimoVideoChunk.chunk_index)
        .all()
    )

    buffer = bytearray()
    for ch in chunks:
        c_start, _ = chunk_ranges[ch.chunk_index]
        slice_start = max(0, start - c_start)
        slice_end = min(len(ch.data), end - c_start + 1)
        buffer.extend(ch.data[slice_start:slice_end])

    headers = {
        "Content-Range": f"bytes {start}-{end}/{total_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(len(buffer)),
        "Content-Disposition": f'inline; filename="{video.filename}"',
        "Cache-Control": "no-store",
    }
    return Response(content=bytes(buffer), status_code=206, media_type=video.content_type, headers=headers)


@router.delete("/{emprestimo_id}/video")
def remover_video(
    emprestimo_id: int,
    db: Session = Depends(get_session),
    _user: dict = Depends(get_current_user),
):
    video = db.query(EmprestimoVideo).filter(EmprestimoVideo.emprestimo_id == emprestimo_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado.")
    db.delete(video)
    db.commit()
    return {"ok": True, "message": "Vídeo removido com sucesso."}
