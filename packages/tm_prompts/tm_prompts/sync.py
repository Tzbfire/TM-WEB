"""内置 Prompt 同步。"""

from sqlalchemy import select
from sqlalchemy.orm import Session
from tm_domain.schemas import PromptSyncResult

from tm_domain import models
from tm_prompts.builtins import BUILTIN_PROMPTS


def sync_builtin_prompts(session: Session) -> PromptSyncResult:
    """幂等同步内置 Prompt。"""

    category_count = 0
    template_count = 0
    version_count = 0

    for item in BUILTIN_PROMPTS:
        category_data = item["category"]
        category = session.scalar(
            select(models.PromptCategory).where(models.PromptCategory.slug == category_data["slug"])
        )
        if category is None:
            category = models.PromptCategory(**category_data)
            session.add(category)
            session.flush()
            category_count += 1
        else:
            category.name = category_data["name"]
            category.description = category_data["description"]

        template_data = item["template"]
        template = session.scalar(
            select(models.PromptTemplate).where(models.PromptTemplate.slug == template_data["slug"])
        )
        if template is None:
            template = models.PromptTemplate(
                category_id=category.id,
                is_builtin=True,
                **template_data,
            )
            session.add(template)
            session.flush()
            template_count += 1
        else:
            template.category_id = category.id
            template.name = template_data["name"]
            template.description = template_data["description"]
            template.is_builtin = True

        version_data = item["version"]
        version = session.scalar(
            select(models.PromptVersion).where(
                models.PromptVersion.template_id == template.id,
                models.PromptVersion.version == version_data["version"],
            )
        )
        if version is None:
            version = models.PromptVersion(template_id=template.id, **version_data)
            session.add(version)
            session.flush()
            version_count += 1
        else:
            version.content = version_data["content"]
            version.payload_json = version_data["payload_json"]

    session.flush()
    return PromptSyncResult(
        categories=category_count,
        templates=template_count,
        versions=version_count,
    )
