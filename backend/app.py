"""Local single-user TripSeek application. Run `flask --app app init-db` first."""
import json
import math
import os
from datetime import date
from pathlib import Path

import click
from dotenv import load_dotenv, dotenv_values
from flask import Flask, jsonify, request, g
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import URL, select
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException
from flights import FlightSearch, FlightError
from gemini import GeminiAssistant, GeminiError, AssistantQuotaError, validate_history
from destination_catalog import recommended_catalog
from annual_catalog import AnnualCatalog
from daily_usage import DailyUsage, RedisDailyUsage, UsageUnavailable

db = SQLAlchemy()
ROOT = Path(__file__).resolve().parent

class LiveFavorite(db.Model):
    __tablename__ = 'live_favorites'
    destination_id = db.Column(db.Integer, primary_key=True)
    payload = db.Column(db.Text, nullable=False)

def json_body():
    payload = request.get_json()
    if not isinstance(payload, dict):
        raise ValueError("請傳入 JSON 物件。")
    return payload

def favorite_expired(item):
    try:
        return date.fromisoformat(item['date'].split('→')[0].strip()) < date.today()
    except (KeyError, TypeError, AttributeError, ValueError):
        return False

def validate_search(payload):
    if payload.get('budget_type', 'airfare') != 'airfare':
        raise ValueError('不支援這個預算類型。')
    if payload.get('locale', 'zh-TW') not in ('zh-TW', 'en'):
        raise ValueError('不支援這個語言設定。')
    if payload.get("origin") not in ("台北 (TPE)", "高雄 (KHH)"):
        raise ValueError("請選擇有效的出發地。")
    try:
        start = date.fromisoformat(payload.get("start", ""))
        end = date.fromisoformat(payload.get("end", ""))
    except (TypeError, ValueError):
        raise ValueError("請提供有效的出發與回程日期。") from None
    if end < start:
        raise ValueError("回程日期不可早於出發日期。")
    budget = payload.get("budget")
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not 1 <= budget <= 10000000 or int(budget) != budget:
        raise ValueError("預算必須是 1 至 10,000,000 元的整數。")
    country = payload.get("country", "")
    if not isinstance(country, str) or len(country) > 40:
        raise ValueError("國家格式不正確。")
    return int(budget), country

def create_app(test_config=None):
    load_dotenv(ROOT / ".env", override=True)
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.config.update(
        SQLALCHEMY_DATABASE_URI=URL.create(
            "mysql+pymysql",
            username=os.getenv("DB_USER", "tripmind"),
            password=os.getenv("DB_PASSWORD", ""),
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "3306")),
            database=os.getenv("DB_NAME", "tripmind"),
            query={"charset": "utf8mb4"},
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "connect_args": {"connect_timeout": 5}},
        MAX_CONTENT_LENGTH=192 * 1024,
        FLIGHT_PROVIDER=os.getenv('FLIGHT_PROVIDER', 'serpapi'),
        SERPAPI_API_KEY=os.getenv('SERPAPI_API_KEY', '').strip(),
        SERPAPI_RELOAD_ENV=not bool(test_config),
        OPENROUTER_API_KEY=os.getenv("OPENROUTER_API_KEY", "").strip(),
        OPENROUTER_MODEL=os.getenv("OPENROUTER_MODEL", "openrouter/free").strip(),
        AI_DAILY_LIMIT=None if test_config else int(os.getenv('AI_DAILY_LIMIT', '50')),
        AI_USAGE_PATH=os.getenv('AI_USAGE_PATH') or str(ROOT / 'instance' / 'ai-usage.sqlite3'),
        FRONTEND_ORIGINS=os.getenv('FRONTEND_ORIGINS', ''),
        AI_USAGE_BACKEND=os.getenv('AI_USAGE_BACKEND', 'sqlite'),
        UPSTASH_REDIS_REST_URL=os.getenv('UPSTASH_REDIS_REST_URL', ''),
        UPSTASH_REDIS_REST_TOKEN=os.getenv('UPSTASH_REDIS_REST_TOKEN', ''),
    )
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    annual_catalog = AnnualCatalog(None if test_config else ROOT / 'instance' / 'catalog', automatic=not bool(test_config))
    app.extensions['annual_catalog'] = annual_catalog
    catalog = annual_catalog.snapshot()['catalog']
    popular_catalog=recommended_catalog(catalog)
    cache_dir = None if test_config else ROOT / 'instance'
    flights = FlightSearch(app.config['SERPAPI_API_KEY'], popular_catalog, cache_dir=cache_dir)
    app.extensions['flights'] = flights
    assistant = GeminiAssistant(app.config['OPENROUTER_API_KEY'], app.config['OPENROUTER_MODEL'])
    from travel_web import TravelWeb
    assistant.web_search = TravelWeb(flights.fetch)
    app.extensions['assistant'] = assistant
    usage = None
    if app.config['AI_DAILY_LIMIT'] is not None:
        if app.config['AI_USAGE_BACKEND'] == 'redis':
            usage = RedisDailyUsage(app.config['UPSTASH_REDIS_REST_URL'],
                                    app.config['UPSTASH_REDIS_REST_TOKEN'], app.config['AI_DAILY_LIMIT'])
        elif app.config['AI_USAGE_BACKEND'] == 'sqlite':
            usage = DailyUsage(app.config['AI_USAGE_PATH'], app.config['AI_DAILY_LIMIT'])
        else:
            raise ValueError('Unsupported AI_USAGE_BACKEND')

    @app.after_request
    def frontend_cors(response):
        allowed = {value.strip() for value in app.config['FRONTEND_ORIGINS'].split(',') if value.strip()}
        origin = request.headers.get('Origin')
        if origin in allowed and request.path in ('/api/chat', '/api/guides', '/api/recommendations/ai'):
            response.headers['Access-Control-Allow-Origin'] = origin
            response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
            response.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
            response.vary.add('Origin')
        return response

    def reserve_ai_request():
        try:
            if usage and not usage.reserve():
                raise AssistantQuotaError(60)
        except UsageUnavailable:
            raise GeminiError('智慧助手暫時無法回覆，請稍後重試。') from None

    def current_bundle():
        return getattr(g, 'catalog_bundle', annual_catalog.snapshot())

    def current_popular():
        bundle = current_bundle()
        by_id = {d['id']: d for d in bundle['catalog']}
        return [{**by_id[r['destination_id']], 'popularity_rank': r['country_rank'],
                 'ranking_year': bundle['selection']['year']} for r in bundle['selection']['destinations']]

    @app.before_request
    def catalog_snapshot():
        if request.path == '/api/live':
            return
        g.catalog_bundle = annual_catalog.snapshot()
        flights.catalog = current_popular()
        annual_catalog.maybe_refresh()

    @app.get('/api/catalog')
    def public_catalog():
        response = jsonify(annual_catalog.public())
        response.headers['Cache-Control'] = 'no-cache'
        return response

    @app.cli.command('refresh-catalog')
    def refresh_catalog():
        """Check public annual statistics and atomically publish complete content."""
        annual_catalog.refresh()
        click.echo(json.dumps({'year': annual_catalog.snapshot()['selection']['year'],
                               **annual_catalog.status}, ensure_ascii=False))

    @app.errorhandler(GeminiError)
    def assistant_error(error):
        if isinstance(error, AssistantQuotaError):
            return jsonify(error=str(error), code='ai_quota_exceeded'), 429, {'Retry-After': str(error.retry_after)}
        return jsonify(error=str(error)), 503

    @app.errorhandler(FlightError)
    def flight_error(error):
        return jsonify(error=str(error)), 503

    @app.before_request
    def reload_flight_credentials():
        nonlocal flights
        if request.path.startswith('/api/') and app.config['SERPAPI_RELOAD_ENV']:
            # Reload only the flight credential; a changed key gets fresh quota/cache state.
            values = dotenv_values(ROOT / '.env')
            key = (values.get('SERPAPI_API_KEY', app.config['SERPAPI_API_KEY']) or '').strip()
            if key != flights.api_key:
                replacement = FlightSearch(key, current_popular(), cache_dir=cache_dir)
                flights = replacement
                app.extensions['flights'] = flights
                app.config['SERPAPI_API_KEY'] = key
                assistant.web_search = TravelWeb(flights.fetch)
    @app.errorhandler(ValueError)
    def invalid_input(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        db.session.rollback()
        app.logger.error("Database operation failed: %s", type(error).__name__)
        return jsonify(error="資料庫尚未就緒，請確認 MySQL 設定並執行 init-db。"), 503

    @app.cli.command("init-db")
    def init_db():
        """Create missing tables without changing existing data."""
        db.create_all()
        click.echo("TripSeek database tables are ready.")

    @app.get('/api/live')
    def live():
        return jsonify(status='ok')

    @app.get("/api/health")
    def health():
        db.session.execute(select(LiveFavorite.destination_id).limit(1))
        return jsonify(status="ok", storage=db.engine.dialect.name, demo=app.config['FLIGHT_PROVIDER'] == 'demo')

    from response_cache import ResponseCache
    from ai_recommendations import eligible_destinations, recommend
    recommendation_cache = ResponseCache(ttl=300, capacity=30)

    @app.post('/api/recommendations/ai')
    def ai_recommendations():
        payload = json_body()
        validate_search(payload)
        start, end = date.fromisoformat(payload['start']), date.fromisoformat(payload['end'])
        if start < date.today() or not 2 <= (end-start).days+1 <= 60:
            raise ValueError('請選擇今天以後的日期，旅行天數須為 2 至 60 天。')
        form = {k:payload.get(k,'') for k in ('origin','start','end','budget','country','locale')}
        candidates = eligible_destinations(current_popular(), payload)
        if not candidates:
            return jsonify(recommendations=[], recommendation_source='display', airfare_source='demo-catalog')
        key = json.dumps([form, [d['id'] for d in candidates]], sort_keys=True, ensure_ascii=False)
        def generate():
            reserve_ai_request()
            return recommend(assistant, candidates, form)
        return jsonify(recommendations=recommendation_cache.get(key,generate),
                       recommendation_source='openrouter', airfare_source='demo-catalog')

    @app.post('/api/recommendations/search')
    def recommend_by_airfare():
        payload = json_body()
        budget, country = validate_search(payload)
        start, end = date.fromisoformat(payload['start']), date.fromisoformat(payload['end'])
        days = (end-start).days+1
        if start < date.today() or not 2 <= days <= 60:
            raise ValueError('請選擇今天以後的日期，旅行天數須為 2 至 60 天。')
        targets = [d for d in current_popular() if not country or d['country'] == country or d.get('region') == country]
        if not targets:
            raise ValueError('目前沒有支援這個目的地。')
        if app.config['FLIGHT_PROVIDER'] != 'serpapi':
            raise FlightError('航班服務尚未設定，無法查詢機票參考價。')
        result = flights.search({**payload, 'budget_type':'airfare', 'budget':10000000, 'requested_budget':budget},
                                targets=targets, deadline=8, first_results=4, first_results_budget=budget)
        return jsonify(airfare_budget_response(payload,result))

    def airfare_budget_response(payload, result):
        budget = payload['budget']
        targets = [d for d in current_popular() if not payload.get('country') or d['country'] == payload['country'] or d.get('region') == payload['country']]
        offers = {d['id']: d for d in result.get('destinations', [])
                  if not result.get('demo') and not d.get('is_demo') and d.get('currency') == 'TWD'
                  and type(d.get('price')) in (int, float) and math.isfinite(d['price']) and d['price'] > 0}
        pending = {e.get('destination_id') for e in result.get('errors', []) if e.get('pending')}
        empty = set(result.get('no_flight_ids', []))
        days = (date.fromisoformat(payload['end']) - date.fromisoformat(payload['start'])).days + 1
        rows = []
        for destination in targets:
            offer = offers.get(destination['id'])
            row = {**destination, 'kind':'flight', 'price':None, 'currency':'TWD',
                   'date':f"{payload['start']} → {payload['end']}", 'days':days}
            if offer:
                price = math.ceil(offer['price'])
                row.update(price=price, status='fits' if price <= budget else 'over_budget',
                           checked_at=offer.get('checked_at') or result.get('checked_at'),
                           source=offer.get('source') or result.get('source'),
                           search_id=result.get('search_id'))
            else:
                row['status'] = ('pending_flight' if destination['id'] in pending else
                                 'no_flight' if destination['id'] in empty or not result.get('partial') and not result.get('demo') else 'unavailable')
            rows.append(row)
        counts = {status:sum(r['status']==status for r in rows)
                  for status in ('fits','over_budget','no_flight','unavailable','pending_flight')}
        search_status = ('running' if counts['pending_flight'] else
                         'failed' if counts['unavailable'] or result.get('demo') or result.get('partial') else 'complete')
        return dict(destinations=sorted([r for r in rows if r['status']=='fits'], key=lambda r:r['price']) if search_status == 'complete' else [],
                    comparisons=rows, counts=counts, search_status=search_status,
                    fallback_reason='quota' if result.get('demo') or any(e.get('quota') for e in result.get('errors',[])) else None,
                    budget_type='airfare', source='round-trip-airfare', demo=False,
                    search_id=result.get('search_id'), checked_at=result.get('checked_at'),
                    pending_count=counts['pending_flight'],
                    partial=search_status != 'complete',
                    notice=('額度不足，暫時無法確認機票參考價。' if result.get('demo') else
                            '部分目的地查詢失敗，請重新搜尋。' if search_status == 'failed' else ''))

    @app.get('/api/recommendations/progress/<search_id>')
    def recommendation_progress(search_id):
        raw=request.args.get('budget','')
        if not raw.isdigit() or not 1<=int(raw)<=10000000:raise ValueError('預算必須是 1 至 10,000,000 元的整數。')
        form,result=flights.snapshot(search_id)
        return jsonify(airfare_budget_response({**form,'budget':int(raw)},result))

    @app.get("/api/favorites")
    def favorites():
        active = []
        for favorite in db.session.scalars(select(LiveFavorite)).all():
            item = json.loads(favorite.payload)
            if favorite_expired(item): db.session.delete(favorite)
            else: active.append(item)
        db.session.commit()
        return jsonify(favorites=active)

    @app.post("/api/favorites")
    def add_favorite():
        payload = json_body()
        destination_id = payload.get("destination_id")
        if type(destination_id) is not int:
            raise ValueError("destination_id 必須是整數。")
        _, result = flights.snapshot(payload.get('search_id'))
        item = next((d for d in result['destinations'] if d['id'] == destination_id), None)
        if item is None:
            raise ValueError('找不到本次搜尋的目的地。')
        if favorite_expired(item): raise ValueError('旅遊日期已過，無法加入收藏。')
        favorite = db.session.get(LiveFavorite, destination_id)
        if favorite is None:
            favorite = LiveFavorite(destination_id=destination_id)
            db.session.add(favorite)
        favorite.payload = json.dumps(item, ensure_ascii=False)
        db.session.commit()
        return jsonify(status='saved')

    @app.delete("/api/favorites/<int:destination_id>")
    def remove_favorite(destination_id):
        favorite = db.session.get(LiveFavorite, destination_id)
        if favorite:
            db.session.delete(favorite)
            db.session.commit()
        return jsonify(status="removed")

    @app.post('/api/favorites/import')
    def import_local_favorite():
        # Browser snapshots are archives, never live search results or trusted prices.
        if request.content_length and request.content_length > 100000:
            raise ValueError('本機收藏資料過大，無法同步。')
        trip = json_body().get('trip')
        if not isinstance(trip, dict) or len(json.dumps(trip)) > 100000:
            raise ValueError('本機收藏資料格式不正確。')
        if trip.get('is_demo') or trip.get('source') == 'demo-catalog':
            raise ValueError('展示收藏僅保存在此瀏覽器。')
        destination_id = trip.get('id')
        destination = next((d for d in current_bundle()['catalog'] if type(destination_id) is int and d['id'] == destination_id), None)
        price = trip.get('price')
        editorial = trip.get('kind') == 'destination'
        if destination is None or (not editorial and (type(price) not in (int, float) or not math.isfinite(price) or not 0 < price <= 100000000 or trip.get('currency') != 'TWD')):
            raise ValueError('本機收藏資料格式不正確。')
        try:
            start, end = [date.fromisoformat(part.strip()) for part in trip['date'].split('→')]
            days = (end - start).days + 1
            if not 1 <= days <= 366: raise ValueError()
        except (KeyError, TypeError, AttributeError, ValueError):
            raise ValueError('本機收藏日期格式不正確。') from None
        if start < date.today(): raise ValueError('旅遊日期已過，無法加入收藏。')
        if editorial:
            item = {**destination, 'kind':'destination', 'date':f'{start} → {end}', 'days':days, 'source':'editorial-catalog'}
            favorite = db.session.get(LiveFavorite, destination_id)
            if favorite is None:
                favorite = LiveFavorite(destination_id=destination_id)
                db.session.add(favorite)
            favorite.payload = json.dumps(item, ensure_ascii=False)
            db.session.commit()
            return jsonify(status='saved', favorite=item)
        item = {**destination, 'price': price, 'currency': 'TWD', 'date': f'{start} → {end}', 'days': days,
                'saved_locally': True, 'source': 'browser-favorite', 'is_demo': trip.get('is_demo') is True,
                'price_note': '此為本機收藏的歷史快照，非目前票價。'}
        favorite = db.session.get(LiveFavorite, destination_id)
        if favorite is None:
            favorite = LiveFavorite(destination_id=destination_id)
            db.session.add(favorite)
        favorite.payload = json.dumps(item, ensure_ascii=False)
        db.session.commit()
        return jsonify(status='saved', favorite=item)

    @app.post("/api/chat")
    def chat():
        payload = json_body()
        question = payload.get("question", "")
        if not isinstance(question, str) or not question.strip() or len(question) > 500:
            raise ValueError("問題須為 1 至 500 字。")
        history = validate_history(payload.get('history', []))
        safety_check = payload.get('safety_check', False)
        if type(safety_check) is not bool:
            raise ValueError('安全查核選項格式不正確。')
        context = {'catalog': [{k:d.get(k) for k in ('country','city','region')} for d in current_popular()],
                   'snapshot_available': False, 'live_results': [],
                   'response_locale': 'en' if payload.get('locale') == 'en' else 'zh-TW'}
        if payload.get('search_id'):
            try:
                form, result = flights.snapshot(payload['search_id'])
                context.update(snapshot_available=True, search_form={**form,'budget':form.get('requested_budget',form['budget'])}, simulation=result.get('demo',False), partial=result.get('partial', False),
                               checked_at=result.get('checked_at'), live_results=[{k:d.get(k) for k in
                               ('id','country','city','price','currency','date','days','stops','duration')} for d in result['destinations']])
            except FlightError:
                context['notice'] = '本次快照不存在或已過期；不要使用歷史票價。安全與網站問題仍可回答。'
        reserve_ai_request()
        if request.headers.get('Accept') == 'application/x-ndjson':
            from flask import Response
            from queue import Queue, Empty
            from threading import Thread
            queue = Queue()
            def run_answer():
                try:
                    result = assistant.answer(question, history, context, safety_check, on_delta=lambda text: queue.put({'delta':text}))
                    queue.put({'result':result, 'done':True})
                except AssistantQuotaError as error:
                    queue.put({'error':str(error), 'code':'ai_quota_exceeded', 'status':429, 'retry_after':error.retry_after, 'done':True})
                except GeminiError as error:
                    queue.put({'error':str(error), 'status':503, 'code':'assistant_unavailable', 'done':True})
                except Exception as error:
                    app.logger.error('Assistant failed (%s)', type(error).__name__)
                    queue.put({'error':'智慧助手暫時無法回覆，請稍後重試。', 'status':503, 'code':'assistant_unavailable', 'done':True})
            Thread(target=run_answer, daemon=True).start()
            def answer_events():
                while True:
                    try: event = queue.get(timeout=10)
                    except Empty: event = {'type':'ping'}
                    yield json.dumps(event, ensure_ascii=False) + '\n'
                    if event.get('done'): break
            return Response(answer_events(), mimetype='application/x-ndjson', headers={'Cache-Control':'no-store', 'X-Accel-Buffering':'no'})
        return jsonify(assistant.answer(question, history, context, safety_check))

    @app.post('/api/guides')
    def guide():
        payload=json_body()
        country=payload.get('country','')
        preferences=payload.get('preferences','')
        days=payload.get('days',5)
        departure=payload.get('departure','')
        if not isinstance(country,str) or not 1<=len(country.strip())<=60:raise ValueError('請輸入國家或城市，最多 60 字。')
        if not isinstance(preferences,str) or len(preferences)>300:raise ValueError('旅行偏好最多 300 字。')
        if type(days) is not int or not 1<=days<=60:raise ValueError('旅行天數須為 1 至 60 天。')
        if not isinstance(departure,str):raise ValueError('日期格式不正確。')
        if departure:
            try:chosen=date.fromisoformat(departure)
            except ValueError:raise ValueError('日期格式不正確。') from None
            if chosen<date.today():raise ValueError('請選擇今天或以後的日期。')
        context={'response_locale':'en' if payload.get('locale') == 'en' else 'zh-TW','live_results':[],'guide_request':{'country':country.strip(),'days':days,'departure':departure,'preferences':preferences,
            'instruction':'請提供較完整的分段攻略：推薦區域與景點、適合天數的行程安排、當地交通、飲食文化與禮儀、行李季節準備、出發前注意事項。依旅行偏好調整，約 500 字。費用為估算，簽證與安全以有日期的官方來源為準。'}}
        reserve_ai_request()
        return jsonify(assistant.answer(country.strip()+'智慧行程規劃',[],context,True))
    return app
