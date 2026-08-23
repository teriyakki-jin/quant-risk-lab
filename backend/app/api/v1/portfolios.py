from uuid import UUID

from fastapi import APIRouter, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import SessionDep
from app.core.errors import ApiError
from app.db.models import Portfolio, PortfolioPosition
from app.schemas.portfolio import PortfolioInput, PortfolioResponse

router = APIRouter(prefix="/portfolios", tags=["portfolios"])


def _portfolio_query():
    return select(Portfolio).options(selectinload(Portfolio.positions))


def _get_portfolio(session: Session, portfolio_id: UUID) -> Portfolio:
    portfolio = session.scalar(_portfolio_query().where(Portfolio.id == str(portfolio_id)))
    if portfolio is None:
        raise ApiError(404, "portfolio_not_found", "Portfolio was not found")
    return portfolio


def _replace_positions(portfolio: Portfolio, payload: PortfolioInput) -> None:
    portfolio.positions = [
        PortfolioPosition(symbol=item.symbol, weight=item.weight, order_index=index)
        for index, item in enumerate(payload.positions)
    ]


@router.post("", response_model=PortfolioResponse, status_code=status.HTTP_201_CREATED)
def create_portfolio(payload: PortfolioInput, session: SessionDep) -> Portfolio:
    portfolio = Portfolio(name=payload.name, base_currency=payload.base_currency)
    _replace_positions(portfolio, payload)
    session.add(portfolio)
    session.commit()
    return _get_portfolio(session, UUID(portfolio.id))


@router.get("", response_model=list[PortfolioResponse])
def list_portfolios(session: SessionDep) -> list[Portfolio]:
    return list(session.scalars(_portfolio_query().order_by(Portfolio.created_at, Portfolio.id)))


@router.get("/{portfolio_id}", response_model=PortfolioResponse)
def get_portfolio(portfolio_id: UUID, session: SessionDep) -> Portfolio:
    return _get_portfolio(session, portfolio_id)


@router.put("/{portfolio_id}", response_model=PortfolioResponse)
def update_portfolio(
    portfolio_id: UUID,
    payload: PortfolioInput,
    session: SessionDep,
) -> Portfolio:
    portfolio = _get_portfolio(session, portfolio_id)
    portfolio.name = payload.name
    portfolio.base_currency = payload.base_currency
    portfolio.positions.clear()
    session.flush()
    _replace_positions(portfolio, payload)
    session.commit()
    return _get_portfolio(session, portfolio_id)
