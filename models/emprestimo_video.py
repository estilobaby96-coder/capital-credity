from sqlalchemy import Column, Integer, String, LargeBinary, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database.base import Base


class EmprestimoVideo(Base):
    __tablename__ = "emprestimo_videos"

    id = Column(Integer, primary_key=True, index=True)
    emprestimo_id = Column(Integer, ForeignKey("emprestimos.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    content_type = Column(String(100), nullable=False, default="video/mp4")
    total_size = Column(Integer, nullable=False, default=0)
    total_chunks = Column(Integer, nullable=False, default=0)

    criado_em = Column(DateTime(timezone=True), server_default=func.now())

    emprestimo = relationship("Emprestimo", back_populates="video")
    chunks = relationship(
        "EmprestimoVideoChunk",
        back_populates="video",
        cascade="all, delete-orphan",
        order_by="EmprestimoVideoChunk.chunk_index",
    )


class EmprestimoVideoChunk(Base):
    __tablename__ = "emprestimo_video_chunks"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("emprestimo_videos.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    data = Column(LargeBinary, nullable=False)

    video = relationship("EmprestimoVideo", back_populates="chunks")

