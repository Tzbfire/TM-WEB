"""FastAPI 应用入口。"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from tm_shared.config import get_settings

from tm_api.routes.agent import router as agent_router
from tm_api.routes.chapters import router as chapters_router
from tm_api.routes.context import router as context_router
from tm_api.routes.design import router as design_router
from tm_api.routes.facts import router as facts_router
from tm_api.routes.generate import router as generate_router
from tm_api.routes.health import router as health_router
from tm_api.routes.imports import router as imports_router
from tm_api.routes.index import router as index_router
from tm_api.routes.projects import router as projects_router
from tm_api.routes.prompts import prompt_tests_router
from tm_api.routes.prompts import router as prompts_router
from tm_api.routes.providers import router as providers_router
from tm_api.routes.tasks import router as tasks_router
from tm_api.routes.users import router as users_router
from tm_api.routes.validation import router as validation_router


def create_app() -> FastAPI:
    """创建 FastAPI 应用实例。"""

    settings = get_settings()
    app = FastAPI(title="天命 Web API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router, prefix="/api")
    app.include_router(users_router, prefix="/api")
    app.include_router(projects_router, prefix="/api")
    app.include_router(design_router, prefix="/api")
    app.include_router(generate_router, prefix="/api")
    app.include_router(chapters_router, prefix="/api")
    app.include_router(context_router, prefix="/api")
    app.include_router(facts_router, prefix="/api")
    app.include_router(validation_router, prefix="/api")
    app.include_router(index_router, prefix="/api")
    app.include_router(prompts_router, prefix="/api")
    app.include_router(prompt_tests_router, prefix="/api")
    app.include_router(providers_router, prefix="/api")
    app.include_router(imports_router, prefix="/api")
    app.include_router(tasks_router, prefix="/api")
    app.include_router(agent_router, prefix="/api")
    return app


app = create_app()
