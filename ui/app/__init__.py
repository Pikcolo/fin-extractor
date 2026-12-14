from flask import Flask

from .config import load_config


def create_app(config: dict | None = None, repo=None, redis_conn=None) -> Flask:
    from . import queueing
    from .repo import make_repo
    from .routes import bp

    cfg = load_config(config)
    app = Flask(__name__)
    app.config.update(cfg)
    app.config["MAX_CONTENT_LENGTH"] = (cfg["MAX_UPLOAD_MB"] + 1) * 1024 * 1024
    app.repo = repo or make_repo(cfg)
    queueing.set_runtime(app.repo, cfg)
    sync = bool(cfg.get("QUEUE_SYNC"))  # เทสต์ใช้ RQ แบบ synchronous
    app.dispatcher = queueing.Dispatcher(app.repo, cfg, redis_conn=redis_conn, is_async=not sync)
    app.register_blueprint(bp)
    return app
