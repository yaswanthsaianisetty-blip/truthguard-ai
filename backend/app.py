
"""TruthGuard AI Flask REST API and SSE streaming backend."""

import json
import os
import queue
import re
import threading
import time
from collections import defaultdict, deque
from typing import Any, Optional

from flask import Flask, Response, jsonify, request, stream_with_context
from flask_cors import CORS

from config import Config
from database import (
    delete_analysis,
    get_analysis_by_id,
    init_db,
    list_analyses,
    save_analysis,
)
from services.ai_service import AIServiceError
from services.article_extractor import (
    ArticleExtractionError,
    fetch_article_from_url,
)
from services.fact_checker import run_fact_check_pipeline
from services.search_service import SearchServiceError


class SlidingWindowRateLimiter:
    """Thread-safe per-IP sliding-window rate limiter."""

    def __init__(
        self,
        max_requests: int,
        window_seconds: int = 60,
    ):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def is_allowed(self, key: str) -> tuple[bool, int]:
        if self.max_requests <= 0:
            return True, 0

        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            dq = self._hits[key]

            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= self.max_requests:
                retry_after = max(
                    1,
                    int(self.window_seconds - (now - dq[0])),
                )
                return False, retry_after

            dq.append(now)
            return True, 0


def create_app(test_config: Optional[dict[str, Any]] = None):
    """Create and configure the TruthGuard AI Flask application."""

    app = Flask(__name__)

    test_config = test_config or {}

    db_path = test_config.get(
        "DATABASE_PATH",
        Config.DATABASE_PATH,
    )

    rate_limit = test_config.get(
        "RATE_LIMIT_PER_MINUTE",
        Config.RATE_LIMIT_PER_MINUTE,
    )

    app.config["DATABASE_PATH"] = db_path
    app.config["TESTING"] = bool(
        test_config.get("TESTING", False)
    )

    # -------------------------------------------------
    # CORS CONFIGURATION
    # -------------------------------------------------

    cors_origins = os.getenv(
        "CORS_ORIGINS",
        "https://truthguard-ai-frontend-d5ms76h03.vercel.app",
    )

    allowed_origins = [
        origin.strip().rstrip("/")
        for origin in cors_origins.split(",")
        if origin.strip()
    ]

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": allowed_origins,
            }
        },
        supports_credentials=False,
    )

    # -------------------------------------------------
    # DATABASE AND RATE LIMITER
    # -------------------------------------------------

    init_db(db_path)

    limiter = SlidingWindowRateLimiter(
        max_requests=rate_limit,
        window_seconds=60,
    )

    def _check_rate_limit() -> Optional[Response]:
        client_ip = request.remote_addr or "unknown"

        allowed, retry_after = limiter.is_allowed(client_ip)

        if not allowed:
            response = jsonify({
                "error": (
                    "Rate limit exceeded. "
                    "Please wait before submitting another request."
                ),
                "retry_after_seconds": retry_after,
            })

            response.status_code = 429
            response.headers["Retry-After"] = str(retry_after)

            return response

        return None

    # -------------------------------------------------
    # SERVICE CONFIGURATION VALIDATION
    # -------------------------------------------------

    def _validate_services_configured():
        if not Config.is_ai_configured():
            provider = Config.get_ai_provider()

            key_name = (
                "OPENROUTER_API_KEY"
                if provider == "openrouter"
                else "NVIDIA_API_KEY"
            )

            return (
                jsonify({
                    "error": (
                        f"{key_name} is missing or still set "
                        "to a placeholder. Configure a valid API key "
                        "in the hosting environment."
                    ),
                    "code": "AI_NOT_CONFIGURED",
                }),
                503,
            )

        if not Config.is_search_configured():
            return (
                jsonify({
                    "error": (
                        "TAVILY_API_KEY is missing or still set "
                        "to a placeholder. Configure a valid Tavily "
                        "API key to enable live web verification."
                    ),
                    "code": "SEARCH_NOT_CONFIGURED",
                }),
                503,
            )

        return None

    # -------------------------------------------------
    # MODEL VALIDATION
    # -------------------------------------------------

    def _validate_model_override(
        raw_model: Any,
    ) -> tuple[Optional[str], Optional[Response]]:

        if raw_model is None:
            return None, None

        model_str = str(raw_model).strip()

        if not model_str:
            return None, None

        if not re.fullmatch(
            r"[a-zA-Z0-9._:/-]{2,120}",
            model_str,
        ):
            return None, (
                jsonify({
                    "error": (
                        "Invalid model identifier format. "
                        "Use an OpenRouter/NVIDIA model slug."
                    )
                }),
                400,
            )

        return model_str, None

    # -------------------------------------------------
    # HEALTH CHECK
    # -------------------------------------------------

    @app.get("/api/health")
    def health_check():
        provider, _key, _base, active_model = (
            Config.get_ai_config()
        )

        return jsonify({
            "status": "ok",
            "service": "TruthGuard AI Backend",
            "ai_provider": provider,
            "ai_configured": Config.is_ai_configured(),
            "openrouter_configured": (
                Config.is_openrouter_configured()
            ),
            "nvidia_configured": (
                Config.is_nvidia_configured()
            ),
            "search_configured": Config.is_search_configured(),
            "search_provider": Config.SEARCH_PROVIDER,
            "model": active_model,
        })

    # -------------------------------------------------
    # FETCH ARTICLE
    # -------------------------------------------------

    @app.post("/api/fetch-article")
    def api_fetch_article():
        limited = _check_rate_limit()

        if limited is not None:
            return limited

        data = request.get_json(silent=True) or {}

        url = (data.get("url") or "").strip()

        if not url:
            return jsonify({
                "error": "Please enter an article URL.",
            }), 400

        try:
            extracted = fetch_article_from_url(url)

        except ArticleExtractionError as exc:
            return jsonify({
                "error": str(exc),
            }), exc.status_code

        return jsonify({
            "title": extracted.title,
            "text": extracted.text,
            "source_url": extracted.source_url,
            "domain": extracted.domain,
            "published_date": extracted.published_date,
            "word_count": extracted.word_count,
            "char_count": extracted.char_count,
            "truncated": extracted.truncated,
        })

    # -------------------------------------------------
    # NORMAL ARTICLE ANALYSIS
    # -------------------------------------------------

    @app.post("/api/analyze")
    def api_analyze():
        limited = _check_rate_limit()

        if limited is not None:
            return limited

        if not app.config["TESTING"]:
            config_err = _validate_services_configured()

            if config_err is not None:
                return config_err

        data = request.get_json(silent=True) or {}

        text = data.get("text")
        url = data.get("url")
        title = data.get("title")

        model, model_err = _validate_model_override(
            data.get("model")
        )

        if model_err is not None:
            return model_err

        try:
            report = run_fact_check_pipeline(
                text=text,
                url=url,
                title=title,
                model=model,
            )

            saved = save_analysis(
                app.config["DATABASE_PATH"],
                report,
            )

            return jsonify(saved), 201

        except (
            ArticleExtractionError,
            AIServiceError,
            SearchServiceError,
        ) as exc:
            return jsonify({
                "error": str(exc),
            }), getattr(exc, "status_code", 500)

        except Exception:
            app.logger.exception("Unexpected analysis error")

            return jsonify({
                "error": "An unexpected analysis error occurred.",
            }), 500

    # -------------------------------------------------
    # STREAMING ARTICLE ANALYSIS
    # -------------------------------------------------

    @app.post("/api/analyze/stream")
    def api_analyze_stream():
        """Run fact-checking and stream real-time SSE progress."""

        limited = _check_rate_limit()

        if limited is not None:
            return limited

        if not app.config["TESTING"]:
            config_err = _validate_services_configured()

            if config_err is not None:
                return config_err

        data = request.get_json(silent=True) or {}

        text = data.get("text")
        url = data.get("url")
        title = data.get("title")

        model, model_err = _validate_model_override(
            data.get("model")
        )

        if model_err is not None:
            return model_err

        event_queue: queue.Queue = queue.Queue()
        active_db_path = app.config["DATABASE_PATH"]

        def on_progress(
            stage: str,
            status: str,
            message: str,
            progress: int,
            detail: Optional[dict[str, Any]] = None,
        ) -> None:
            event_queue.put({
                "type": "progress",
                "stage": stage,
                "status": status,
                "message": message,
                "progress": progress,
                "detail": detail or {},
            })

        def worker() -> None:
            try:
                report = run_fact_check_pipeline(
                    text=text,
                    url=url,
                    title=title,
                    model=model,
                    progress_callback=on_progress,
                )

                saved = save_analysis(
                    active_db_path,
                    report,
                )

                event_queue.put({
                    "type": "result",
                    "report": saved,
                })

            except (
                ArticleExtractionError,
                AIServiceError,
                SearchServiceError,
            ) as exc:
                app.logger.exception(
                    "Fact-check pipeline failed"
                )

                event_queue.put({
                    "type": "error",
                    "error": str(exc),
                    "status_code": getattr(exc, "status_code", 500),
                })

            except Exception:
                app.logger.exception(
                    "Unexpected streaming analysis error"
                )

                event_queue.put({
                    "type": "error",
                    "error": (
                        "An unexpected error occurred during analysis."
                    ),
                    "status_code": 500,
                })

            finally:
                # Always signal that the worker has finished.
                event_queue.put(None)

        thread = threading.Thread(
            target=worker,
            name="truthguard-analysis-worker",
            daemon=True,
        )

        thread.start()

        def generate():
            try:
                while True:
                    try:
                        # Wait a limited time for the next event.
                        item = event_queue.get(timeout=15)

                    except queue.Empty:
                        # SSE comment heartbeat. It does not become
                        # a data event in the frontend.
                        yield ": heartbeat\n\n"
                        continue

                    if item is None:
                        break

                    yield (
                        "data: "
                        + json.dumps(
                            item,
                            ensure_ascii=False,
                        )
                        + "\n\n"
                    )

            except GeneratorExit:
                app.logger.info(
                    "SSE client disconnected from analysis stream."
                )
                raise

        response = Response(
            stream_with_context(generate()),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache, no-transform",
                "X-Accel-Buffering": "no",
            },
        )

        return response

    # -------------------------------------------------
    # FETCH ANALYSIS HISTORY
    # -------------------------------------------------

    @app.get("/api/history")
    def api_list_history():
        search = request.args.get("search", "")

        try:
            limit = min(
                max(int(request.args.get("limit", 50)), 1),
                100,
            )

            offset = max(
                int(request.args.get("offset", 0)),
                0,
            )

        except ValueError:
            return jsonify({
                "error": "Invalid pagination parameters.",
            }), 400

        items = list_analyses(
            app.config["DATABASE_PATH"],
            limit=limit,
            offset=offset,
            search=search,
        )

        return jsonify({
            "analyses": items,
            "count": len(items),
        })

    # -------------------------------------------------
    # FETCH SINGLE REPORT
    # -------------------------------------------------

    @app.get("/api/history/<analysis_id>")
    def api_get_history(analysis_id: str):
        report = get_analysis_by_id(
            app.config["DATABASE_PATH"],
            analysis_id,
        )

        if report is None:
            return jsonify({
                "error": "Analysis report not found.",
            }), 404

        return jsonify(report)

    # -------------------------------------------------
    # DELETE REPORT
    # -------------------------------------------------

    @app.delete("/api/history/<analysis_id>")
    def api_delete_history(analysis_id: str):
        deleted = delete_analysis(
            app.config["DATABASE_PATH"],
            analysis_id,
        )

        if not deleted:
            return jsonify({
                "error": "Analysis report not found.",
            }), 404

        return jsonify({
            "deleted": True,
            "analysis_id": analysis_id,
        })

    # -------------------------------------------------
    # ERROR HANDLERS
    # -------------------------------------------------

    @app.errorhandler(404)
    def handle_404(_err):
        return jsonify({
            "error": "API endpoint not found.",
        }), 404

    @app.errorhandler(405)
    def handle_405(_err):
        return jsonify({
            "error": "HTTP method not allowed.",
        }), 405

    return app


# -------------------------------------------------
# APPLICATION ENTRY POINT
# -------------------------------------------------

app = create_app()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=Config.FLASK_PORT,
        debug=(Config.FLASK_ENV == "development"),
        threaded=True,
    )
