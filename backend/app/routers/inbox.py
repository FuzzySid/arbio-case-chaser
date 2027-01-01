from datetime import datetime

import anthropic
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import inbox
from app.arbio_data import ArbioData, ArbioDataMissing, load_arbio_data

router = APIRouter(tags=["inbox"])


class DraftRequest(BaseModel):
    at: datetime


class ApproveRequest(BaseModel):
    at: datetime
    text: str = Field(min_length=1)


def _data() -> ArbioData:
    try:
        return load_arbio_data()
    except ArbioDataMissing as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/inbox/s01")
def get_inbox():
    return inbox.overview(_data())


@router.post("/inbox/s01/draft")
def draft_reply(request: DraftRequest):
    data = _data()
    try:
        return inbox.draft(data, request.at)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="No guest message at that time") from exc
    except anthropic.AuthenticationError as exc:
        raise HTTPException(status_code=503, detail="Anthropic rejected the API key. Check ANTHROPIC_API_KEY in backend/.env.") from exc
    except anthropic.APIError as exc:
        raise HTTPException(status_code=502, detail="The model service could not draft a reply. Try again.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/inbox/s01/approve")
def approve_reply(request: ApproveRequest):
    data = _data()
    try:
        return inbox.approve(data, request.at, request.text.strip())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="No guest message at that time") from exc
