import jwt
import os
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends, HTTPException, Header, Query, status
from fastapi.security import OAuth2PasswordBearer

# SECRET_KEY lida da variável de ambiente (configurada no Vercel)
# Em dev local, usa um valor padrão (NÃO use em produção sem a variável de ambiente)
SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "capitalcredity_local_dev_only_not_for_production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 12  # 12 horas

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciais inválidas ou expiradas",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = str(payload.get("sub"))
        if not user_id:
            raise credentials_exception
        
        # Em um sistema complexo, buscaríamos o usuário no banco aqui:
        # user = db.query(User).filter(User.id == user_id).first()
        # Mas para a blindagem, apenas o token válido basta.
        
        return {"user_id": user_id, "role": payload.get("role")}
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expirado. Por favor, faça login novamente.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise credentials_exception


def get_current_user_media(
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
):
    """Autentica via header Bearer ou query param ?token= (para tags <video>)."""
    jwt_token = token
    if not jwt_token and authorization and authorization.lower().startswith("bearer "):
        jwt_token = authorization.split(" ", 1)[1].strip()
    if not jwt_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas ou ausentes",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return get_current_user(jwt_token)
