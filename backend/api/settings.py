"""Routes des paramètres (modifiables depuis le dashboard)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..analyzers.base import PRODUCT_TYPE_LABELS
from ..analyzers.nike_analyzer import MODELS
from ..analyzers.text_utils import CLOTHING_SIZES, COLOR_PATTERNS, CONDITION_LABELS, CONDITIONS
from ..app_settings import AppConfig, load_config, save_config
from ..database import get_db
from ..models import ReferencePrice
from .auth import require_auth
from .schemas import ReferencePriceIn

router = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])


@router.get("/settings")
def get_settings_route():
    return load_config().model_dump()


@router.put("/settings")
def put_settings(cfg: AppConfig):
    return save_config(cfg).model_dump()


@router.post("/settings/reset")
def reset_settings():
    return save_config(AppConfig()).model_dump()


@router.get("/settings/options")
def options():
    """Valeurs possibles pour construire les formulaires du dashboard."""
    return {
        "conditions": [{"value": c, "label": CONDITION_LABELS[c]} for c in CONDITIONS],
        "clothing_sizes": CLOTHING_SIZES,
        "shoe_sizes": [str(x / 2).rstrip("0").rstrip(".") for x in range(70, 99)],
        "colors": sorted({name for name, _ in COLOR_PATTERNS}),
        "product_types": PRODUCT_TYPE_LABELS,
        "nike_models": [{"key": m.key, "name": m.name} for m in MODELS],
    }


@router.get("/reference-prices")
def list_refs(db: Session = Depends(get_db)):
    rows = db.execute(select(ReferencePrice).order_by(ReferencePrice.category, ReferencePrice.model_key,
                                                      ReferencePrice.product_type)).scalars()
    return [{"id": r.id, "category": r.category, "model_key": r.model_key, "product_type": r.product_type,
             "price": r.price, "note": r.note} for r in rows]


@router.put("/reference-prices")
def upsert_ref(body: ReferencePriceIn, db: Session = Depends(get_db)):
    row = db.execute(select(ReferencePrice).where(ReferencePrice.category == body.category,
                                                  ReferencePrice.model_key == body.model_key,
                                                  ReferencePrice.product_type == body.product_type)).scalar_one_or_none()
    if row:
        row.price, row.note = body.price, body.note
    else:
        row = ReferencePrice(**body.model_dump())
        db.add(row)
    db.flush()
    return {"id": row.id, **body.model_dump()}


@router.delete("/reference-prices/{ref_id}")
def delete_ref(ref_id: int, db: Session = Depends(get_db)):
    row = db.get(ReferencePrice, ref_id)
    if not row:
        raise HTTPException(404, "Introuvable")
    db.delete(row)
    return {"deleted": ref_id}
