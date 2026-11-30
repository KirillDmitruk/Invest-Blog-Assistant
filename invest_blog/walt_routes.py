"""Validated, CSRF-protected manual portfolio API."""
from datetime import date
from decimal import Decimal, DecimalException
import os
import re
from threading import Lock
from time import monotonic
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field, field_validator, model_validator
from requests import RequestException

from . import bybit_portfolio, capital_live, monthly_reports
from .monthly_sync import MonthlySync
from .monthly_investments import fetch_cbr_usd
from .tinvest import TInvestError
from .walt_portfolio import Conflict, MANUAL_SOURCES, WALT_TOTALS, WaltPortfolio, now

Number = Annotated[Decimal, Field(ge=0, le=Decimal('1000000000000'), max_digits=30, decimal_places=18, allow_inf_nan=False)]
SignedMoney = Annotated[Decimal, Field(ge=-1_000_000_000_000, le=1_000_000_000_000,
                                     max_digits=20, decimal_places=8, allow_inf_nan=False)]
Percent = Annotated[Decimal, Field(ge=-100, le=1_000_000_000, max_digits=16, decimal_places=6, allow_inf_nan=False)]


class Revision(BaseModel):
    revision: int = Field(ge=0, strict=True)


class Position(BaseModel):
    symbol: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=150)
    kind: Literal['crypto', 'stablecoin', 'tokenized_stock', 'tokenized_etf', 'other']
    quantity: Number
    unit_price_usd: Number | None = None
    cost_usd: Number | None = None
    valued_on: date
    notes: str = Field(default='', max_length=1500)

    @field_validator('symbol', 'name', 'notes')
    @classmethod
    def strip_text(cls, value, info):
        value = value.strip()
        if info.field_name != 'notes' and not value:
            raise ValueError('Поле не должно быть пустым')
        if info.field_name == 'symbol' and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/-]*', value):
            raise ValueError('Укажи точный тикер латиницей, например BTC или SPYx')
        return value

    @field_validator('quantity')
    @classmethod
    def positive_quantity(cls, value):
        if value <= 0:
            raise ValueError('Количество должно быть больше нуля; закрытую позицию удали')
        return value

    @field_validator('valued_on')
    @classmethod
    def past_date(cls, value):
        if value > now().date():
            raise ValueError('Дата оценки не может быть в будущем')
        return value


class PositionUpdate(Position, Revision):
    pass


class ManualValuation(BaseModel):
    source: str
    name: str = Field(min_length=1, max_length=150)
    currency: Literal['RUB', 'USD', 'USDT']
    value: Number
    valued_on: date
    pnl_amount: SignedMoney | None = None
    pnl_pct: Percent | None = None
    locked: bool = False
    quote_symbol: str | None = Field(default=None, max_length=12)
    anchor_price_usd: Number | None = None
    quantity: Number | None = None

    @field_validator('quote_symbol')
    @classmethod
    def normalize_symbol(cls, value):
        return value.strip().upper() if value is not None else None

    @field_validator('name', mode='before')
    @classmethod
    def trim_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode='after')
    def validate_valuation(self):
        if self.source not in MANUAL_SOURCES:
            raise ValueError('Выбери площадку из списка')
        if self.valued_on > now().date():
            raise ValueError('Дата оценки не может быть в будущем')
        if self.source == 'tinvest' and self.currency != 'RUB':
            raise ValueError('Общая оценка Т-Инвестиций задаётся в рублях')
        if self.source in WALT_TOTALS and self.currency != 'USD':
            raise ValueError('Сводная оценка Walt задаётся в USD')
        if self.locked and (self.source == 'tinvest' or self.source in WALT_TOTALS):
            raise ValueError('Заблокированный актив добавь отдельной оценкой')
        if self.pnl_amount is not None and self.pnl_pct is not None:
            raise ValueError('Укажи результат в деньгах или в процентах')
        if self.pnl_amount is not None and self.pnl_amount > self.value:
            raise ValueError('Прибыль по открытой позиции не может превышать текущую стоимость')
        if self.pnl_pct == -100 and self.value > 0:
            raise ValueError('При убытке 100% текущая стоимость равна нулю')
        if self.quote_symbol and self.quote_symbol not in capital_live.REFERENCE_SYMBOLS.get(self.source, ()):
            raise ValueError('Выбери точный тикер из группы Walt')
        if self.quote_symbol and self.anchor_price_usd is None and self.quantity is None:
            raise ValueError('Укажи цену на дату оценки или точное количество')
        if self.anchor_price_usd is not None or self.quantity is not None:
            if not self.quote_symbol:
                raise ValueError('Для переоценки позиции нужен тикер Walt')
            if self.anchor_price_usd == 0 or self.quantity == 0:
                raise ValueError('Цена и количество должны быть больше нуля')
        return self


class ManualValuationUpdate(ManualValuation, Revision):
    pass


class WaltCashMovement(BaseModel):
    request_id: UUID
    kind: Literal['deposit', 'withdrawal', 'purchase', 'sale']
    amount_usdt: Annotated[Decimal, Field(gt=0, le=1_000_000_000, decimal_places=2, allow_inf_nan=False)]
    occurred_on: date
    reflected: bool = False
    note: str = Field(default='', max_length=400)

    @field_validator('occurred_on')
    @classmethod
    def past_date(cls, value):
        return Position.past_date(value)

    @field_validator('note')
    @classmethod
    def trim_note(cls, value):
        return value.strip()


class Fx(Revision):
    rate: Annotated[Decimal, Field(gt=0, le=1000000, max_digits=18, decimal_places=10, allow_inf_nan=False)]
    as_of: date

    @field_validator('as_of')
    @classmethod
    def past_date(cls, value):
        return Position.past_date(value)


def register_walt_routes(app, db_path, require_editor):
    store = WaltPortfolio(db_path)
    router = APIRouter(prefix='/api/assets')

    def accounts():
        return tuple(x.strip() for x in os.getenv('TINVEST_ACCOUNT_IDS', '').split(',') if x.strip())

    live_locks = {name: Lock() for name in ('tinvest', 'walt')}
    last_refresh = {}
    monthly_sync = MonthlySync()

    def save_monthly(ids):
        points = store.report_points(ids, capture=True)
        if points and os.getenv('PULSE_CAPITAL_SYNC')=='true':
            try:
                monthly_sync.sync(points)
            except (ImportError, ValueError):
                pass

    def update_once(source, update, message):
        with live_locks[source]:
            previous = last_refresh.get(source)
            if previous and monotonic() - previous[0] < 55:
                if not previous[1]:
                    raise HTTPException(503, message)
                return {'status': 'cached'}
            try:
                update()
            except (TInvestError, RequestException, DecimalException, AttributeError, TypeError, ValueError):
                last_refresh[source] = (monotonic(), False)
                raise HTTPException(503, message) from None
            last_refresh[source] = (monotonic(), True)
            return {'status': 'saved'}

    @router.get('/overview')
    def overview():
        ids = accounts()
        return {**store.summary(ids), 'bybit_configured': bybit_portfolio.configured(),
                'tinvest_configured': bool(ids and os.getenv('TINVEST_TOKEN', '').strip()),
                'walt_quote_symbols': capital_live.REFERENCE_SYMBOLS}

    @router.post('/tinvest/refresh')
    def refresh_broker(request: Request, background_tasks: BackgroundTasks):
        require_editor(request)
        ids = accounts()
        token = os.getenv('TINVEST_TOKEN', '').strip()
        if not token or not ids:
            raise HTTPException(409, 'Для обновления нужны TINVEST_TOKEN и TINVEST_ACCOUNT_IDS.')
        def update():
            timezone = ZoneInfo(os.getenv('TIMEZONE', 'Europe/Moscow'))
            store.save_live_broker(capital_live.broker_snapshot(token, ids, timezone))
        result = update_once('tinvest', update, 'Т-Инвестиции не ответили. Показана последняя сохранённая оценка.')
        if result['status']=='saved':
            background_tasks.add_task(save_monthly, ids)
        return result

    @router.post('/walt/quotes/refresh')
    def refresh_walt_quotes(request: Request, background_tasks: BackgroundTasks):
        require_editor(request)
        symbols = store.walt_quote_symbols()
        if not symbols:
            return {'status': 'no_positions'}
        def update():
            store.save_walt_quotes(capital_live.market_quotes(symbols))
        result = update_once('walt', update, 'CoinGecko не вернул котировки. Показаны последние сохранённые цены.')
        if result['status']=='saved':
            background_tasks.add_task(save_monthly, accounts())
        return result

    @router.get('/monthly-report')
    def monthly_preview(month: str):
        try:
            draft = monthly_reports.render_month(month, store.report_points(accounts()))
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from None
        return {'period':draft.period, 'body':draft.body}

    @router.post('/monthly-report/sync')
    def monthly_refresh(request: Request):
        require_editor(request)
        if os.getenv('PULSE_CAPITAL_SYNC')!='true':
            raise HTTPException(409, 'Облачная синхронизация выключена в настройках.')
        try:
            result = monthly_sync.sync(store.report_points(accounts(),capture=True),force=True)
        except (ImportError, ValueError):
            raise HTTPException(503, 'GitHub не подтвердил обновление сводки.') from None
        return {'status':result}

    @router.post('/bybit/refresh')
    def refresh_bybit(request: Request):
        require_editor(request)
        if not bybit_portfolio.configured():
            raise HTTPException(409, 'Добавь ключ и секрет Bybit в локальный .env.')
        try:
            snapshot = bybit_portfolio.fetch_portfolio()
        except bybit_portfolio.BybitError as exc:
            raise HTTPException(503, str(exc)) from None
        store.save_bybit(snapshot, accounts())
        return {'status': 'saved'}

    @router.get('/history')
    def history():
        return store.history()

    @router.post('/walt/movements', status_code=201)
    def record_walt_movement(payload: WaltCashMovement, request: Request):
        require_editor(request)
        try:
            return {'id': store.add_walt_cash_movement(payload.model_dump(), accounts())}
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from None

    @router.delete('/walt/movements/{movement_id}', status_code=204)
    def undo_walt_movement(movement_id: int, request: Request):
        require_editor(request)
        try:
            store.undo_walt_cash_movement(movement_id, accounts())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from None

    @router.post('/manual', status_code=201)
    def add_manual(payload: ManualValuation, request: Request):
        require_editor(request)
        try:
            return store.save_manual(payload.model_dump(), account_ids=accounts())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.put('/manual/{valuation_id}')
    def edit_manual(valuation_id: int, payload: ManualValuationUpdate, request: Request):
        require_editor(request)
        try:
            return store.save_manual(payload.model_dump(exclude={'revision'}), valuation_id,
                                     payload.revision, accounts())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.delete('/manual/{valuation_id}', status_code=204)
    def remove_manual(valuation_id: int, payload: Revision, request: Request):
        require_editor(request)
        try:
            store.delete_manual(valuation_id, payload.revision, accounts())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.post('/walt', status_code=201)
    def create(payload: Position, request: Request):
        require_editor(request)
        try:
            return store.save(payload.model_dump(), account_ids=accounts())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.put('/walt/{position_id}')
    def update(position_id: int, payload: PositionUpdate, request: Request):
        require_editor(request)
        try:
            return store.save(payload.model_dump(exclude={'revision'}), position_id, payload.revision, accounts())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.delete('/walt/{position_id}', status_code=204)
    def delete(position_id: int, payload: Revision, request: Request):
        require_editor(request)
        try:
            store.delete(position_id, payload.revision, accounts())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.put('/fx')
    def fx(payload: Fx, request: Request):
        require_editor(request)
        try:
            return store.set_fx(payload.rate, payload.as_of, 'manual', payload.revision, accounts())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.post('/fx/cbr')
    def cbr(payload: Revision, request: Request):
        require_editor(request)
        try:
            result = fetch_cbr_usd()
            checked = Fx(rate=result['rate'], as_of=result['date'], revision=payload.revision)
        except Exception as exc:
            raise HTTPException(503, 'Курс ЦБ недоступен. Сохранённый курс не изменён.') from exc
        try:
            return store.set_fx(checked.rate, checked.as_of, 'cbr', checked.revision, accounts())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.post('/snapshot', status_code=201)
    def snapshot(request: Request):
        require_editor(request)
        store.capture(accounts())
        return {'status': 'saved'}

    app.include_router(router)
    return store
